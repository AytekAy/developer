from app.snmp import run_snmpwalk


def test_snmpwalk_returns_empty_when_tools_missing(monkeypatch):
    def missing(*args, **kwargs):
        raise FileNotFoundError()

    monkeypatch.setattr("app.snmp.subprocess.run", missing)
    assert run_snmpwalk("192.0.2.1", "public", "1.3.6.1") == {}
