"""Flask API coverage for simulated Security Manager sessions."""

import pytest

import app as simulator_api
from tests.test_network_api import workload


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(simulator_api, "engine", None)
    return simulator_api.app.test_client()


def test_login_and_logout_api_endpoints_return_updated_security_snapshot(client):
    data = workload()
    data["security"] = {
        "enabled": True,
        "roles": [{"name": "reader", "permissions": ["file:read"]}],
        "users": [{"username": "P", "roles": ["reader"]}],
    }
    assert client.post("/api/start", json=data).status_code == 200

    login = client.post("/api/security/login", json={"username": "P"})
    assert login.status_code == 200
    result = login.get_json()
    assert result["security_current_session"] == "P"
    assert result["security_login_statistics"]["successful"] == 1
    assert result["audit_log"][-1]["action"] == "login"

    failed = client.post("/api/security/login", json={"username": "unknown"})
    assert failed.status_code == 401
    assert failed.get_json()["security_login_statistics"]["failed"] == 1

    logout = client.post("/api/security/logout")
    assert logout.status_code == 200
    assert logout.get_json()["security_current_session"] is None
    assert logout.get_json()["security_login_statistics"]["logouts"] == 1


def test_login_api_requires_security_and_a_username(client):
    assert client.post("/api/security/login", json={"username": "P"}).status_code == 400
    data = workload()
    data["security"] = {"enabled": True}
    assert client.post("/api/start", json=data).status_code == 200
    assert client.post("/api/security/login", json={}).status_code == 400
    assert client.post("/api/security/logout").status_code == 400


def test_authentication_endpoints_use_current_engine_time_and_scenario(client):
    data = workload()
    data["security"] = {
        "enabled": True,
        "roles": [{"name": "reader", "permissions": ["file:read"]}],
        "users": [{"username": "P", "roles": ["reader"]}],
    }
    assert client.post("/api/start", json=data).status_code == 200
    engine = simulator_api.engine
    engine.scenario_id = "active-scenario"
    engine.current_time = 17
    engine.security_manager.set_context(2, "stale-authorization-context")

    login = client.post("/api/security/login", json={"username": "P"})
    assert login.status_code == 200
    login_event = login.get_json()["audit_log"][-1]
    assert login_event["timestamp"] == 17
    assert login_event["scenario_id"] == "active-scenario"

    engine.current_time = 23
    engine.security_manager.set_context(4, "another-stale-context")
    logout = client.post("/api/security/logout")
    assert logout.status_code == 200
    logout_event = logout.get_json()["audit_log"][-1]
    assert logout_event["timestamp"] == 23
    assert logout_event["scenario_id"] == "active-scenario"


def test_failed_login_returns_updated_authentication_snapshot_with_401(client):
    data = workload()
    data["security"] = {
        "enabled": True,
        "roles": [{"name": "reader", "permissions": ["file:read"]}],
        "users": [{"username": "P", "roles": ["reader"]}],
    }
    assert client.post("/api/start", json=data).status_code == 200

    response = client.post("/api/security/login", json={"username": "unknown"})
    assert response.status_code == 401
    snapshot = response.get_json()
    assert snapshot["security_login_statistics"]["failed"] == 1
    assert snapshot["security_events"][-1]["action"] == "login"
    assert snapshot["audit_log"][-1]["outcome"] == "failed"
