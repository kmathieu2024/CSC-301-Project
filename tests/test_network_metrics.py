"""Exact, passive performance projections over real packet and hop execution."""

from copy import deepcopy
from dataclasses import replace
import json

import pytest

from src.managers.network import NetworkManager, NetworkUpdate, QueuePolicy
from tests.test_network_manager import config, independent_config, execute, spec


def accounting(manager: NetworkManager, now: float) -> dict:
    """Validate projected TX and committed RX independently of the new fields."""
    before = deepcopy(vars(manager))
    snapshot = manager.snapshot(now)
    metrics = snapshot["metrics"]
    assert vars(manager) == before
    wire = [link["wire_bytes"] for link in metrics["links"].values()]
    tx = [node["bytes_transmitted"] for node in metrics["nodes"].values()]
    if all(value is not None for value in wire + tx):
        assert sum(tx) == pytest.approx(sum(wire))
    rx = {name: 0 for name in metrics["nodes"]}
    for packet_id, path in snapshot["packet_paths"].items():
        for link_id in path:
            destination = snapshot["links"][link_id]["config"]["destination"]
            rx[destination] += snapshot["packets"][packet_id]["spec"]["size_bytes"]
    for name, values in metrics["nodes"].items():
        if values["bytes_received"] is not None:
            assert values["bytes_received"] == rx[name]
        assert all(value is None or value >= 0 for value in values.values())
    assert list(metrics["nodes"]) == sorted(metrics["nodes"])
    json.dumps(snapshot, allow_nan=False)
    return metrics


@pytest.mark.parametrize("now", [0, 5])
def test_empty_denominators_and_zero_traffic_nodes(now: float) -> None:
    manager = NetworkManager(replace(config(), nodes=tuple(reversed(config().nodes))))
    metrics = accounting(manager, now)
    assert metrics["jitter"] is None
    assert metrics["delivery_rate_percent"] is None
    assert metrics["drop_rate_percent"] is None
    assert metrics["nodes"] == {name: {"bytes_transmitted": 0, "bytes_received": 0}
                                for name in ("a", "b", "c", "d")}


@pytest.mark.parametrize("delay", [0, 1])
def test_transmission_and_propagation_boundaries(delay: float) -> None:
    manager = NetworkManager(config(delay=delay))
    manager.submit_packet("P", spec(), 0)
    transmission = manager.schedule_network(0).operations[0]
    partial = accounting(manager, 0.5)
    assert partial["nodes"]["a"]["bytes_transmitted"] == 50
    assert partial["nodes"]["b"]["bytes_received"] == 0
    assert partial["delivery_rate_percent"] == partial["drop_rate_percent"] == 0
    update = manager.complete_operation(transmission, 1)
    # Even zero-delay propagation is not received until its callback commits.
    boundary = accounting(manager, 1)
    assert boundary["nodes"]["a"]["bytes_transmitted"] == 100
    assert boundary["nodes"]["b"]["bytes_received"] == 0
    end, _, _ = execute(manager, update, 1)
    final = accounting(manager, end)
    assert final["nodes"]["b"]["bytes_received"] == 100
    assert final["delivery_rate_percent"] == 100
    assert final["drop_rate_percent"] == 0
    assert final["jitter"] is None
    assert final["throughput"] == pytest.approx(1 / end)
    assert final["goodput"] == pytest.approx(100 / end)


@pytest.mark.parametrize("phase, now, tx", [("transmission", 0.25, 25),
                                           ("propagation", 1.5, 100)])
