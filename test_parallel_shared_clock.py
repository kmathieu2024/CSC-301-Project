from app import app


def run_workload(tasks, cores=1):
    with app.test_client() as client:
        response = client.post(
            "/api/parallel/tasks",
            json={"core_count": cores, "tasks": tasks},
        )
    assert response.status_code == 200, response.get_json()
    return response.get_json()


def test_blocked_task_releases_core():
    result = run_workload([
        {
            "task_id": "A",
            "parent_job_id": "J1",
            "arrival_time": 0,
            "burst_time": 4,
            "manager_requests": {
                "process": {
                    "blocking_requests": {"1": 10}
                }
            }
        },
        {
            "task_id": "B",
            "parent_job_id": "J1",
            "arrival_time": 0,
            "burst_time": 2
        }
    ])

    states = {
        t["task_id"]: t for t in result["task_states"]
    }

    assert states["B"]["completion_time"] < states["A"]["completion_time"]
    assert result["manager_timing_model"] == "shared_clock"


def test_fifo_memory_bus():
    result = run_workload([
        {
            "task_id": "A",
            "parent_job_id": "J1",
            "arrival_time": 0,
            "burst_time": 4,
            "memory_address": 0
        },
        {
            "task_id": "B",
            "parent_job_id": "J1",
            "arrival_time": 0,
            "burst_time": 4,
            "memory_address": 8
        }
    ], cores=2)

    events = result["memory_bus_events"]

    assert len(events) == 2
    assert events[0]["service_end"] <= events[1]["service_start"]
    assert events[1]["waiting_time"] > 0
    assert result["memory_contention_time"] == sum(
        e["waiting_time"] for e in events
    )


def test_cpu_accounting():
    result = run_workload([
        {
            "task_id": "A",
            "parent_job_id": "J1",
            "arrival_time": 0,
            "burst_time": 4,
            "manager_requests": {
                "process": {
                    "blocking_requests": {"1": 10}
                }
            }
        }
    ])

    assert result["core_utilization"][0] < 100
    assert result["core_useful_utilization"][0] < 100
    assert result["manager_service_time"] == 10


def test_priority_aware_dispatch():
    result = run_workload([
        {
            "task_id": "A",
            "parent_job_id": "J1",
            "arrival_time": 0,
            "burst_time": 4,
            "priority": 5,
        },
        {
            "task_id": "B",
            "parent_job_id": "J1",
            "arrival_time": 0,
            "burst_time": 2,
            "priority": 1,
        },
    ])

    assert result["timeline"][0]["pid"] == "B"


def test_integrated_scenario_loader():
    import json
    from pathlib import Path

    expected = json.loads(
        Path(
            "test_data/milestone4/parallel_integrated.json"
        ).read_text()
    )

    with app.test_client() as client:
        response = client.get("/api/parallel/demo")

    assert response.status_code == 200
    assert response.get_json() == expected


def test_parallel_engine_isolation(monkeypatch):
    import app as app_module
    from copy import deepcopy

    original = app_module.build_simulation_candidate
    engines = []

    def track(workload):
        engine = original(workload)
        engines.append(engine)
        return engine

    active = original({
        "algorithm": "FCFS",
        "configuration": {},
        "processes": [
            {
                "pid": "ACTIVE",
                "arrival_time": 0,
                "burst_time": 10,
            }
        ],
    })

    before = deepcopy(active.results())

    monkeypatch.setattr(
        app_module,
        "build_simulation_candidate",
        track,
    )

    run_workload([
        {
            "task_id": "T1",
            "parent_job_id": "J1",
            "arrival_time": 0,
            "burst_time": 4,
            "memory_address": 0,
        }
    ], cores=2)

    assert len(engines) == 2
    assert engines[0] is not engines[1]
    assert all(engine is not active for engine in engines)
    assert active.results() == before


def test_active_dashboard_simulation_is_unchanged(monkeypatch):
    import app as app_module
    from copy import deepcopy

    active = app_module.build_simulation_candidate({
        "algorithm": "FCFS",
        "configuration": {},
        "processes": [
            {
                "pid": "ACTIVE",
                "arrival_time": 0,
                "burst_time": 10,
            }
        ],
    })

    monkeypatch.setattr(app_module, "engine", active)

    before = deepcopy(active.results())

    with app.test_client() as client:
        demo = client.get("/api/parallel/demo")
        assert demo.status_code == 200

        response = client.post(
            "/api/parallel/tasks",
            json=demo.get_json(),
        )

        assert response.status_code == 200, response.get_json()

    assert app_module.engine is active
    assert active.results() == before


def test_pending_device_events_after_cpu_completion():
    result = run_workload([
        {
            "task_id": "A",
            "parent_job_id": "J1",
            "arrival_time": 0,
            "burst_time": 2,
            "manager_requests": {
                "devices": [
                    {
                        "device_id": "keyboard",
                        "device_type": "KEYBOARD",
                        "default_service_time": 1
                    }
                ],
                "device_events": [
                    {
                        "timestamp": 20,
                        "action": "DEVICE_FAIL",
                        "device_id": "keyboard",
                        "reason": "Test failure"
                    },
                    {
                        "timestamp": 25,
                        "action": "DEVICE_RECOVER",
                        "device_id": "keyboard"
                    }
                ]
            }
        }
    ])

    assert result["cpu_completion_time"] == 4
    assert result["makespan"] == 25
    assert result["manager_drain_time"] == 21


