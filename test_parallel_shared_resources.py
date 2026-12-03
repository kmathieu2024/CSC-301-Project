import json
from copy import deepcopy
from pathlib import Path
import app as app_module


def test_shared_manager_clock(monkeypatch):
    scenario = json.loads(
        Path("test_data/milestone4/parallel_integrated.json").read_text()
    )

    first = scenario["tasks"][0]
    second = scenario["tasks"][1]

    config = first["manager_requests"]
    if not any(
        user["username"] == second["task_id"]
        for user in config["security"]["users"]
    ):
        config["security"]["users"].append({
            "username": second["task_id"],
            "roles": ["worker"],
        })

    second["manager_requests"] = deepcopy(config)
    second["manager_requests"]["process"] = {
        "blocking_requests": {"2": 2},
        "device_requests": {
            "0": {
                "device_id": "keyboard",
                "operation": "READ",
            }
        },
    }

    calls = []
    original = app_module.build_simulation_candidate

    def tracked_builder(workload):
        calls.append({
            process["pid"] for process in workload["processes"]
        })
        return original(workload)

    monkeypatch.setattr(
        app_module,
        "build_simulation_candidate",
        tracked_builder,
    )

    with app_module.app.test_client() as client:
        response = client.post(
            "/api/parallel/tasks",
            json=scenario,
        )

    assert response.status_code == 200, response.get_json()

    result = response.get_json()

    assert calls == [{"P", "T2", "T3"}, {"P", "T2", "T3"}]

    events = {
        event["task_id"]: event
        for event in result["manager_events"]
    }

    assert events["P"]["manager_scope"] == "shared_clock"
    assert events["T2"]["latency"] >= 2

    assert events["P"]["file_tree"] == events["T2"]["file_tree"]
    assert events["P"]["device_outcomes"] == events["T2"]["device_outcomes"]

    for useful, reserved in zip(
        result["core_useful_utilization"],
        result["core_utilization"],
    ):
        assert 0 <= useful <= reserved <= 100
