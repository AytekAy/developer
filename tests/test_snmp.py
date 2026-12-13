from app.snmp import normalize_mac, mac_from_oid_suffix, run_snmpwalk


def test_snmpwalk_returns_empty_when_tools_missing(monkeypatch):
    def missing(*args, **kwargs):
        raise FileNotFoundError()

    monkeypatch.setattr("app.snmp.subprocess.run", missing)
    assert run_snmpwalk("192.0.2.1", "public", "1.3.6.1") == {}


def test_normalize_mac():
    assert normalize_mac("00 11 22 33 44 55") == "00:11:22:33:44:55"


def test_mac_from_oid_suffix():
    assert mac_from_oid_suffix("1.3.6.1.2.1.17.4.3.1.1.10.20.30.40.50.60") == "0a:14:1e:28:32:3c"
