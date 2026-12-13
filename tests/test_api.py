import os
import tempfile

os.environ["DB_PATH"] = tempfile.mktemp(suffix=".db")

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_device_crud():
    response = client.post("/api/devices", json={
        "name": "Core-Switch",
        "host": "192.0.2.10",
        "community": "public",
        "vendor": "Dell",
    })
    assert response.status_code == 201
    device = response.json()

    response = client.get("/api/devices")
    assert response.status_code == 200
    assert any(item["host"] == "192.0.2.10" for item in response.json())

    response = client.delete(f"/api/devices/{device['id']}")
    assert response.status_code == 204


def test_demo_inventory_and_summary():
    response = client.post("/api/demo")
    assert response.status_code == 201
    assert response.json()["loaded"] == 4

    response = client.get("/api/summary")
    assert response.status_code == 200
    summary = response.json()
    assert summary["devices"] == 4
    assert summary["interfaces"] == 12
    assert summary["links"] == 2


def test_switch_events_and_discover_all():
    response = client.post("/api/devices/discover-all")
    assert response.status_code == 202
    assert response.json()["status"] in ("completed", "blocked")

    events = client.get("/api/events")
    assert events.status_code == 200

    export = client.get("/api/export/events.csv")
    assert export.status_code == 200
    assert "IP Address" in export.text


def test_scheduler_configuration_and_run_now():
    response = client.post("/api/scheduler", json={"enabled": True, "interval_minutes": 5})
    assert response.status_code == 200
    assert response.json()["enabled"] is True
    assert response.json()["interval_minutes"] == 5

    status = client.get("/api/scheduler")
    assert status.status_code == 200
    assert status.json()["enabled"] is True

    run = client.post("/api/scheduler/run-now")
    assert run.status_code == 202
    assert run.json()["status"] in ("completed", "blocked")


def test_arp_port_mapping_and_csv_exports():
    client.post("/api/demo")

    arp = client.get("/api/arp")
    assert arp.status_code == 200
    assert len(arp.json()) >= 4

    mappings = client.get("/api/port-mappings")
    assert mappings.status_code == 200
    assert len(mappings.json()) >= 4

    hosts = client.get("/api/hosts")
    assert hosts.status_code == 200
    assert len(hosts.json()) >= 4

    arp_csv = client.get("/api/export/arp.csv")
    assert arp_csv.status_code == 200
    assert "IP Address" in arp_csv.text

    hosts_csv = client.get("/api/export/hosts.csv")
    assert hosts_csv.status_code == 200
    assert "IP Address" in hosts_csv.text


def test_topology_and_dashboard_assets():
    client.post("/api/demo")
    response = client.get("/api/topology")
    assert response.status_code == 200
    assert len(response.json()["devices"]) == 4

    response = client.get("/")
    assert response.status_code == 200
    assert b"NetScope" in response.content
