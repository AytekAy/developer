# NetScope

[![Tests](https://img.shields.io/badge/tests-passing-brightgreen)](tests)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

NetScope is a lightweight, open-source network inventory, discovery, and topology application for multi-vendor environments. It provides a demo-first dashboard and an explicit real-device mode for network operations teams.

## Overview

NetScope combines inventory management, SNMP polling, IF-MIB interface data, ARP inventory, network range discovery, TCP port discovery, and switch port mapping in a single Docker-ready application.

The project is designed for FortiSwitch, Dell Networking, Ruckus, and other IP/SNMP-capable network devices. Demo data is clearly separated from real devices and can be replaced or removed when switching to real mode.

## Current Features

### Inventory and topology

- Demo and real operating modes
- Multi-vendor device registration
- Device status, vendor, hostname, IP address, and last-seen tracking
- IF-MIB interface inventory
- Interface speed, administrative state, operational state, and octet counters
- Interactive L2 topology canvas
- LLDP/CDP neighbor discovery hooks

### Network discovery

- CIDR range and IP host discovery
- TCP port scanning for configurable ports
- Hostname, alive state, scan source, and open-port collection
- Local Windows/Linux ARP table collection
- ARP IP, MAC, interface, hostname, and record type inventory
- Switch port mapping with MAC, IP, hostname, VLAN, and switch interface
- Demo port-map evidence for testing switch-port workflows

### Operations and export

- Responsive English network operations dashboard
- REST API for discovery and inventory automation
- CSV export for ARP, switch port mappings, and discovered hosts
- SQLite persistence with Docker volume support
- Docker health check
- GitHub Actions test workflow

## Demo and Real Modes

At startup, NetScope uses demo mode and provides populated example data.

- **DEMO**: uses clearly marked demo devices and evidence
- **REAL**: removes demo devices while preserving real inventory
- **Discover All**: queues discovery only for real devices
- **Add Real Device**: registers an SNMP target for real discovery

Mode changes and demo inventory are persistent in SQLite.

## Quick Start

### Docker

```powershell
docker compose up --build
```

Open http://localhost:8000.

The application starts in demo mode. Use the **DEMO / REAL** switch to move to real operations, then add a real device.

### Local Development

```powershell
python -m venv .venv
& .venv\Scripts\python.exe -m pip install -r requirements.txt
& .venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Run tests:

```powershell
& .venv\Scripts\python.exe -m pytest -q
```

## SNMP Requirements

Net-SNMP tools must be available for real device discovery.

- Docker image includes `snmpget` and `snmpwalk`
- Local Windows installations must provide Net-SNMP tools in `PATH`
- SNMP v2c is currently the supported protocol
- UDP/161 must be reachable from the NetScope host

Recommended device configuration:

- Read-only SNMP community
- IF-MIB enabled
- IP Net-To-Media/ARP MIB enabled where available
- LLDP or CDP enabled for neighbor discovery
- Bridge MIB/FDB enabled for vendor-specific switch port mapping

## Network Scanning

The network scanner accepts a CIDR range and comma-separated TCP ports.

Example:

```text
CIDR: 192.168.1.0/24
Ports: 22,80,443,445,3389,8080
```

The current implementation performs host reachability checks and TCP connection probes. It is synchronous and limits CIDR scans to the first 256 hosts. It should only run in networks where you are authorized to perform discovery.

## API

### Core inventory

- `GET /api/health` - health, database, and current mode
- `GET /api/mode` - get demo/real mode
- `POST /api/mode` - switch demo/real mode
- `GET /api/summary` - inventory totals
- `GET /api/devices` - list devices
- `POST /api/devices` - register a real device
- `DELETE /api/devices/{id}` - remove a device
- `POST /api/devices/{id}/discover` - discover system and interface data
- `GET /api/devices/{id}/interfaces` - list device interfaces
- `GET /api/devices/{id}/metrics` - list interface counters
- `POST /api/devices/discover-all` - discover real inventory
- `GET /api/topology` - topology nodes and links

### ARP and switch mapping

- `GET /api/arp` - list ARP records
- `POST /api/arp/collect` - collect the local system ARP table
- `GET /api/port-mappings` - list switch MAC/IP/port mappings

### Network scanning

- `POST /api/scan/network` - scan a CIDR and TCP port list
- `GET /api/hosts` - list discovered hosts and open ports
- `GET /api/scan/jobs` - list scan jobs

### CSV exports

- `GET /api/export/arp.csv` - export ARP inventory
- `GET /api/export/port-mappings.csv` - export switch port mappings
- `GET /api/export/hosts.csv` - export discovered hosts
- `POST /api/demo` - reset demonstration inventory from `app/demo.sql`

## Demo SQL Seed

The demo environment is stored as an editable SQL seed at [app/demo.sql](app/demo.sql). It is loaded on the first demo startup and by `POST /api/demo`.

This repository keeps runtime data such as `data/network.db` private. The file contains device, interface, topology, ARP, switch port mapping, host, and open-port demo records.

To reload demo data locally:

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/demo' -Method Post
```

## Configuration

| Variable | Default | Description |
|---|---|---|
| `DB_PATH` | `data/network.db` | SQLite database location |

## Security

- Store SNMP community strings only in a protected database volume
- Use a dedicated read-only SNMP community
- Restrict network scan ranges to authorized networks
- Do not expose NetScope directly to untrusted networks
- Run real operations behind HTTPS, authentication, and network access controls

SNMP community strings and API access are not production-encrypted in the current MVP.

## Roadmap

### Next

- SNMPv3 authentication and privacy
- Bridge MIB/FDB vendor mapping for exact switch port identification
- LLDP/CDP remote chassis, port, and system-name resolution
- Scheduled and concurrent discovery workers
- Per-interface traffic rate calculation from counter deltas
- Async network and port scanning

### Platform

- PostgreSQL/TimescaleDB for larger inventories and metric history
- Redis or an equivalent queue for scan jobs
- OpenAPI examples and generated SDK usage
- Prometheus and OpenTelemetry integration
- Authentication, RBAC, API keys, and audit logs

### Operations

- Alerts and notifications for offline devices, port failures, and traffic thresholds
- Webhooks, email, Slack, and Microsoft Teams integrations
- Configuration snapshots and change detection
- Scheduled scans and CSV exports
- JSON and Excel exports
- Kubernetes deployment and release automation

## Project Status

NetScope is an MVP suitable for evaluation, demos, and controlled internal development. Real network discovery requires a reachable SNMP v2c environment and OS-level network tools appropriate to the host platform.

## Contributing

Contributions are welcome. Please open an issue for bugs, feature requests, and vendor-specific MIB behavior. Include the vendor, model, firmware, SNMP object, and safe reproduction details for network discovery reports.

## License

MIT