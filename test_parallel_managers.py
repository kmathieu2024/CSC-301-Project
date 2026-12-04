import json
from pathlib import Path
from app import app


def test_parallel_manager_requests():
    scenario = json.loads(
        Path("test_data/milestone4/six_manager_integration.json").read_text()
    )

    process = scenario.pop("processes")[0]
    scenario["process"] = process

    with app.test_client() as client:
        response = client.post(
            "/api/parallel/tasks",
            json={
                "core_count": 2,
                "tasks": [
                    {
                        "task_id": "P",
                        "parent_job_id": "J1",
                        "arrival_time": 0,
                        "burst_time": 4,
                        "manager_requests": scenario,
                    }
                ],
            },
        )

    assert response.status_code == 200, response.get_json()

    result = response.get_json()
    event = result["manager_events"][0]

    assert event["latency"] > 0
    assert result["shared_manager_results"]["file_tree"] is not None
    assert result["shared_manager_results"]["security_events"]
    assert event["device_outcomes"]
    assert event["network_outcomes"]