@pytest.mark.parametrize("action", ["cancel", "link", "node"])
def test_interrupted_operations_never_fabricate_reception(
    phase: str, now: float, tx: int, action: str,
) -> None:
    manager = NetworkManager(config())
    packet = manager.submit_packet("P", spec(), 0)
    operation = manager.schedule_network(0).operations[0]
    if phase == "propagation":
        operation = manager.complete_operation(operation, 1).operations[0]
    if action == "cancel":
        manager.cancel_packet(packet, now)
        assert manager.cancel_packet(packet, now) == NetworkUpdate()
    elif action == "link":
        manager.fail_link("ab", now)
        manager.recover_link("ab", now)
    else:
        manager.fail_node("b", now)
        manager.recover_node("b", now)
    metrics = accounting(manager, now)
    assert metrics["nodes"]["a"]["bytes_transmitted"] == tx
    assert metrics["nodes"]["b"]["bytes_received"] == 0
    assert metrics["delivery_rate_percent"] == metrics["drop_rate_percent"] == 0
    assert metrics["cancelled" if action == "cancel" else "failed"] == 1
    assert manager.snapshot(now)["packet_paths"][packet] == []
    if phase == "propagation":
        assert manager.snapshot(now)["hop_history"][packet][0]["propagation_end"] == now
    before = deepcopy(vars(manager))
    assert manager.complete_operation(operation, operation.due_at) == NetworkUpdate()
    assert vars(manager) == before


@pytest.mark.parametrize("phase, now, forwarded_tx", [("transmission", 2.5, 50),
                                                     ("propagation", 3.5, 100)])
@pytest.mark.parametrize("cancel", [False, True])
def test_committed_intermediate_rx_survives_downstream_abort(
    phase: str, now: float, forwarded_tx: int, cancel: bool,
) -> None:
    manager = NetworkManager(config(multi=True))
    packet = manager.submit_packet("P", spec(destination="c"), 0)
    tx = manager.schedule_network(0).operations[0]
    prop = manager.complete_operation(tx, 1).operations[0]
    downstream = manager.complete_operation(prop, 2).operations[0]
    if phase == "propagation":
        manager.complete_operation(downstream, 3)
    if cancel:
        manager.cancel_packet(packet, now)
    else:
        manager.fail_link("bc", now)
    metrics = accounting(manager, now)
    assert metrics["nodes"]["a"]["bytes_transmitted"] == 100
    assert metrics["nodes"]["b"] == {"bytes_transmitted": forwarded_tx,
                                     "bytes_received": 100}
    assert metrics["nodes"]["c"]["bytes_received"] == 0


def test_hop_limit_drop_counts_committed_arrival_only() -> None:
    manager = NetworkManager(replace(config(multi=True, delay=0), hop_limit=1))
    manager.submit_packet("P", spec(destination="c"), 0)
    end, _, _ = execute(manager, manager.schedule_network(0))
    metrics = accounting(manager, end)
    assert metrics["reason_counts"]["HOP_LIMIT"] == 1
    assert metrics["drop_rate_percent"] == 100
    assert metrics["delivery_rate_percent"] == 0
    assert metrics["nodes"]["a"]["bytes_transmitted"] == 100
    assert metrics["nodes"]["b"]["bytes_received"] == 100
    assert metrics["nodes"]["b"]["bytes_transmitted"] == 0


def test_intermediate_buffer_drop_keeps_reception_and_ongoing_wire_bytes() -> None:
    base = config(multi=True, delay=0)
    manager = NetworkManager(replace(base, links=(base.links[0], replace(
        base.links[1], bandwidth_bytes_per_time_unit=10, queue_capacity_packets=0))))
    manager.submit_packet("slow", spec(source="b", destination="c"), 0)
    transit = manager.submit_packet("transit", spec(destination="c"), 0)
    initial = manager.schedule_network(0)
    tx = next(op for op in initial.operations if op.packet_id == transit)
    propagation = manager.complete_operation(tx, 1).operations[0]
    manager.complete_operation(propagation, 1)
    metrics = accounting(manager, 1)
    assert metrics["reason_counts"]["QUEUE_FULL"] == 1
    assert metrics["drop_rate_percent"] == 50
    assert metrics["nodes"]["a"]["bytes_transmitted"] == 100
    assert metrics["nodes"]["b"] == {"bytes_transmitted": 10, "bytes_received": 100}
    assert metrics["nodes"]["c"]["bytes_received"] == 0


def test_fifo_known_nonzero_jitter() -> None:
    manager = NetworkManager(config(delay=0))
    ids = [manager.submit_packet(str(i), spec(), 0) for i in range(3)]
    end, _, _ = execute(manager, manager.schedule_network(0))
    metrics = accounting(manager, end)
    assert [metrics["packets"][key]["delivery_latency"] for key in ids] == [1, 2, 3]
    assert metrics["jitter"] == 1
    assert metrics["delivery_rate_percent"] == 100
    assert metrics["nodes"]["a"]["bytes_transmitted"] == 300
    assert metrics["nodes"]["b"]["bytes_received"] == 300


