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
