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

    assert result["shared_manager_results"]["file_tree"]
    assert "file_tree" not in events["P"]
    assert "file_tree" not in events["T2"]
    assert events["P"]["device_outcomes"]
    assert events["T2"]["device_outcomes"]

    assert all(
        item["pid"] == "P"
        for item in events["P"]["device_outcomes"].values()
    )

    assert all(
        item["pid"] == "T2"
        for item in events["T2"]["device_outcomes"].values()
    )

    for useful, reserved in zip(
        result["core_useful_utilization"],
        result["core_utilization"],
    ):
        assert 0 <= useful <= reserved <= 100


def run_shared_workload(tasks):
    with app_module.app.test_client() as client:
        response = client.post(
            "/api/parallel/tasks",
            json={"core_count": 2, "tasks": tasks}
        )

    assert response.status_code == 200, response.get_json()
    return response.get_json()


def make_task(pid, requests, dependencies=None):
    return {
        "task_id": pid,
        "parent_job_id": "J1",
        "arrival_time": 0,
        "burst_time": 4,
        "dependencies": dependencies or [],
        "manager_requests": requests,
    }


def test_quantitative_shared_device_queue():
    config = {
        "devices": [{
            "device_id": "keyboard",
            "device_type": "KEYBOARD",
            "default_service_time": 5,
        }],
        "process": {
            "device_requests": {
                "0": {
                    "device_id": "keyboard",
                    "operation": "READ"
                }
            }
        }
    }

    result = run_shared_workload([
        make_task("A", deepcopy(config)),
        make_task("B", deepcopy(config)),
    ])

    shared = result["shared_manager_results"]
    requests = list(shared["device_metrics"]["requests"].values())

    requests.sort(key=lambda item: item["start_time"])

    assert len(requests) == 2
    assert requests[0]["queue_waiting_time"] == 0
    assert requests[1]["queue_waiting_time"] == 5
    assert requests[0]["finish_time"] == requests[1]["start_time"]
    assert all(item["outcome"] == "COMPLETED" for item in requests)


def test_cross_task_filesystem_persistence():
    result = run_shared_workload([
        make_task("A", {
            "process": {
                "file_requests": {
                    "0": "CREATE /shared.txt",
                    "1": 'WRITE /shared.txt "Shared data"'
                }
            }
        }),
        make_task("B", {
            "process": {
                "file_requests": {
                    "0": "READ /shared.txt"
                }
            }
        }, dependencies=["A"])
    ])

    shared = result["shared_manager_results"]

    assert any(
        node["name"] == "shared.txt"
        for node in shared["file_tree"]["children"]
    )

    reads = [
        event for event in result["manager_timeline"]
        if event["manager"] == "file"
        and event["entity_id"] == "B"
    ]

    assert len(reads) == 1
    assert reads[0]["outcome"] == "success"
    assert reads[0]["message"] == "Shared data"


def test_quantitative_shared_network_link():
    config = {
        "network": {
            "nodes": [
                {"node_id": "a"},
                {"node_id": "b"},
                {"node_id": "c"},
            ],
            "links": [{
                "link_id": "ab",
                "source": "a",
                "destination": "b",
                "bandwidth_bytes_per_time_unit": 100,
                "propagation_delay": 1,
                "queue_capacity_packets": 4,
            }]
        },
        "process": {
            "network_requests": {
                "0": {
                    "source": "a",
                    "destination": "b",
                    "size_bytes": 200,
                }
            }
        }
    }

    result = run_shared_workload([
        make_task("A", deepcopy(config)),
        make_task("B", deepcopy(config)),
    ])

    shared = result["shared_manager_results"]
    outcomes = sorted(
        shared["network_outcomes"].values(),
        key=lambda item: item["timestamp"]
    )

    assert len(outcomes) == 2
    assert {item["pid"] for item in outcomes} == {"A", "B"}
    assert outcomes[1]["timestamp"] - outcomes[0]["timestamp"] == 2
