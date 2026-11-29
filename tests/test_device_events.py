"""Scheduled Device controls preserve lifecycle, ordering and passive snapshots."""

from copy import deepcopy
from dataclasses import FrozenInstanceError, replace

import pytest

from src.core.process import Process, ProcessState
from src.core.simulation import SimulationEngine, SimulationExecutionError
from src.managers.device import DeviceEventAction, DeviceLifecycleEvent, DeviceManager
from src.managers.device.json_inputs import parse_device_events
from tests.test_device_integration import device_execution_state, manager, spec


def control(
    timestamp: object = 1, action: object = "DEVICE_FAIL",
    device_id: object = "d0", **fields: object,
) -> dict[str, object]:
    """Build a valid JSON control, allowing explicit malformed overrides."""
    result = {"timestamp": timestamp, "action": action, "device_id": device_id}
    if action == "DEVICE_FAIL":
        result["reason"] = "test failure"
    return {**result, **fields}


def controls(
    device: DeviceManager, values: object,
) -> tuple[DeviceLifecycleEvent, ...]:
    """Use the shared parser rather than bypassing domain validation."""
    return parse_device_events(values, {k: r.config for k, r in device.devices.items()})


@pytest.mark.parametrize("bad", [True, False, -1, float("nan"), float("inf"),
                                  -float("inf"), "1", None, [], {}, 10**400])
def test_invalid_timestamps(bad: object) -> None:
    with pytest.raises(ValueError):
        controls(manager(), [control(timestamp=bad)])


@pytest.mark.parametrize("event", [
    {}, {"timestamp": 1}, control(action="FAIL"), control(action=["DEVICE_FAIL"]),
    control(action={}), control(action=True), control(action=None),
    control(device_id="unknown"), control(reason=""), control(reason=" padded "),
    control(reason=None), control(reason=1), control(extra=1),
    control(action="DEVICE_RECOVER", reason=None),
    control(action="DEVICE_RECOVER", reason="not allowed"),
])
def test_invalid_event_fields(event: object) -> None:
    with pytest.raises(ValueError):
        controls(manager(), [event])


@pytest.mark.parametrize("events", [None, {}, "DEVICE_FAIL", [None], [1]])
def test_malformed_collections(events: object) -> None:
    with pytest.raises(ValueError):
        controls(manager(), events)


def test_frozen_controls_detached_and_validated_before_reset() -> None:
    device = manager()
    records = controls(device, [control(), control(2, "DEVICE_RECOVER")])
    assert isinstance(records[0], DeviceLifecycleEvent)
    assert records[0].action == DeviceEventAction.DEVICE_FAIL
    with pytest.raises(FrozenInstanceError):
        records[0].timestamp = 5
    values = list(records)
    engine = SimulationEngine([Process("P", 0, 1)], device_manager=device,
                              device_events=values)
    values.clear()
    assert engine.device_events == records
    before = deepcopy(vars(device))
    process = Process("Q", 0, 1)
    with pytest.raises(ValueError):
        SimulationEngine([process], device_manager=device,
                         device_events=[replace(records[0], action="DEVICE_FAIL")])
    assert vars(device) == before
    assert process.state == ProcessState.NEW
    with pytest.raises(ValueError):
        SimulationEngine([process], device_events=records)


@pytest.mark.parametrize("events", [(), []])
def test_empty_controls_and_legacy_workload(events: tuple | list) -> None:
    engine = SimulationEngine([Process("P", 0, 1)], device_manager=manager(),
                              device_events=events)
    result = engine.run()
    assert result["current_time"] == 1
    assert result["device_scheduled_events"] == []
    assert result["device_controls_pending"] == 0


def test_future_controls_after_cpu_completion_and_reset_replay() -> None:
    device = manager()
    engine = SimulationEngine([Process("P", 0, 1)], device_manager=device,
                              device_events=controls(device, [
                                  control(5), control(6, "DEVICE_RECOVER")]))
    engine.step()
    at_cpu_end = engine.step()
    assert at_cpu_end["current_time"] == 1
    assert engine.completed == 1 and engine._unfinished()
    assert at_cpu_end["device_controls_pending"] == 2
    first = engine.run()
    assert first["current_time"] == 6
    assert first["devices"]["d0"]["state"] == "IDLE"
    assert first["device_metrics"]["devices"]["d0"]["unavailable_time"] == 1
    assert first["device_controls_pending"] == 0
    engine.reset()
    assert engine.results()["device_controls_pending"] == 2
    assert engine.run() == first


