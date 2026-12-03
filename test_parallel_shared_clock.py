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
