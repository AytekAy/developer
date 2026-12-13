import os
import sqlite3
import subprocess
import socket
import ipaddress
import csv
import io
import platform
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

DB_PATH = Path(os.getenv("DB_PATH", "data/network.db"))
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="NetScope", version="0.1.0")
static_dir = Path(__file__).parent / "static"
static_dir.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=static_dir), name="static")


class NetworkScanRequest(BaseModel):
    cidr: str = Field(min_length=7, max_length=43)
    ports: str = Field(default="22,80,443,445,3389,8080", max_length=300)


class DeviceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    host: str = Field(min_length=1, max_length=255)
    community: str = Field(default="public", min_length=1, max_length=255)
    vendor: str = Field(default="Unknown", max_length=50)


def get_db():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    with get_db() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS devices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            host TEXT NOT NULL,
            community TEXT NOT NULL,
            vendor TEXT NOT NULL,
            sys_name TEXT,
            sys_descr TEXT,
            sys_uptime TEXT,
            status TEXT NOT NULL DEFAULT 'unknown',
            last_seen TEXT
        );
        CREATE TABLE IF NOT EXISTS interfaces (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id INTEGER NOT NULL,
            if_index TEXT NOT NULL,
            name TEXT,
            descr TEXT,
            mac TEXT,
            speed INTEGER,
            admin_status TEXT,
            oper_status TEXT,
            in_octets INTEGER,
            out_octets INTEGER,
            FOREIGN KEY(device_id) REFERENCES devices(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS links (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_device_id INTEGER NOT NULL,
            source_port TEXT,
            target_device_id INTEGER,
            target_host TEXT,
            target_port TEXT,
            protocol TEXT NOT NULL,
            FOREIGN KEY(source_device_id) REFERENCES devices(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS metrics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            interface_id INTEGER NOT NULL,
            in_octets INTEGER NOT NULL,
            out_octets INTEGER NOT NULL,
            recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(interface_id) REFERENCES interfaces(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS arp_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ip_address TEXT NOT NULL,
            mac_address TEXT NOT NULL,
            interface_name TEXT,
            source_device_id INTEGER,
            hostname TEXT,
            vendor TEXT,
            arp_type TEXT NOT NULL DEFAULT 'dynamic',
            seen_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(ip_address, mac_address, source_device_id),
            FOREIGN KEY(source_device_id) REFERENCES devices(id) ON DELETE SET NULL
        );
        CREATE TABLE IF NOT EXISTS port_mappings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id INTEGER NOT NULL,
            interface_id INTEGER,
            mac_address TEXT NOT NULL,
            ip_address TEXT,
            hostname TEXT,
            vlan_id INTEGER,
            link_status TEXT NOT NULL DEFAULT 'active',
            first_seen TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            last_seen TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(device_id, interface_id, mac_address),
            FOREIGN KEY(device_id) REFERENCES devices(id) ON DELETE CASCADE,
            FOREIGN KEY(interface_id) REFERENCES interfaces(id) ON DELETE SET NULL
        );
        CREATE TABLE IF NOT EXISTS network_hosts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ip_address TEXT NOT NULL UNIQUE,
            mac_address TEXT,
            hostname TEXT,
            os_hint TEXT,
            vendor TEXT,
            alive INTEGER NOT NULL DEFAULT 0,
            scan_source TEXT,
            first_seen TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            last_seen TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS open_ports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            host_id INTEGER NOT NULL,
            port INTEGER NOT NULL,
            protocol TEXT NOT NULL DEFAULT 'tcp',
            service TEXT,
            banner TEXT,
            first_seen TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            last_seen TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(host_id, port, protocol),
            FOREIGN KEY(host_id) REFERENCES network_hosts(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS scan_jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kind TEXT NOT NULL,
            target TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'queued',
            discovered INTEGER NOT NULL DEFAULT 0,
            error TEXT,
            started_at TEXT,
            finished_at TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_metrics_interface ON metrics(interface_id, recorded_at);
        """)
        device_columns = {row[1] for row in db.execute("PRAGMA table_info(devices)").fetchall()}
        if "source" not in device_columns:
            db.execute("ALTER TABLE devices ADD COLUMN source TEXT NOT NULL DEFAULT 'real'")
        db.execute("UPDATE devices SET source = 'demo' WHERE sys_descr = 'Demo network device'")


init_db()


def get_mode():
    with get_db() as db:
        row = db.execute("SELECT value FROM settings WHERE key = 'mode'").fetchone()
    return row["value"] if row else "demo"


def set_mode(mode: str):
    with get_db() as db:
        db.execute("INSERT INTO settings (key, value) VALUES ('mode', ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", (mode,))
        db.commit()


def seed_demo_if_empty():
    set_mode(get_mode())
    if get_mode() != "demo":
        return
    with get_db() as db:
        count = db.execute("SELECT COUNT(*) AS count FROM devices WHERE source = 'demo'").fetchone()["count"]
        if count:
            return

        seed = [
            ("Core-01", "10.20.0.1", "public", "FortiSwitch", "online"),
            ("Access-Dell-04", "10.20.0.24", "public", "Dell", "online"),
            ("Ruckus-WLAN-02", "10.20.0.42", "public", "Ruckus", "offline"),
        ]
        for name, host, community, vendor, status in seed:
            cursor = db.execute("""
                INSERT INTO devices (name, host, community, vendor, sys_name, sys_descr, status, last_seen, source)
                VALUES (?, ?, ?, ?, ?, 'Demo network device', ?, CURRENT_TIMESTAMP, 'demo')
            """, (name, host, community, vendor, name, status))
            device_id = cursor.lastrowid
            for index in range(1, 5):
                cursor = db.execute("""
                    INSERT INTO interfaces
                        (device_id, if_index, name, descr, speed, admin_status, oper_status, in_octets, out_octets)
                    VALUES (?, ?, ?, ?, ?, '1', '1', ?, ?)
                """, (device_id, str(index), f"Port {index}", f"GE interface {index}", 1000000000,
                      125000000 + index * 700000, 98000000 + index * 420000))
                interface_id = cursor.lastrowid
                db.execute("INSERT INTO metrics (interface_id, in_octets, out_octets) VALUES (?, ?, ?)",
                           (interface_id, 125000000 + index * 700000, 98000000 + index * 420000))

        ids = [row["id"] for row in db.execute("SELECT id FROM devices ORDER BY id")]
        if len(ids) >= 2:
            db.execute("""
                INSERT INTO links (source_device_id, source_port, target_device_id, target_port, protocol)
                VALUES (?, 'Port 24', ?, 'Port 2', 'LLDP')
            """, (ids[0], ids[1]))
        if len(ids) >= 3:
            db.execute("""
                INSERT INTO links (source_device_id, source_port, target_device_id, target_port, protocol)
                VALUES (?, 'Port 12', ?, 'Port 1', 'LLDP')
            """, (ids[1], ids[2]))
        db.commit()


seed_demo_if_empty()


@app.get("/")
def dashboard():
    return FileResponse(static_dir / "index.html")


@app.get("/api/health")
def health():
    return {"status": "ok", "database": str(DB_PATH), "mode": get_mode()}


@app.get("/api/mode")
def mode_status():
    return {"mode": get_mode()}


class ModeUpdate(BaseModel):
    mode: str = Field(pattern="^(demo|real)$")


def clear_demo_inventory():
    with get_db() as db:
        demo_ids = [row["id"] for row in db.execute("SELECT id FROM devices WHERE source = 'demo'").fetchall()]
        for device_id in demo_ids:
            interface_ids = [row["id"] for row in db.execute("SELECT id FROM interfaces WHERE device_id = ?", (device_id,)).fetchall()]
            for interface_id in interface_ids:
                db.execute("DELETE FROM metrics WHERE interface_id = ?", (interface_id,))
            db.execute("DELETE FROM interfaces WHERE device_id = ?", (device_id,))
            db.execute("DELETE FROM links WHERE source_device_id = ? OR target_device_id = ?", (device_id, device_id))
            db.execute("DELETE FROM devices WHERE id = ?", (device_id,))
        db.commit()


@app.post("/api/mode")
def update_mode(payload: ModeUpdate):
    set_mode(payload.mode)
    if payload.mode == "real":
        clear_demo_inventory()
    else:
        clear_demo_inventory()
        seed_demo_if_empty()
    return {"mode": payload.mode}


@app.get("/api/devices")
def list_devices():
    with get_db() as db:
        rows = db.execute("SELECT * FROM devices ORDER BY name").fetchall()
    return [dict(row) for row in rows]


@app.post("/api/devices", status_code=201)
def create_device(payload: DeviceCreate):
    with get_db() as db:
        cursor = db.execute(
            "INSERT INTO devices (name, host, community, vendor, source) VALUES (?, ?, ?, ?, 'real')",
            (payload.name, payload.host, payload.community, payload.vendor),
        )
        db.commit()
        device_id = cursor.lastrowid
        row = db.execute("SELECT * FROM devices WHERE id = ?", (device_id,)).fetchone()
    return dict(row)


@app.delete("/api/devices/{device_id}", status_code=204)
def delete_device(device_id: int):
    with get_db() as db:
        cursor = db.execute("DELETE FROM devices WHERE id = ?", (device_id,))
        db.commit()
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="Device not found")


@app.get("/api/devices/{device_id}/interfaces")
def list_interfaces(device_id: int):
    with get_db() as db:
        rows = db.execute(
            "SELECT * FROM interfaces WHERE device_id = ? ORDER BY CAST(if_index AS INTEGER)",
            (device_id,),
        ).fetchall()
    return [dict(row) for row in rows]


@app.get("/api/topology")
def topology():
    with get_db() as db:
        devices = [dict(row) for row in db.execute("SELECT id, name, host, vendor, status FROM devices")]
        links = [dict(row) for row in db.execute("SELECT * FROM links")]
    return {"devices": devices, "links": links}


@app.post("/api/devices/{device_id}/discover")
def discover_device(device_id: int):
    with get_db() as db:
        device = db.execute("SELECT * FROM devices WHERE id = ?", (device_id,)).fetchone()
    if device is None:
        raise HTTPException(status_code=404, detail="Device not found")

    try:
        result = subprocess.run([
            "snmpget", "-v2c", "-c", device["community"], device["host"],
            "1.3.6.1.2.1.1.5.0", "1.3.6.1.2.1.1.1.0",
        ], capture_output=True, text=True, timeout=10, check=False)
    except FileNotFoundError:
        raise HTTPException(status_code=503, detail="snmp tools are not installed")

    if result.returncode != 0:
        with get_db() as db:
            db.execute("UPDATE devices SET status = 'offline', last_seen = CURRENT_TIMESTAMP WHERE id = ?", (device_id,))
            db.commit()
        raise HTTPException(status_code=502, detail=result.stderr.strip() or "SNMP discovery failed")

    values = {}
    for line in result.stdout.splitlines():
        if "=" in line:
            oid, value = line.split("=", 1)
            values[oid.strip()] = value.strip()

    sys_name = values.get("iso.3.6.1.2.1.1.5.0") or values.get("SNMPv2-MIB::sysName.0")
    sys_descr = values.get("iso.3.6.1.2.1.1.1.0") or values.get("SNMPv2-MIB::sysDescr.0")

    with get_db() as db:
        db.execute(
            "UPDATE devices SET sys_name = ?, sys_descr = ?, status = 'online', last_seen = CURRENT_TIMESTAMP WHERE id = ?",
            (sys_name, sys_descr, device_id),
        )
        db.execute("DELETE FROM interfaces WHERE device_id = ?", (device_id,))

        walk_sets = {
            "name": "1.3.6.1.2.1.31.1.1.1.1",
            "descr": "1.3.6.1.2.1.2.2.1.2",
            "speed": "1.3.6.1.2.1.2.2.1.5",
            "admin_status": "1.3.6.1.2.1.2.2.1.7",
            "oper_status": "1.3.6.1.2.1.2.2.1.8",
            "in_octets": "1.3.6.1.2.1.2.2.1.10",
            "out_octets": "1.3.6.1.2.1.2.2.1.16",
        }
        interface_values = {}
        for column, oid in walk_sets.items():
            try:
                walk = subprocess.run([
                    "snmpwalk", "-v2c", "-c", device["community"], "-Oqn", device["host"], oid,
                ], capture_output=True, text=True, timeout=15, check=False)
            except FileNotFoundError:
                break
            if walk.returncode == 0:
                for line in walk.stdout.splitlines():
                    line = line.strip()
                    if not line:
                        continue
                    oid_and_index, value = line.split(None, 1)
                    index = oid_and_index.rsplit(".", 1)[-1]
                    interface_values.setdefault(index, {})[column] = value.strip()

        for if_index, values_by_column in interface_values.items():
            db.execute("""
                INSERT INTO interfaces
                    (device_id, if_index, name, descr, speed, admin_status, oper_status, in_octets, out_octets)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                device_id,
                if_index,
                values_by_column.get("name"),
                values_by_column.get("descr"),
                int(values_by_column.get("speed", "0") or 0),
                values_by_column.get("admin_status"),
                values_by_column.get("oper_status"),
                int(values_by_column.get("in_octets", "0") or 0),
                int(values_by_column.get("out_octets", "0") or 0),
            ))

        arp_oid = "1.3.6.1.2.1.4.22.1.2"
        try:
            arp_walk = subprocess.run([
                "snmpwalk", "-v2c", "-c", device["community"], "-Oqn", device["host"], arp_oid,
            ], capture_output=True, text=True, timeout=15, check=False)
        except FileNotFoundError:
            arp_walk = None
        if arp_walk and arp_walk.returncode == 0:
            for line in arp_walk.stdout.splitlines():
                parts = line.strip().split(None, 1)
                if len(parts) != 2:
                    continue
                oid_index, mac_address = parts
                ip_parts = oid_index.rsplit('.', 4)[-4:].split('.') if False else oid_index.rsplit('.', 4)
                if len(ip_parts) == 5:
                    ip_address = '.'.join(ip_parts[-4:])
                    mac_address = mac_address.strip().lower().replace(' ', ':').replace('0x', '')
                    db.execute("""
                        INSERT INTO arp_entries (ip_address, mac_address, interface_name, source_device_id, arp_type)
                        VALUES (?, ?, ?, ?, 'dynamic')
                        ON CONFLICT(ip_address, mac_address, source_device_id) DO UPDATE SET
                            seen_at = CURRENT_TIMESTAMP
                    """, (ip_address, mac_address, None, device_id))

        db.execute("DELETE FROM links WHERE source_device_id = ?", (device_id,))
        for oid in ("1.0.8802.1.1.2.1.4.1.1.9", "1.3.6.1.4.1.9.9.23.1.2.1.1.6"):
            protocol = "LLDP" if oid.startswith("1.0.8802") else "CDP"
            try:
                walk = subprocess.run([
                    "snmpwalk", "-v2c", "-c", device["community"], "-Oqn", device["host"], oid,
                ], capture_output=True, text=True, timeout=15, check=False)
            except FileNotFoundError:
                break
            if walk.returncode != 0:
                continue
            for line in walk.stdout.splitlines():
                neighbor = line.strip()
                if neighbor:
                    db.execute("""
                        INSERT INTO links (source_device_id, source_port, target_host, target_port, protocol)
                        VALUES (?, ?, ?, ?, ?)
                    """, (device_id, None, neighbor.strip('"'), None, protocol))
        db.commit()

    with get_db() as db:
        interfaces = db.execute(
            "SELECT id, in_octets, out_octets FROM interfaces WHERE device_id = ?", (device_id,)
        ).fetchall()
        for interface in interfaces:
            db.execute(
                "INSERT INTO metrics (interface_id, in_octets, out_octets) VALUES (?, ?, ?)",
                (interface["id"], interface["in_octets"] or 0, interface["out_octets"] or 0),
            )
        db.commit()

    return {
        "device_id": device_id,
        "status": "online",
        "sys_name": sys_name,
        "sys_descr": sys_descr,
        "interfaces": len(interface_values),
    }


@app.get("/api/summary")
def summary():
    with get_db() as db:
        devices = db.execute("SELECT COUNT(*) AS count FROM devices").fetchone()["count"]
        online = db.execute("SELECT COUNT(*) AS count FROM devices WHERE status = 'online'").fetchone()["count"]
        interfaces = db.execute("SELECT COUNT(*) AS count FROM interfaces").fetchone()["count"]
        links = db.execute("SELECT COUNT(*) AS count FROM links").fetchone()["count"]
    return {"devices": devices, "online": online, "interfaces": interfaces, "links": links}


def parse_ports(value: str) -> list[int]:
    result = set()
    for item in value.split(','):
        item = item.strip()
        if item.isdigit():
            port = int(item)
            if 1 <= port <= 65535:
                result.add(port)
    return sorted(result)


def ping_host(ip: str) -> bool:
    flag = '-n' if platform.system().lower() == 'windows' else '-c'
    try:
        result = subprocess.run(['ping', flag, '1', '-w', '800', ip] if platform.system().lower() == 'windows'
                                else ['ping', '-c', '1', '-W', '1', ip],
                                capture_output=True, timeout=2, check=False)
        return result.returncode == 0
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False


def collect_local_arp():
    try:
        if platform.system().lower() == 'windows':
            result = subprocess.run(['arp', '-a'], capture_output=True, text=True, timeout=5, check=False)
        else:
            result = subprocess.run(['ip', 'neigh'], capture_output=True, text=True, timeout=5, check=False)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return []
    entries = []
    for line in result.stdout.splitlines():
        parts = line.replace('(', ' ').replace(')', ' ').replace('-', ':').split()
        ip_address = next((part for part in parts if ':' not in part and len(part.split('.')) == 4), None)
        mac_address = next((part for part in parts if len(part.split(':')) == 6), None)
        if ip_address and mac_address:
            entries.append((ip_address, mac_address.lower(), 'dynamic'))
    return entries


@app.get("/api/arp")
def list_arp():
    with get_db() as db:
        rows = db.execute("SELECT * FROM arp_entries ORDER BY ip_address, mac_address").fetchall()
    return [dict(row) for row in rows]


@app.post("/api/arp/collect", status_code=202)
def collect_arp():
    entries = collect_local_arp()
    with get_db() as db:
        for ip_address, mac_address, arp_type in entries:
            db.execute("""
                INSERT INTO arp_entries (ip_address, mac_address, arp_type)
                VALUES (?, ?, ?)
                ON CONFLICT(ip_address, mac_address, source_device_id) DO UPDATE SET
                    arp_type = excluded.arp_type,
                    seen_at = CURRENT_TIMESTAMP
            """, (ip_address, mac_address, arp_type))
        db.commit()
    return {"status": "collected", "count": len(entries)}


@app.get("/api/port-mappings")
def list_port_mappings():
    with get_db() as db:
        rows = db.execute("""
            SELECT pm.*, d.name AS device_name, d.host AS device_host,
                   i.name AS interface_name, i.if_index
            FROM port_mappings pm
            JOIN devices d ON d.id = pm.device_id
            LEFT JOIN interfaces i ON i.id = pm.interface_id
            ORDER BY d.name, pm.vlan_id, pm.interface_id
        """).fetchall()
    return [dict(row) for row in rows]


@app.get("/api/hosts")
def list_hosts():
    with get_db() as db:
        hosts = db.execute("SELECT * FROM network_hosts ORDER BY ip_address").fetchall()
        result = []
        for host in hosts:
            item = dict(host)
            ports = db.execute("SELECT * FROM open_ports WHERE host_id = ? ORDER BY port", (host["id"],)).fetchall()
            item["open_ports"] = [dict(port) for port in ports]
            result.append(item)
    return result


@app.post("/api/scan/network", status_code=202)
def network_scan(payload: NetworkScanRequest):
    try:
        network = ipaddress.ip_network(payload.cidr, strict=False)
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid CIDR range")

    ports = parse_ports(payload.ports)
    with get_db() as db:
        job = db.execute("INSERT INTO scan_jobs (kind, target, status, started_at) VALUES ('network', ?, 'running', CURRENT_TIMESTAMP)", (str(network),))
        db.commit()
        job_id = job.lastrowid

    discovered = 0
    for ip in list(network.hosts())[:256]:
        ip_address = str(ip)
        alive = ping_host(ip_address)
        open_ports = []
        if alive:
            discovered += 1
            for port in ports:
                try:
                    with socket.create_connection((ip_address, port), timeout=0.25):
                        open_ports.append(port)
                except OSError:
                    pass
        if not alive:
            continue

        try:
            hostname = socket.gethostbyaddr(ip_address)[0]
        except OSError:
            hostname = None

        with get_db() as db:
            cursor = db.execute("""
                INSERT INTO network_hosts (ip_address, hostname, alive, scan_source, last_seen)
                VALUES (?, ?, 1, 'network_scan', CURRENT_TIMESTAMP)
                ON CONFLICT(ip_address) DO UPDATE SET
                    hostname = excluded.hostname,
                    alive = 1,
                    last_seen = CURRENT_TIMESTAMP
            """, (ip_address, hostname))
            db.commit()
            host = db.execute("SELECT id FROM network_hosts WHERE ip_address = ?", (ip_address,)).fetchone()
            for port in open_ports:
                db.execute("""
                    INSERT INTO open_ports (host_id, port, service)
                    VALUES (?, ?, ?)
                    ON CONFLICT(host_id, port, protocol) DO UPDATE SET last_seen = CURRENT_TIMESTAMP
                """, (host["id"], port, socket.getservbyport(port, 'tcp') if port else None))
            db.commit()

    with get_db() as db:
        db.execute("UPDATE scan_jobs SET status = 'completed', discovered = ?, finished_at = CURRENT_TIMESTAMP WHERE id = ?", (discovered, job_id))
        db.commit()
    return {"status": "completed", "job_id": job_id, "discovered": discovered}


@app.get("/api/export/arp.csv")
def export_arp_csv():
    with get_db() as db:
        rows = db.execute("SELECT ip_address, mac_address, interface_name, hostname, vendor, arp_type, seen_at FROM arp_entries ORDER BY ip_address").fetchall()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["IP Address", "MAC Address", "Interface", "Hostname", "Vendor", "Type", "Seen At"])
    for row in rows:
        writer.writerow([row["ip_address"], row["mac_address"], row["interface_name"] or "", row["hostname"] or "", row["vendor"] or "", row["arp_type"], row["seen_at"]])
    return StreamingResponse(io.StringIO(output.getvalue()), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=netscope-arp.csv"})


@app.get("/api/export/hosts.csv")
def export_hosts_csv():
    with get_db() as db:
        rows = db.execute("""
            SELECT h.ip_address, h.mac_address, h.hostname, h.vendor, h.alive,
                   h.scan_source, h.first_seen, h.last_seen
            FROM network_hosts h
            ORDER BY h.ip_address
        """).fetchall()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["IP Address", "MAC Address", "Hostname", "Vendor", "Alive", "Source", "First Seen", "Last Seen"])
    for row in rows:
        writer.writerow([row["ip_address"], row["mac_address"] or "", row["hostname"] or "", row["vendor"] or "", row["alive"], row["scan_source"] or "", row["first_seen"], row["last_seen"]])
    return StreamingResponse(io.StringIO(output.getvalue()), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=netscope-hosts.csv"})


@app.get("/api/export/port-mappings.csv")
def export_port_mappings_csv():
    with get_db() as db:
        rows = db.execute("""
            SELECT d.name AS device_name, d.host AS device_host, i.name AS interface_name,
                   pm.mac_address, pm.ip_address, pm.hostname, pm.vlan_id, pm.link_status, pm.last_seen
            FROM port_mappings pm
            JOIN devices d ON d.id = pm.device_id
            LEFT JOIN interfaces i ON i.id = pm.interface_id
            ORDER BY d.name, pm.interface_id
        """).fetchall()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Switch", "Switch IP", "Port", "MAC Address", "IP Address", "Hostname", "VLAN", "Status", "Last Seen"])
    for row in rows:
        writer.writerow([row["device_name"], row["device_host"], row["interface_name"] or "", row["mac_address"], row["ip_address"] or "", row["hostname"] or "", row["vlan_id"] or "", row["link_status"], row["last_seen"]])
    return StreamingResponse(io.StringIO(output.getvalue()), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=netscope-port-map.csv"})


@app.get("/api/scan/jobs")
def list_scan_jobs():
    with get_db() as db:
        rows = db.execute("SELECT * FROM scan_jobs ORDER BY id DESC").fetchall()
    return [dict(row) for row in rows]


@app.get("/api/devices/{device_id}/metrics")
def list_metrics(device_id: int, limit: int = 100):
    with get_db() as db:
        rows = db.execute("""
            SELECT m.interface_id, i.name, i.descr, i.if_index,
                   m.in_octets, m.out_octets, m.recorded_at
            FROM metrics m
            JOIN interfaces i ON i.id = m.interface_id
            WHERE i.device_id = ?
            ORDER BY m.recorded_at DESC
            LIMIT ?
        """, (device_id, min(limit, 500))).fetchall()
    return [dict(row) for row in reversed(rows)]


@app.post("/api/devices/discover-all", status_code=202)
def discover_all_devices():
    if get_mode() != "real":
        return {"status": "blocked", "count": 0, "reason": "Real mode is disabled"}
    with get_db() as db:
        devices = db.execute("SELECT id FROM devices WHERE source = 'real'").fetchall()
    queued = [device["id"] for device in devices]
    return {"status": "queued", "device_ids": queued, "count": len(queued)}


@app.post("/api/demo", status_code=201)
def load_demo():
    set_mode("demo")
    clear_demo_inventory()
    with get_db() as db:
        seed = [
            ("Core-01", "10.20.0.1", "public", "FortiSwitch", "online"),
            ("Access-Dell-04", "10.20.0.24", "public", "Dell", "online"),
            ("Ruckus-WLAN-02", "10.20.0.42", "public", "Ruckus", "offline"),
        ]
        for name, host, community, vendor, status in seed:
            cursor = db.execute("""
                INSERT INTO devices (name, host, community, vendor, sys_name, sys_descr, status, last_seen, source)
                VALUES (?, ?, ?, ?, ?, 'Demo network device', ?, CURRENT_TIMESTAMP, 'demo')
            """, (name, host, community, vendor, name, status))
            device_id = cursor.lastrowid
            for index in range(1, 5):
                cursor = db.execute("""
                    INSERT INTO interfaces
                        (device_id, if_index, name, descr, speed, admin_status, oper_status, in_octets, out_octets)
                    VALUES (?, ?, ?, ?, ?, '1', '1', ?, ?)
                """, (device_id, str(index), f"Port {index}", f"GE interface {index}", 1000000000,
                      125000000 + (index * 700000), 98000000 + (index * 420000)))
                interface_id = cursor.lastrowid
                db.execute("INSERT INTO metrics (interface_id, in_octets, out_octets) VALUES (?, ?, ?)",
                           (interface_id, 125000000 + (index * 700000), 98000000 + (index * 420000)))

        ids = [row["id"] for row in db.execute("SELECT id FROM devices ORDER BY id")]
        if len(ids) >= 2:
            db.execute("""
                INSERT INTO links (source_device_id, source_port, target_device_id, target_port, protocol)
                VALUES (?, 'Port 24', ?, 'Port 2', 'LLDP')
            """, (ids[0], ids[1]))
        if len(ids) >= 3:
            db.execute("""
                INSERT INTO links (source_device_id, source_port, target_device_id, target_port, protocol)
                VALUES (?, 'Port 12', ?, 'Port 1', 'LLDP')
            """, (ids[1], ids[2]))
        db.commit()

    with get_db() as db:
        core = db.execute("SELECT id FROM devices WHERE name = 'Core-01'").fetchone()
        dell = db.execute("SELECT id FROM devices WHERE name = 'Access-Dell-04'").fetchone()
        if core:
            port_ids = db.execute("SELECT id, name FROM interfaces WHERE device_id = ? ORDER BY CAST(if_index AS INTEGER)", (core["id"],)).fetchall()
            for index, endpoint in enumerate([
                ("18.20.0.101", "3c:52:82:8a:11:01", "DESKTOP-FINANCE-01", 10),
                ("18.20.0.102", "4a:71:9d:22:44:02", "DESKTOP-ENGINEERING", 20),
                ("18.20.0.103", "00:16:35:bb:63:03", "HP-LASERJET-01", 10),
                ("18.20.0.104", "78:ac:c0:44:aa:04", "WS-COMPUTER-04", 20),
            ]):
                ip_address, mac_address, hostname, vlan = endpoint
                interface = port_ids[index % len(port_ids)]
                db.execute("""
                    INSERT INTO port_mappings (device_id, interface_id, mac_address, ip_address, hostname, vlan_id)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(device_id, interface_id, mac_address) DO UPDATE SET
                        ip_address = excluded.ip_address, hostname = excluded.hostname,
                        vlan_id = excluded.vlan_id, last_seen = CURRENT_TIMESTAMP
                """, (core["id"], interface["id"], mac_address, ip_address, hostname, vlan))
                db.execute("""
                    INSERT INTO arp_entries (ip_address, mac_address, interface_name, hostname, arp_type)
                    VALUES (?, ?, ?, ?, 'dynamic')
                    ON CONFLICT(ip_address, mac_address, source_device_id) DO UPDATE SET
                        interface_name = excluded.interface_name, hostname = excluded.hostname,
                        seen_at = CURRENT_TIMESTAMP
                """, (ip_address, mac_address, interface["name"], hostname))
                host = db.execute("SELECT id FROM network_hosts WHERE ip_address = ?", (ip_address,)).fetchone()
                if host:
                    host_id = host["id"]
                else:
                    cursor = db.execute("""
                        INSERT INTO network_hosts (ip_address, mac_address, hostname, alive, scan_source)
                        VALUES (?, ?, ?, 1, 'demo')
                    """, (ip_address, mac_address, hostname))
                    host_id = cursor.lastrowid
                for port in (22, 445, 3389):
                    db.execute("""
                        INSERT INTO open_ports (host_id, port, service)
                        VALUES (?, ?, ?)
                        ON CONFLICT(host_id, port, protocol) DO UPDATE SET last_seen = CURRENT_TIMESTAMP
                    """, (host_id, port, 'ssh' if port == 22 else 'microsoft-ds' if port == 445 else 'ms-wbt-server'))
        db.commit()

    return {"loaded": 3, "interfaces": 12}
