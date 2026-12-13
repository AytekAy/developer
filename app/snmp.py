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