@pytest.mark.parametrize("local", [False, True])
def test_identical_delays_and_same_time_delivery_have_zero_jitter(local: bool) -> None:
    manager = NetworkManager(config(delay=0))
    for i in range(3):
        now = 0 if local else 2 * i
        manager.submit_packet(str(i), spec(destination="a" if local else "b"), now)
        end, _, _ = execute(manager, manager.schedule_network(now), now)
    metrics = accounting(manager, end)
    assert metrics["jitter"] == 0
    assert metrics["nodes"]["a"]["bytes_transmitted"] == (0 if local else 300)
    assert metrics["nodes"]["a"]["bytes_received"] == 0


def test_weighted_jitter_does_not_mix_flows_or_singletons() -> None:
    base = independent_config()
    manager = NetworkManager(replace(base, links=tuple(replace(link, propagation_delay=0)
                                                      for link in base.links)))
    for i in range(3):
        manager.submit_packet(f"ab{i}", spec(), 0)
    for i in range(2):
        manager.submit_packet(f"cd{i}", spec(source="c", destination="d", size_bytes=200), 0)
    manager.submit_packet("singleton", spec(source="b", destination="b"), 0)
    end, _, _ = execute(manager, manager.schedule_network(0))
    # AB delays 1,2,3 => variation 2 over 2 pairs; CD delays 2,4 => 2 over 1.
    assert accounting(manager, end)["jitter"] == pytest.approx(4 / 3)


def test_priority_delivery_order_is_not_jitter_submission_order() -> None:
    manager = NetworkManager(config(policy=QueuePolicy.PRIORITY, delay=0))
    ids = [manager.submit_packet(str(i), spec(priority=p), 0)
           for i, p in enumerate((9, 3, 1, 0))]
    end, notices, _ = execute(manager, manager.schedule_network(0))
    assert [n.packet_id for n in notices] == [ids[i] for i in (0, 3, 2, 1)]
    metrics = accounting(manager, end)
    assert [metrics["packets"][key]["delivery_latency"] for key in ids] == [1, 4, 3, 2]
    assert metrics["jitter"] == pytest.approx(5 / 3)


def test_mixed_outcomes_and_inflight_denominator_exclude_invalid_jitter_samples() -> None:
    manager = NetworkManager(config(capacity=0, delay=0))
    manager.submit_packet("delivered", spec(), 0)
    execute(manager, manager.schedule_network(0))
    manager.submit_packet("failed", spec(), 1)
    manager.schedule_network(1)
    manager.fail_link("ab", 1.5)
    manager.recover_link("ab", 1.5)
    cancelled = manager.submit_packet("cancelled", spec(), 1.5)
    manager.submit_packet("dropped", spec(), 1.5)
    manager.schedule_network(1.5)
    manager.cancel_packet(cancelled, 2)
    manager.submit_packet("live", spec(), 2)
    update = manager.schedule_network(2)
    partial = accounting(manager, 2)
    assert [partial[key] for key in ("submitted", "delivered", "dropped", "failed", "cancelled")] == [5, 1, 1, 1, 1]
    assert partial["delivery_rate_percent"] == partial["drop_rate_percent"] == 20
    assert partial["jitter"] is None
    end, _, _ = execute(manager, update, 2)
    final = accounting(manager, end)
    assert final["jitter"] == 0
    assert final["delivery_rate_percent"] == 40 and final["drop_rate_percent"] == 20
    assert final["terminal_notifications"] == 5


def test_no_route_all_dropped_with_zero_traffic() -> None:
    manager = NetworkManager(config())
    manager.submit_packet("P", spec(destination="d"), 0)
    manager.schedule_network(0)
    metrics = accounting(manager, 0)
    assert metrics["drop_rate_percent"] == 100 and metrics["delivery_rate_percent"] == 0
    assert metrics["reason_counts"]["NO_ROUTE"] == 1
    assert all(node["bytes_transmitted"] == node["bytes_received"] == 0
               for node in metrics["nodes"].values())


