"""Simulated session selection, login statistics, alerts, and API behavior."""

import pytest

from src.core.process import Process
from src.core.simulation import SimulationEngine
from src.managers.security import SecurityManager


def configured_security():
    security = SecurityManager()
    security.create_role("reader", ["file:read", "file:list"])
    security.add_user("alice", ["reader"])
    security.add_user("disabled")
    security.disable_user("disabled")
    return security


def test_successful_login_logout_and_statistics_are_audited():
    security = configured_security()

    assert security.login("alice") is True
    assert security.current_session == "alice"
    assert security.logout() is True
    assert security.current_session is None

    assert security.login_statistics == {
        "successful": 1,
        "failed": 0,
        "logouts": 1,
        "by_user": {"alice": {"successful": 1, "failed": 0, "logouts": 1}},
    }
    auth_actions = [
        (record["action"], record["outcome"])
        for record in security.audit_log
        if record.get("resource_type") == "authentication"
    ]
    assert auth_actions == [("login", "success"), ("logout", "success")]


def test_failed_logins_are_counted_and_repeated_failures_raise_alert():
    security = configured_security()

    assert security.login("missing") is False
    assert security.login("missing") is False
    assert security.login("missing") is False

    stats = security.login_statistics
    assert stats["failed"] == 3
    assert stats["by_user"]["missing"]["failed"] == 3
    alert = security.security_alerts[-1]
    assert alert["alert_rule"] == "repeated_failed_logins"
    assert alert["severity"] == "high"
    assert alert["outcome"] == "alerted"
    assert any(
        record.get("alert_rule") == "repeated_failed_logins"
        for record in security.audit_log
    )


def test_successful_login_resets_consecutive_failure_counter():
    security = configured_security()
    security.disable_user("alice")
    assert security.login("alice") is False
    assert security.login("alice") is False
    security.enable_user("alice")
    assert security.login("alice") is True
    security.logout()
    security.disable_user("alice")
    assert security.login("alice") is False
    assert not any(
        event.get("alert_rule") == "repeated_failed_logins"
        for event in security.security_alerts
    )


def test_forbidden_file_access_has_a_distinct_alert_rule():
    security = configured_security()
    assert security.authorize("alice", "delete", "/docs/report.txt") is False
    alert = security.security_alerts[-1]
    assert alert["alert_rule"] == "forbidden_file_access"



def test_milestone_security_dataset_has_expected_access_decisions():
    import json
    from pathlib import Path

    dataset_path = Path(__file__).parents[1] / "test_data" / "milestone4" / "security.json"
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    security = SecurityManager()
    for role in dataset["roles"]:
        security.create_role(role["name"], role["permissions"])
    for user in dataset["users"]:
        security.add_user(user["username"], user["roles"])

    assert len(dataset["users"]) >= 3
    assert len(dataset["roles"]) >= 2
    for operation in dataset["expected_operations"]:
        actual = security.authorize(
            operation["username"], operation["action"], operation["path"],
            resource=operation["resource"],
        )
        assert actual is (operation["expected"] == "allowed")


def test_disabling_or_removing_active_session_logs_out_first():
    security = configured_security()
    assert security.login("alice") is True
    security.disable_user("alice")
    assert security.current_session is None
    assert security.login_statistics["by_user"]["alice"]["logouts"] == 1

    security.enable_user("alice")
    assert security.login("alice") is True
    security.remove_user("alice")
    assert security.current_session is None
    assert security.login_statistics["by_user"]["alice"]["logouts"] == 2


def test_simulation_results_expose_session_statistics_and_authentication_events():
    security = configured_security()
    engine = SimulationEngine([Process("alice", 0, 1)], security_manager=security)

    assert security.login("alice") is True
    engine._sync_security_events()
    results = engine.results()

    assert results["security_current_session"] == "alice"
    assert results["security_login_statistics"]["successful"] == 1
    assert any(
        event["event_type"] == "authentication" and event["action"] == "login"
        for event in results["events"]
        if event["manager"] == "security"
    )


def test_simulation_reset_ends_session_and_clears_run_scoped_login_counters():
    security = configured_security()
    engine = SimulationEngine(
        [Process("alice", 0, 1)], security_manager=security,
        scenario_id="reset-scenario",
    )
    security.set_context(12, "reset-scenario")
    assert security.login("alice") is True
    assert security.login("unknown") is False
    assert security.login("unknown") is False
    audit_before_reset = len(security.audit_log)

    engine.reset()

    assert security.current_session is None
    assert security.login_statistics == {
        "successful": 0, "failed": 0, "logouts": 0, "by_user": {},
    }
    assert len(security.audit_log) == audit_before_reset + 1
    reset_logout = security.audit_log[-1]
    assert reset_logout["action"] == "logout"
    assert reset_logout["timestamp"] == 0
    assert reset_logout["scenario_id"] == "reset-scenario"
    assert "simulation was reset" in reset_logout["message"]
    assert any(
        event["action"] == "logout" and "simulation was reset" in event["message"]
        for event in engine.events
    )

    # Two pre-reset failures do not carry over into the new run's threshold.
    assert security.login("unknown") is False
    assert security.login_statistics["failed"] == 1
    new_alerts = [
        event for event in security.security_alerts
        if event.get("alert_rule") == "repeated_failed_logins"
    ]
    assert new_alerts == []