@pytest.mark.parametrize("pid, outcome", [("A", "COMPLETED"), ("z", "FAILED"),
                                          ("d0", "FAILED")])
def test_control_completion_ties_use_owner_target_and_insertion(
    pid: str, outcome: str,
) -> None:
    device = manager(service=2)
    engine = SimulationEngine([Process(pid, 0, 1, device_requests={0: spec()})],
        device_manager=device, device_events=controls(device, [control(2)]))
    result = engine.run()
    assert next(iter(result["device_requests"].values()))["state"] == outcome
    assert engine.processes[0].blocked_time == 2
    assert len(result["device_outcomes"]) == 1
    assert result["device_metrics"]["devices"]["d0"]["interrupt_count"] == 1


@pytest.mark.parametrize("invalid", ["repeat", "recover_first", "recovery_without_failure"])
def test_invalid_lifecycle_transitions_seal_run_until_reset(invalid: str) -> None:
    device = manager()
    values = {"repeat": [control(1), control(1)],
              "recover_first": [control(1, "DEVICE_RECOVER"), control(1)],
              "recovery_without_failure": [control(1, "DEVICE_RECOVER")]}[invalid]
    engine = SimulationEngine([Process("P", 0, 1)], device_manager=device,
                              device_events=controls(device, values))
    with pytest.raises(SimulationExecutionError):
        engine.run()
    with pytest.raises(SimulationExecutionError):
        engine.step()
    assert engine.execution_error is not None
    engine.reset()
    assert engine.execution_error is None
    assert device.devices["d0"].state.value == "IDLE"


def test_same_time_fail_then_recover_preserves_configured_order() -> None:
    device = manager()
    engine = SimulationEngine([Process("P", 0, 1)], device_manager=device,
        device_events=controls(device, [control(1), control(1, "DEVICE_RECOVER")]))
    result = engine.run()
    assert [e["event_type"] for e in result["device_events"]] == [
        "device_failure", "device_idle"]
    assert result["devices"]["d0"]["state"] == "IDLE"
    assert result["device_metrics"]["devices"]["d0"]["unavailable_time"] == 0


@pytest.mark.parametrize("disk", [False, True])
def test_failure_aborts_service_or_seek_without_partial_head_commit(disk: bool) -> None:
    device = manager(service=10, disk=disk)
    process = Process("P", 0, 1, device_requests={0: spec(cylinder=60 if disk else None)})
    engine = SimulationEngine([process], device_manager=device,
        device_events=controls(device, [control(2), control(3, "DEVICE_RECOVER")]))
    result = engine.run()
    metric = result["device_metrics"]["devices"]["d0"]
    assert (metric["failed"], metric["completed"], metric["busy_time"]) == (1, 0, 2)
    assert metric["head_movement"] == 0
    assert result["device_timeline"][0]["status"] == "aborted"
    assert process.blocked_time == 2
    if disk:
        assert result["devices"]["d0"]["head_position"] == 50
    assert len(result["device_outcomes"]) == 1


def test_failure_during_scan_endpoint_fails_queue_without_committing_travel() -> None:
    from src.managers.device import SchedulingPolicy
    device = manager(service=2, disk=True, policy=SchedulingPolicy.SCAN)
    engine = SimulationEngine([
        Process("A", 0, 1, device_requests={0: spec(cylinder=60)}),
        Process("B", 0, 1, device_requests={0: spec(cylinder=20)}),
    ], device_manager=device, device_events=controls(device, [
        control(13), control(14, "DEVICE_RECOVER")]))
    result = engine.run()
    endpoint = next(op for op in result["device_timeline"] if op["kind"] == "SCAN_ENDPOINT")
    assert (endpoint["started_at"], endpoint["end"], endpoint["status"]) == (12, 13, "aborted")
    assert endpoint["head_movement"] == 0
    assert result["devices"]["d0"]["head_position"] == 60
    assert result["device_metrics"]["devices"]["d0"]["head_movement"] == 10
    assert [r["state"] for r in result["device_requests"].values()] == ["COMPLETED", "FAILED"]