def test_pending_network_events_after_cpu_completion():
    result = run_workload([
        {
            "task_id": "A",
            "parent_job_id": "J1",
            "arrival_time": 0,
            "burst_time": 2,
            "manager_requests": {
                "network": {
                    "nodes": [
                        {"node_id": "a"},
                        {"node_id": "b"}
                    ],
                    "links": [{
                        "link_id": "ab",
                        "source": "a",
                        "destination": "b",
                        "bandwidth_bytes_per_time_unit": 100,
                        "propagation_delay": 1,
                        "queue_capacity_packets": 4
                    }],
                    "events": [
                        {
                            "timestamp": 20,
                            "action": "LINK_DOWN",
                            "link_id": "ab"
                        },
                        {
                            "timestamp": 25,
                            "action": "LINK_UP",
                            "link_id": "ab"
                        }
                    ]
                }
            }
        }
    ])

    assert result["cpu_completion_time"] == 4
    assert result["makespan"] == 25
    assert result["manager_drain_time"] == 21


def test_parallel_process_event_logging():
    result = run_workload([
        {
            "task_id": "A",
            "parent_job_id": "J1",
            "arrival_time": 0,
            "burst_time": 2
        }
    ])

    events = [
        event for event in result["manager_timeline"]
        if event["manager"] == "process"
    ]

    assert any(
        event["event_type"] == "dispatch"
        for event in events
    )

    assert any(
        event["event_type"] == "completion"
        for event in events
    )


def test_synchronization_contention_matches_waiting():
    with app.test_client() as client:
        response = client.post("/api/parallel/tasks", json={
            "core_count": 2,
            "tasks": [
                {
                    "task_id": "A",
                    "parent_job_id": "J1",
                    "arrival_time": 0,
                    "burst_time": 4,
                    "required_resource": "lock"
                },
                {
                    "task_id": "B",
                    "parent_job_id": "J1",
                    "arrival_time": 0,
                    "burst_time": 4,
                    "required_resource": "lock"
                }
            ],
            "resources": {
                "lock": {"type": "mutex"}
            }
        })

    assert response.status_code == 200
    result = response.get_json()

    assert result["synchronization_wait_time"] > 0
    assert (
        result["synchronization_contention_time"]
        == result["synchronization_wait_time"]
    )


def test_pending_network_events_after_cpu_completion():
    result = run_workload([
        {
            "task_id": "A",
            "parent_job_id": "J1",
            "arrival_time": 0,
            "burst_time": 2,
            "manager_requests": {
                "network": {
                    "nodes": [
                        {"node_id": "a"},
                        {"node_id": "b"}
                    ],
                    "links": [{
                        "link_id": "ab",
                        "source": "a",
                        "destination": "b",
                        "bandwidth_bytes_per_time_unit": 100,
                        "propagation_delay": 1,
                        "queue_capacity_packets": 4
                    }],
                    "events": [
                        {
                            "timestamp": 20,
                            "action": "LINK_DOWN",
                            "link_id": "ab"
                        },
                        {
                            "timestamp": 25,
                            "action": "LINK_UP",
                            "link_id": "ab"
                        }
                    ]
                }
            }
        }
    ])

    assert result["cpu_completion_time"] == 4
    assert result["makespan"] == 25
    assert result["manager_drain_time"] == 21


def test_parallel_process_event_logging():
    result = run_workload([
        {
            "task_id": "A",
            "parent_job_id": "J1",
            "arrival_time": 0,
            "burst_time": 2
        }
    ])

    events = [
        event for event in result["manager_timeline"]
        if event["manager"] == "process"
    ]

    assert any(
        event["event_type"] == "dispatch"
        for event in events
    )

    assert any(
        event["event_type"] == "completion"
        for event in events
    )


def test_synchronization_contention_matches_waiting():
    with app.test_client() as client:
        response = client.post("/api/parallel/tasks", json={
            "core_count": 2,
            "tasks": [
                {
                    "task_id": "A",
                    "parent_job_id": "J1",
                    "arrival_time": 0,
                    "burst_time": 4,
                    "required_resource": "lock"
                },
                {
                    "task_id": "B",
                    "parent_job_id": "J1",
                    "arrival_time": 0,
                    "burst_time": 4,
                    "required_resource": "lock"
                }
            ],
            "resources": {
                "lock": {"type": "mutex"}
            }
        })

    assert response.status_code == 200
    result = response.get_json()

    assert result["synchronization_wait_time"] > 0
    assert (
        result["synchronization_contention_time"]
        == result["synchronization_wait_time"]
    )


def test_final_parallel_acceptance():
    import json
    from pathlib import Path

    scenario = json.loads(
        Path("test_data/milestone4/parallel_acceptance.json").read_text()
    )

    with app.test_client() as client:
        response = client.post("/api/parallel/tasks", json=scenario)

    assert response.status_code == 200, response.get_json()

    result = response.get_json()
    shared = result["shared_manager_results"]

    assert all(
        task["state"] == "TERMINATED"
        for task in result["task_states"]
    )

    assert any(
        event["outcome"] == "denied"
        for event in shared["security_events"]
    )

    assert any(
        event["event_type"] == "device_failure"
        for event in result["manager_timeline"]
    )

    assert shared["devices"]["keyboard"]["state"] == "IDLE"

    assert any(
        item["outcome"] == "FAILED"
        for item in shared["device_outcomes"].values()
    )

    assert any(
        item["outcome"] == "DELIVERED"
        for item in shared["network_outcomes"].values()
    )

    assert all(
        frame["pid"] is None
        for frame in shared["memory_frames"]
    )

    assert {
        event["manager"]
        for event in result["manager_timeline"]
    } >= {
        "process", "memory", "file",
        "device", "security", "network"
    }