def test_full_duplex_counts_each_directed_link_independently() -> None:
    base = config(delay=0)
    manager = NetworkManager(replace(base, links=base.links + (
        replace(base.links[0], link_id="ba", source="b", destination="a"),)))
    manager.submit_packet("A", spec(), 0)
    manager.submit_packet("B", spec(source="b", destination="a"), 0)
    end, _, _ = execute(manager, manager.schedule_network(0))
    metrics = accounting(manager, end)
    assert metrics["nodes"]["a"] == metrics["nodes"]["b"] == {
        "bytes_transmitted": 100, "bytes_received": 100}
    assert metrics["jitter"] is None  # Two singleton flows, not one pair.


def test_parallel_links_reroute_without_self_link_or_byte_duplicates() -> None:
    base = config(delay=0)
    manager = NetworkManager(replace(base, links=base.links + (
        replace(base.links[0], link_id="ab2"),
        replace(base.links[0], link_id="aa", destination="a"))))
    local = manager.submit_packet("local", spec(destination="a"), 0)
    manager.submit_packet("active", spec(), 0)
    manager.submit_packet("queued", spec(), 0)
    manager.schedule_network(0)
    assert accounting(manager, 0.25)["nodes"]["a"]["bytes_transmitted"] == 25
    update = manager.fail_link("ab", 0.5)
    end, _, _ = execute(manager, update, 0.5)
    manager.recover_link("ab", end)
    metrics = accounting(manager, end)
    assert metrics["nodes"]["a"]["bytes_transmitted"] == 150
    assert metrics["nodes"]["b"]["bytes_received"] == 100
    assert metrics["links"]["aa"]["wire_bytes"] == 0
    assert manager.snapshot(end)["packet_paths"][local] == []
    assert metrics["nodes"]["a"]["bytes_received"] == 0


def test_partial_wire_bytes_are_fractional_detached_and_reset() -> None:
    manager = NetworkManager(config(bandwidth=1, delay=0))
    manager.submit_packet("P", spec(size_bytes=1), 0)
    manager.schedule_network(0)
    metrics = accounting(manager, 0.125)
    assert metrics["nodes"]["a"]["bytes_transmitted"] == 0.125
    metrics["nodes"]["a"]["bytes_transmitted"] = -1
    assert accounting(manager, 0.125)["nodes"]["a"]["bytes_transmitted"] == 0.125
    manager.reset()
    assert accounting(manager, 0)["nodes"]["a"]["bytes_transmitted"] == 0


def test_extreme_jitter_intermediate_keeps_representable_average() -> None:
    base = config(delay=0, bandwidth=1)
    fast = base.links[0]
    slow = replace(fast, link_id="slow", routing_cost=2, propagation_delay=1e308)
    manager = NetworkManager(replace(base, links=(fast, slow)))
    manager.fail_link("ab", 0)
    manager.submit_packet("first", spec(size_bytes=1), 0)
    tx = manager.schedule_network(0).operations[0]
    old_prop = manager.complete_operation(tx, 1).operations[0]
    manager.recover_link("ab", 2)
    manager.submit_packet("second", spec(size_bytes=1), 2)
    tx = manager.schedule_network(2).operations[0]
    prop = manager.complete_operation(tx, 3).operations[0]
    manager.complete_operation(prop, 3)
    manager.fail_link("ab", 4)
    manager.submit_packet("third", spec(size_bytes=1), 4)
    tx = manager.schedule_network(4).operations[0]
    new_prop = manager.complete_operation(tx, 5).operations[0]
    end, _, _ = execute(manager, NetworkUpdate(operations=(old_prop, new_prop)), 5)
    metrics = accounting(manager, end)
    assert metrics["jitter"] == 1e308
    assert metrics["delivery_rate_percent"] == 100


def test_unrepresentable_node_totals_become_null_without_losing_link_precision() -> None:
    manager = NetworkManager(config(delay=0, bandwidth=1e308))
    for i in range(2):
        manager.submit_packet(str(i), spec(size_bytes=10**308), 0)
    end, _, _ = execute(manager, manager.schedule_network(0))
    metrics = accounting(manager, end)
    assert metrics["nodes"]["a"]["bytes_transmitted"] is None
    assert metrics["nodes"]["b"]["bytes_received"] is None
    assert metrics["links"]["ab"]["wire_bytes"] is None
    assert metrics["jitter"] == 1