def test_active_queued_failures_leave_independent_device_and_notifications_intact() -> None:
    device = manager(service=10, count=2)
    engine = SimulationEngine([
        Process(pid, 0, 1, device_requests={0: spec(dev)})
        for pid, dev in [("A", "d0"), ("B", "d0"), ("C", "d1")]
    ], device_manager=device, device_events=controls(device, [
        control(2), control(3, "DEVICE_RECOVER")]))
    first = engine.run()
    assert [p.blocked_time for p in engine.processes] == [2, 2, 10]
    assert len(first["device_outcomes"]) == 3
    assert first["device_metrics"]["devices"]["d0"]["failed"] == 2
    assert first["device_metrics"]["devices"]["d1"]["completed"] == 1
    assert len([e for e in first["events"] if e["action"] == "device_interrupt"]) == 3
    engine.apply_device_update()
    assert engine.results() == first
    engine.reset()
    assert engine.run() == first


def test_submission_while_failed_rejects_without_orphan_or_automatic_retry() -> None:
    device = manager()
    process = Process("P", 3, 1, device_requests={0: spec()})
    engine = SimulationEngine([process], device_manager=device,
        device_events=controls(device, [control(1), control(5, "DEVICE_RECOVER")]))
    with pytest.raises(SimulationExecutionError, match="offline/failed"):
        engine.run()
    assert device.requests == {}
    assert engine._device_waiting == {} and engine._device_submitted == {}
    assert process.state != ProcessState.WAITING and process.blocked_time == 0
    assert not any(e[3] == "device_complete" for e in engine.event_queue)


def test_polling_steps_stale_callbacks_and_reset_equal_run() -> None:
    device = manager(service=10)
    engine = SimulationEngine([Process("P", 0, 1, device_requests={0: spec()})],
        device_manager=device, device_events=controls(device, [
            control(2), control(3, "DEVICE_RECOVER")]))
    expected = engine.run()
    engine.reset()
    for _ in range(30):
        before = device_execution_state(engine)
        for _ in range(3):
            engine.results()
        assert device_execution_state(engine) == before
        engine.step()
        if not engine._unfinished():
            break
    else:
        pytest.fail("Scheduled controls did not finish")
    assert engine.results() == expected


def test_device_and_network_controls_share_existing_insertion_order() -> None:
    from src.managers.network import NetworkManager, NetworkTopologyEvent, TopologyAction
    from tests.test_network_manager import config
    device = manager()
    network = NetworkManager(config())
    engine = SimulationEngine([Process("P", 0, 1)], device_manager=device,
        device_events=controls(device, [control(2)]), network_manager=network,
        network_events=[NetworkTopologyEvent(timestamp=2, action=TopologyAction.NODE_DOWN,
                                             node_id="a")])
    result = engine.run()
    at_time = [event for event in result["events"] if event["timestamp"] == 2]
    assert at_time[0]["manager"] == "network"  # target a precedes target d0
    assert at_time[-1]["event_type"] == "device_failure"


def test_failed_callback_is_stale_even_when_later_controls_keep_run_alive() -> None:
    device = manager(service=10)
    engine = SimulationEngine([Process("P", 0, 1, device_requests={0: spec()})],
        device_manager=device, device_events=controls(device, [
            control(2), control(20, "DEVICE_RECOVER")]))
    engine.step()
    engine.step()
    operation = device.devices["d0"].active_operation
    engine.reset()
    engine._complete_device_operation("d0", operation)
    assert engine.results()["device_controls_pending"] == 2
    engine.step()
    engine.step()
    operation = device.devices["d0"].active_operation
    engine.schedule_event(operation.due_at, "device_complete", ("d0", operation))
    result = engine.run()
    assert result["current_time"] == 20
    assert len(result["device_outcomes"]) == 1
    assert result["device_metrics"]["devices"]["d0"]["completed"] == 0
    assert result["device_metrics"]["devices"]["d0"]["interrupt_count"] == 1
    engine.reset()
    engine._complete_device_operation("d0", operation)
    assert engine.results()["device_requests"] == {}
