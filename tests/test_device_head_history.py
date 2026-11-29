"""Committed head history is a passive projection of completed movement only."""

import json
from copy import deepcopy
from dataclasses import replace

import pytest

from src.core.process import Process
from src.core.simulation import SimulationEngine
from src.managers.device import DeviceManager, DeviceType, OperationKind, SchedulingPolicy
from tests.test_device_integration import device_execution_state
from tests.test_device_manager import config, drain, finish, spec


def assert_history_accounting(device: DeviceManager, timestamp: float) -> dict:
    """Check history against independently maintained runtime and movement metrics."""
    snapshot = device.snapshot(timestamp)
    for name, points in snapshot["head_history"].items():
        metric = snapshot["metrics"]["devices"][name]
        assert sum(point["movement"] for point in points) == metric["head_movement"]
        assert points[-1]["cylinder"] == snapshot["devices"][name]["head_position"]
        assert [p["timestamp"] for p in points] == sorted(p["timestamp"] for p in points)
        assert [p["sequence"] for p in points] == list(range(len(points)))
    json.dumps(snapshot, allow_nan=False)
    return snapshot


@pytest.mark.parametrize("epoch", [0, 7.5, 1e308])
def test_initial_position_epoch_and_detached_projection(epoch: float) -> None:
    device = DeviceManager([config()], timestamp=epoch)
    before = deepcopy(vars(device))
    expected = [{"sequence": 0, "timestamp": epoch, "cylinder": 50,
                 "event": "INITIAL", "movement": 0, "source_cylinder": None,
                 "target_cylinder": 50, "request_id": None}]
    assert device.head_history(epoch) == {"disk": expected}
    for _ in range(3):
        history = device.snapshot(epoch)["head_history"]
        history["disk"][0]["cylinder"] = -1
        history["disk"].clear()
        assert device.head_history(epoch) == {"disk": expected}
    assert vars(device) == before


@pytest.mark.parametrize("policy,path,movement", [
    (SchedulingPolicy.FCFS, [50, 60, 20, 70], 100),
    (SchedulingPolicy.SSTF, [50, 60, 70, 20], 70),
    (SchedulingPolicy.SCAN, [50, 60, 70, 99, 20], 128),
])
def test_reference_policies_use_actual_completed_operations(
    policy: SchedulingPolicy, path: list[int], movement: int,
) -> None:
    device = DeviceManager([config(policy)])
    for index, cylinder in enumerate((60, 20, 70)):
        device.submit_request(f"P{index}", spec(cylinder), 0)
    end = drain(device)
    snapshot = assert_history_accounting(device, end)
    points = snapshot["head_history"]["disk"]
    assert [p["cylinder"] for p in points] == path
    assert sum(p["movement"] for p in points) == movement
    for point in points[1:]:
        operation = next(op for op in snapshot["timeline"] if
                         op["end"] == point["timestamp"] and
                         op["target_cylinder"] == point["cylinder"])
        assert point["source_cylinder"] == operation["source_cylinder"]
        assert point["request_id"] == operation["request_id"]
    endpoints = [p for p in points if p["event"] == "SCAN_ENDPOINT_COMPLETED"]
    assert len(endpoints) == int(policy == SchedulingPolicy.SCAN)
    assert all(p["request_id"] is None for p in endpoints)
    assert sum(m["service_time"] for m in snapshot["metrics"]["requests"].values()) == 6


def test_multiple_disks_have_independent_geometry_and_no_peripheral_history() -> None:
    second = replace(config(device_id="other"), disk=replace(
        config().disk, min_cylinder=100, max_cylinder=199, initial_head=150))
    device = DeviceManager([config(), second,
        config(device_id="printer", kind=DeviceType.PRINTER),
        config(device_id="keyboard", kind=DeviceType.KEYBOARD)])
    device.submit_request("P", spec(60), 0)
    device.submit_request("Q", spec(170, device_id="other"), 0)
    snapshot = assert_history_accounting(device, drain(device))
    assert set(snapshot["head_history"]) == {"disk", "other"}
    assert [p["cylinder"] for p in snapshot["head_history"]["disk"]] == [50, 60]
    assert [p["cylinder"] for p in snapshot["head_history"]["other"]] == [150, 170]


@pytest.mark.parametrize("kind", [DeviceType.PRINTER, DeviceType.KEYBOARD])
def test_peripheral_only_has_no_head_history(kind: DeviceType) -> None:
    device = DeviceManager([config(kind=kind)])
    assert device.head_history(0) == {}
    assert device.snapshot(0)["head_history"] == {}


@pytest.mark.parametrize("seek", [0, 1])
def test_zero_distance_request_does_not_invent_a_seek(seek: float) -> None:
    device = DeviceManager([config(seek=seek, service=0)])
    device.submit_request("P", spec(50), 0)
    operation = device.schedule_io("disk", 0)
    assert operation.kind == OperationKind.SERVICE
    finish(device, "disk", operation)
    snapshot = assert_history_accounting(device, 0)
    assert len(snapshot["head_history"]["disk"]) == 1


@pytest.mark.parametrize("policy", list(SchedulingPolicy))
def test_zero_duration_and_equal_timestamp_commits_keep_sequence(
    policy: SchedulingPolicy,
) -> None:
    device = DeviceManager([config(policy, seek=0, service=0)])
    for index, cylinder in enumerate((60, 20, 70)):
        device.submit_request(str(index), spec(cylinder), 0)
    assert drain(device) == 0
    points = assert_history_accounting(device, 0)["head_history"]["disk"]
    assert all(p["timestamp"] == 0 for p in points)
    assert len(points) == (5 if policy == SchedulingPolicy.SCAN else 4)
    assert points[-1]["cylinder"] == (20 if policy != SchedulingPolicy.FCFS else 70)