def test_node_failure_recovery_preserves_committed_traffic() -> None:
    manager = NetworkManager(config(delay=0))
    manager.submit_packet("P", spec(), 0)
    execute(manager, manager.schedule_network(0))
    manager.fail_node("b", 2)
    manager.recover_node("b", 3)
    metrics = accounting(manager, 3)
    assert metrics["nodes"]["a"]["bytes_transmitted"] == 100
    assert metrics["nodes"]["b"]["bytes_received"] == 100
    assert metrics["delivered"] == 1 and metrics["failed"] == 0


def test_metric_and_results_projection_are_passive_during_cross_manager_work() -> None:
    from src.core.process import Process
    from src.core.simulation import SimulationEngine
    from src.managers.device import DeviceManager
    from tests.test_device_manager import config as disk_config, spec as disk_spec
    from tests.test_device_integration import device_execution_state
    manager = NetworkManager(config())
    device = DeviceManager([disk_config()])
    engine = SimulationEngine([
        Process("N", 0, 1, network_requests={0: spec()}),
        Process("D", 0, 1, device_requests={0: disk_spec()}),
    ], network_manager=manager, device_manager=device)
    for _ in range(10):
        engine.step()
        if engine._network_waiting and engine._device_waiting:
            break
    assert engine._network_waiting and engine._device_waiting
    engine.advance_time(0.5)
    before = device_execution_state(engine)
    network = deepcopy(vars(manager))
    for _ in range(3):
        assert manager.metrics(0.5)["nodes"]["a"]["bytes_transmitted"] == 50
        json.dumps(engine.results(), allow_nan=False)
        manager.snapshot(0.5)
        assert device_execution_state(engine) == before
        assert vars(manager) == network
    update = manager.fail_link("ab", 0.5)
    before = device_execution_state(engine)
    network = deepcopy(vars(manager))
    engine.results()
    assert device_execution_state(engine) == before and vars(manager) == network
    engine.apply_network_update(update)
    engine.run()
    engine.reset()
    first = engine.run()
    engine.reset()
    assert engine.run() == first


@pytest.mark.parametrize("capacity, delivered", [(0, 1), (1, 2)])
def test_percentages_preserve_unrounded_rational_values(capacity: int, delivered: int) -> None:
    manager = NetworkManager(config(capacity=capacity, delay=0))
    for i in range(3):
        manager.submit_packet(str(i), spec(), 0)
    end, _, _ = execute(manager, manager.schedule_network(0))
    metrics = accounting(manager, end)
    assert metrics["delivery_rate_percent"] == 100 * delivered / 3
    assert metrics["drop_rate_percent"] == 100 * (3 - delivered) / 3
    assert 0 <= metrics["delivery_rate_percent"] <= 100
    assert 0 <= metrics["drop_rate_percent"] <= 100


def test_partial_wire_underflow_is_null_not_fabricated_zero() -> None:
    manager = NetworkManager(config(delay=0, bandwidth=1e-308))
    manager.submit_packet("P", spec(size_bytes=1), 0)
    manager.schedule_network(0)
    metrics = accounting(manager, 5e-324)
    assert metrics["links"]["ab"]["wire_bytes"] is None
    assert metrics["nodes"]["a"]["bytes_transmitted"] is None
    assert metrics["nodes"]["b"]["bytes_received"] == 0


def test_node_aggregation_precedes_lossy_link_json_conversion() -> None:
    base = config(delay=0, bandwidth=0.4)
    manager = NetworkManager(replace(base, links=base.links + (
        replace(base.links[0], link_id="ac", destination="c"),)))
    manager.submit_packet("B", spec(size_bytes=1), 0)
    manager.submit_packet("C", spec(destination="c", size_bytes=1), 0)
    manager.schedule_network(0)
    metrics = accounting(manager, 5e-324)
    assert all(link["wire_bytes"] is None for link in metrics["links"].values())
    assert metrics["nodes"]["a"]["bytes_transmitted"] == 5e-324
