import subprocess
from typing import Iterable


class SnmpError(RuntimeError):
    pass


def run_snmpget(host: str, community: str, oids: Iterable[str], timeout: int = 10) -> dict[str, str]:
    command = ["snmpget", "-v2c", "-c", community, host, *oids]
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=timeout, check=False)
    except FileNotFoundError as exc:
        raise SnmpError("Net-SNMP tools are not installed") from exc
    if result.returncode != 0:
        raise SnmpError(result.stderr.strip() or "SNMP discovery failed")
    values = {}
    for line in result.stdout.splitlines():
        if "=" not in line:
            continue
        oid, value = line.split("=", 1)
        values[oid.strip()] = value.strip().strip('"')
    return values


def normalize_mac(value: str) -> str:
    cleaned = value.strip().strip('"').replace('-', ':').replace(' ', ':')
    cleaned = cleaned.replace('0x', '')
    parts = cleaned.split(':')
    if len(parts) == 6:
        return ':'.join(part.zfill(2).lower() for part in parts)
    return ''


def mac_from_oid_suffix(oid_and_index: str) -> str:
    octets = oid_and_index.split('.')[-6:]
    if len(octets) != 6:
        return ''
    try:
        return ':'.join(f'{int(part):02x}' for part in octets)
    except ValueError:
        return ''


def run_bridge_fdb(host: str, community: str, timeout: int = 15) -> list[dict[str, str]]:
    address_oid = '1.3.6.1.2.1.17.4.3.1.1'
    port_oid = '1.3.6.1.2.1.17.4.3.1.2'
    base_port_oid = '1.3.6.1.2.1.17.1.4.1.2'

    def walk(oid: str) -> list[str]:
        try:
            result = subprocess.run([
                'snmpwalk', '-v2c', '-c', community, '-Oqn', host, oid,
            ], capture_output=True, text=True, timeout=timeout, check=False)
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return []
        if result.returncode != 0:
            return []
        return [line.strip() for line in result.stdout.splitlines() if line.strip()]

    address_lines = walk(address_oid)
    port_lines = walk(port_oid)
    base_port_lines = walk(base_port_oid)

    port_by_mac = {}
    for line in port_lines:
        oid_and_index, separator, value = line.partition(' ')
        if not separator:
            continue
        mac = mac_from_oid_suffix(oid_and_index)
        if mac:
            port_by_mac[mac] = value.strip()

    base_to_ifindex = {}
    for line in base_port_lines:
        oid_and_index, separator, value = line.partition(' ')
        if not separator:
            continue
        base_port = oid_and_index.rsplit('.', 1)[-1]
        base_to_ifindex[base_port] = value.strip()

    entries = []
    for line in address_lines:
        oid_and_index, separator, value = line.partition(' ')
        if not separator:
            continue
        mac = mac_from_oid_suffix(oid_and_index)
        if not mac:
            mac = normalize_mac(value)
        base_port = port_by_mac.get(mac)
        if mac and base_port:
            entries.append({
                'mac_address': mac,
                'base_port': base_port,
                'if_index': base_to_ifindex.get(base_port, base_port),
            })
    return entries


def run_snmpwalk(host: str, community: str, oid: str, timeout: int = 15) -> dict[str, str]:
    command = ["snmpwalk", "-v2c", "-c", community, "-Oqn", host, oid]
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=timeout, check=False)
    except FileNotFoundError:
        return {}
    if result.returncode != 0:
        return {}

    values = {}
    for line in result.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        oid_and_index, separator, value = line.partition(" ")
        if not separator:
            continue
        index = oid_and_index.rsplit(".", 1)[-1]
        values[index] = value.strip().strip('"')
    return values