def test_active_seek_even_at_due_timestamp_is_not_a_commit() -> None:
    device = DeviceManager([config()])
    device.submit_request("P", spec(), 0)
    operation = device.schedule_io("disk", 0)
    for timestamp in (0, 5, 10):
        snapshot = assert_history_accounting(device, timestamp)
        assert snapshot["timeline"][-1]["status"] == "active"
        assert len(snapshot["head_history"]["disk"]) == 1
    service = finish(device, "disk", operation).next_operation
    points = assert_history_accounting(device, 10)["head_history"]["disk"]
    assert [(p["timestamp"], p["cylinder"]) for p in points] == [(0, 50), (10, 60)]
    assert service.kind == OperationKind.SERVICE


@pytest.mark.parametrize("action", ["failure", "cancel"])
def test_aborted_seek_and_stale_callback_cannot_create_movement(action: str) -> None:
    device = DeviceManager([config()])
    request = device.submit_request("P", spec(), 0)
    operation = device.schedule_io("disk", 0)
    if action == "failure":
        device.fail_device("disk", 5, "broken")
        device.recover_device("disk", 5)
    else:
        device.cancel_request(request, 5)
    before = deepcopy(vars(device))
    with pytest.raises(ValueError, match="Stale"):
        finish(device, "disk", operation)
    assert vars(device) == before
    snapshot = assert_history_accounting(device, 5)
    assert len(snapshot["head_history"]["disk"]) == 1
    assert snapshot["metrics"]["devices"]["disk"]["busy_time"] == 5


def test_aborted_scan_endpoint_is_not_head_movement() -> None:
    device = DeviceManager([config(SchedulingPolicy.SCAN)])
    device.submit_request("P", spec(20), 0)
    endpoint = device.schedule_io("disk", 0)
    assert endpoint.kind == OperationKind.SCAN_ENDPOINT
    device.fail_device("disk", 5, "broken")
    device.recover_device("disk", 6)
    snapshot = assert_history_accounting(device, 6)
    assert snapshot["timeline"][0]["status"] == "aborted"
    assert len(snapshot["head_history"]["disk"]) == 1


@pytest.mark.parametrize("action", ["failure", "cancel"])
def test_completed_seek_survives_service_abort_and_recovery(action: str) -> None:
    device = DeviceManager([config()])
    request = device.submit_request("P", spec(), 0)
    seek = device.schedule_io("disk", 0)
    service = finish(device, "disk", seek).next_operation
    if action == "failure":
        device.fail_device("disk", 11, "broken")
        device.recover_device("disk", 11)
    else:
        device.cancel_request(request, 11)
    points = assert_history_accounting(device, 11)["head_history"]["disk"]
    assert [(p["timestamp"], p["cylinder"]) for p in points] == [(0, 50), (10, 60)]
    device.submit_request("Q", spec(20), 11)
    new_seek = device.schedule_io("disk", 11)
    before = deepcopy(vars(device))
    with pytest.raises(ValueError, match="Stale"):
        finish(device, "disk", service)
    assert vars(device) == before
    assert new_seek.source_cylinder == 60
    end = drain(device, 11)
    points = assert_history_accounting(device, end)["head_history"]["disk"]
    assert [(p["timestamp"], p["cylinder"]) for p in points] == [(0, 50), (10, 60), (51, 20)]


def test_reset_changes_epoch_and_replay_discards_old_history() -> None:
    device = DeviceManager([config()])
    device.submit_request("P", spec(), 0)
    end = drain(device)
    expected = device.head_history(end)
    device.reset(7.5)
    assert device.head_history(7.5)["disk"][0]["timestamp"] == 7.5
    assert len(device.head_history(7.5)["disk"]) == 1
    device.reset(0)
    device.submit_request("P", spec(), 0)
    assert device.head_history(drain(device)) == expected


@pytest.mark.parametrize("timestamp", [-1, True, float("nan"), float("inf"), "0"])
def test_history_uses_existing_read_timestamp_validation(timestamp: object) -> None:
    device = DeviceManager([config()])
    before = deepcopy(vars(device))
    with pytest.raises(ValueError):
        device.head_history(timestamp)
    assert vars(device) == before


def test_history_and_results_reads_cannot_deliver_pending_failure() -> None:
    device = DeviceManager([config()])
    process = Process("P", 0, 1, device_requests={0: spec()})
    engine = SimulationEngine([process], device_manager=device)
    engine.step()
    engine.step()
    engine.advance_time(10)  # Seek commits; reserved service is still active.
    device.fail_device("disk", 10, "broken")
    calls = []
    original = engine.scheduler.on_ready

    def ready(process: Process, timestamp: float) -> None:
        calls.append((process.pid, timestamp))
        return original(process, timestamp)

    engine.scheduler.on_ready = ready
    before = device_execution_state(engine)
    for _ in range(3):
        assert device.head_history(10) == device.snapshot(10)["head_history"]
        assert engine.results()["device_head_history"] == device.head_history(10)
        assert device_execution_state(engine) == before
    assert process.blocked_time == 0
    assert calls == []
    engine.apply_device_update()
    assert calls == [("P", 10)]
    assert process.blocked_time == 10
    assert len(engine._device_outcomes) == 1


def test_repeated_cylinders_preserve_only_real_seek_operations() -> None:
    device = DeviceManager([config(service=0)])
    for index, cylinder in enumerate((60, 60, 50, 60)):
        device.submit_request(str(index), spec(cylinder), 0)
    points = assert_history_accounting(device, drain(device))["head_history"]["disk"]
    assert [p["cylinder"] for p in points] == [50, 60, 50, 60]
    assert [p["movement"] for p in points] == [0, 10, 10, 10]
