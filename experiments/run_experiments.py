"""Execute the documented Device/Network plan using real simulator interfaces.

Device cases use SimulationEngine. Network cases use the standalone manager's
published operation contract so exogenous arrivals never wait for CPU dispatch.
This driver contains no scheduling/routing algorithm or substitute metric model.
"""

from __future__ import annotations

import argparse
import csv
from fractions import Fraction
import hashlib
import heapq
import importlib.metadata
import io
import json
import math
from pathlib import Path
import platform
import statistics
import subprocess
import sys
from typing import Any

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from src.core.process import Process
from src.core.simulation import SimulationEngine
from src.managers.device import DeviceManager
from src.managers.device.json_inputs import parse_device_configs, parse_device_requests
from src.managers.network import NetworkManager, NetworkRequestSpec
from src.managers.network.json_inputs import parse_network_settings

DEVICE_POLICIES = ("FCFS", "SSTF", "SCAN")
NETWORK_POLICIES = ("FIFO", "PRIORITY")


def canonical(value: Any) -> bytes:
    """Encode strict JSON reproducibly, without rounding backend numbers."""
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def digest(value: bytes) -> str:
    """Return a content SHA-256."""
    return hashlib.sha256(value).hexdigest()


def observable(value: Any) -> Any:
    """Ignore only standalone snapshot generation fields during reset replay.

    Generation changes intentionally invalidate callbacks; every other result,
    sequence, timestamp, event, notification and counter must match exactly.
    """
    if isinstance(value, dict):
        return {key: observable(item) for key, item in value.items()
                if not (key == "generation" and isinstance(item, int))}
    if isinstance(value, list):
        return [observable(item) for item in value]
    return value


def workloads() -> list[tuple[str, str, str, dict]]:
    """Build exactly the plan's six disk and four network configurations."""
    result = []
    disks = {"simultaneous": [(0, 60), (0, 20), (0, 70)],
             "staggered": [(0, 60), (1, 20), (2, 70), (3, 18), (4, 72), (5, 74)]}
    for name, arrivals in disks.items():
        for policy in DEVICE_POLICIES:
            data = {"algorithm": "FCFS", "configuration": {
                "context_switch_cost": 0, "time_quantum": 4, "aging_interval": 4},
                "memory": {"enabled": False}, "security": {"enabled": False},
                "devices": [{"device_id": "disk0", "device_type": "DISK",
                    "policy": policy, "default_service_time": 2,
                    "disk": {"min_cylinder": 0, "max_cylinder": 99,
                        "initial_head": 50, "initial_direction": "UP",
                        "seek_time_per_cylinder": 1}}],
                "processes": [{"pid": f"D{i}", "arrival_time": time,
                    "burst_time": 1, "device_requests": {"0": {
                        "device_id": "disk0", "operation": "READ", "cylinder": cylinder}}}
                    for i, (time, cylinder) in enumerate(arrivals)]}
            result.append(("device", name, policy, data))
    nominal = [(0, 1), (0.25, 2), (0.5, 0), (0.75, 2)]
    for name, arrivals in {"nominal": nominal,
                           "overload": nominal + [(1, 0), (1.25, 2)]}.items():
        for policy in NETWORK_POLICIES:
            data = {"network": {"enabled": True, "nodes": [
                {"node_id": "a"}, {"node_id": "b"}], "links": [{
                "link_id": "ab", "source": "a", "destination": "b",
                "bandwidth_bytes_per_time_unit": 100, "propagation_delay": 0.5,
                "routing_cost": 1, "queue_policy": policy,
                "queue_capacity_packets": 3}], "hop_limit": 16},
                "packet_arrivals": [{"timestamp": time, "pid": f"N{i}",
                    "request": {"source": "a", "destination": "b",
                                "size_bytes": 200, "priority": priority}}
                    for i, (time, priority) in enumerate(arrivals)]}
            result.append(("network", name, policy, data))
    return result


def device_engine(data: dict, name: str) -> SimulationEngine:
    """Construct the fixed CPU/device-only workload with shared domain parsers."""
    configs = parse_device_configs(data["devices"])
    processes = [Process(p["pid"], p["arrival_time"], p["burst_time"],
        device_requests=parse_device_requests(p["device_requests"], p["burst_time"], configs))
        for p in data["processes"]]
    return SimulationEngine(processes, device_manager=DeviceManager(list(configs.values())),
                            algorithm="FCFS", context_switch=0, seed=0, scenario_id=name)


def network_run(manager: NetworkManager, data: dict) -> dict:
    """Deliver arrivals and published callbacks by (timestamp, insertion ID).

    Initial arrival entries precede callbacks at ties. This is a standalone
    caller rule, not a new engine priority; planned arrivals all precede callbacks.
    """
    queue, timeline, submissions = [], [], []
    serial = 0
    for arrival in data["packet_arrivals"]:
        heapq.heappush(queue, (arrival["timestamp"], serial, "arrival", arrival))
        serial += 1
    now = 0
    while queue:
        now, _, kind, payload = heapq.heappop(queue)
        if kind == "arrival":
            packet_id = manager.submit_packet(payload["pid"],
                NetworkRequestSpec(**payload["request"]), now)
            submissions.append({"packet_id": packet_id, "timestamp": now,
                                "pid": payload["pid"]})
            update = manager.schedule_network(now)
        else:
            update = manager.complete_operation(payload, now)
            timeline.append({"packet_id": payload.packet_id, "link_id": payload.link_id,
                "kind": payload.kind.value, "sequence": payload.sequence,
                "start": payload.started_at, "end": now})
        for operation in update.operations:
            heapq.heappush(queue, (operation.due_at, serial, "callback", operation))
            serial += 1
        manager.validate()
    return {"timestamp": now, **manager.snapshot(now),
            "operation_timeline": timeline, "submission_records": submissions}


def check_device(result: dict, data: dict) -> None:
    """Reconcile actual head commits, operation intervals and planned admissions."""
    points = result["device_head_history"]["disk0"]
    metric = result["device_metrics"]["devices"]["disk0"]
    assert sum(p["movement"] for p in points) == metric["head_movement"]
    assert points[-1]["cylinder"] == result["devices"]["disk0"]["head_position"]
    operations = result["device_timeline"]
    assert sum(op["end"] - op["started_at"] for op in operations) == metric["busy_time"]
    moves = [op for op in operations if op["status"] == "completed"
             and op["kind"] in ("REQUEST_SEEK", "SCAN_ENDPOINT")]
    assert len(moves) == len(points) - 1
    for op, point in zip(moves, points[1:]):
        assert (point["timestamp"], point["cylinder"], point["movement"]) == (
            op["end"], op["target_cylinder"], op["head_movement"])
    assert all(op["head_movement"] == 0 for op in operations if op["status"] == "aborted")
    requests = {r["pid"]: r for r in result["device_requests"].values()}
    assert len(requests) == len(data["processes"])
    for process in data["processes"]:
        assert requests[process["pid"]]["submitted_at"] == process["arrival_time"]
    assert metric["completed"] == len(requests)
    assert metric["failed"] == metric["cancelled"] == 0


def check_network(result: dict, data: dict) -> None:
    """Independently check accounting/definitions, not substitute report metrics."""
    metrics, packets = result["metrics"], result["packets"]
    assert metrics["submitted"] == len(data["packet_arrivals"])
    assert sum(metrics[k] for k in ("delivered", "dropped", "failed", "cancelled")) == len(packets)
    assert metrics["in_flight"] == metrics["queued"] == 0
    assert [s["timestamp"] for s in result["submission_records"]] == [
        a["timestamp"] for a in data["packet_arrivals"]]
    assert sum(n["bytes_transmitted"] for n in metrics["nodes"].values()) == sum(
        link["wire_bytes"] for link in metrics["links"].values())
    rx = {key: 0 for key in metrics["nodes"]}
    flows = {}
    for key, packet in packets.items():
        for link in result["packet_paths"][key]:
            rx[result["links"][link]["config"]["destination"]] += packet["spec"]["size_bytes"]
        if packet["state"] == "DELIVERED":
            flow = (packet["spec"]["source"], packet["spec"]["destination"])
            flows.setdefault(flow, []).append((packet["sequence"],
                Fraction(packet["finished_at"]) - Fraction(packet["submitted_at"])))
    assert {key: n["bytes_received"] for key, n in metrics["nodes"].items()} == rx
    variation, pairs = Fraction(0), 0
    for flow in flows.values():
        delays = [delay for _, delay in sorted(flow)]
        variation += sum(abs(b - a) for a, b in zip(delays, delays[1:]))
        pairs += max(0, len(delays) - 1)
    assert metrics["jitter"] == (float(variation / pairs) if pairs else None)
    total = metrics["submitted"]
    for outcome in ("delivered", "dropped"):
        key = "delivery_rate_percent" if outcome == "delivered" else "drop_rate_percent"
        assert metrics[key] == 100 * metrics[outcome] / total
    elapsed = result["timestamp"]
    assert metrics["throughput"] == metrics["delivered"] / elapsed
    assert metrics["goodput"] == metrics["delivered_payload_bytes"] / elapsed
    assert sum(p["spec"]["size_bytes"] for p in packets.values()
               if p["state"] == "DELIVERED") == metrics["delivered_payload_bytes"]
    first = next(op for op in result["operation_timeline"] if op["kind"] == "TRANSMISSION")
    assert (first["packet_id"], first["start"], first["end"]) == ("packet-0", 0, 2)


def mean(values: list[float | None]) -> float | None:
    """Aggregate existing per-entity metrics, preserving unavailable values."""
    return statistics.mean(values) if values and all(v is not None for v in values) else None


def maximum(values: list[float | None]) -> float | None:
    """Preserve unavailable values rather than replacing them with zero."""
    return max(values) if values and all(v is not None for v in values) else None


def csv_text(rows: list[dict]) -> str:
    """Encode backend floats at full repr precision; JSON null becomes blank."""
    out = io.StringIO(newline="")
    fields = [key for key in ("workload", "policy", "case_id") if key in rows[0]]
    fields += sorted(set(rows[0]) - set(fields))
    writer = csv.DictWriter(out, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def export_rows(records: list[dict]) -> dict[str, list[dict]]:
    """Derive tables from saved backend results, never from a second simulator."""
    tables = {name: [] for name in (
        "device/summary.csv", "device/request_metrics.csv", "device/head_history.csv",
        "device/timeline.csv", "device/process_metrics.csv", "network/summary.csv",
        "network/packet_metrics.csv", "network/node_metrics.csv", "network/link_metrics.csv",
        "network/priority_metrics.csv", "network/timeline.csv")}
    for record in records:
        mode, name, policy = record["manager"], record["workload"], record["policy"]
        base = {"workload": name, "policy": policy, "case_id": record["case_id"]}
        result = record["result"]
        if mode == "device":
            metric = result["device_metrics"]["devices"]["disk0"]
            costs = result["device_metrics"]["requests"]
            waits = [m["queue_waiting_time"] for m in costs.values()]
            order = [request["spec"]["cylinder"] for request in sorted(
                result["device_requests"].values(), key=lambda r: (r["start_time"], r["sequence"]))]
            tables["device/summary.csv"].append({**base,
                **{key: metric[key] for key in ("submitted", "completed", "failed", "cancelled")},
                "final_time_units": result["current_time"],
                "last_io_completion_units": max(r["finish_time"] for r in result["device_requests"].values()),
                "head_movement_cylinders": metric["head_movement"],
                "mean_queue_wait_units": metric["average_waiting_time"],
                "max_queue_wait_units": maximum(waits),
                "mean_turnaround_units": mean([m["turnaround_time"] for m in costs.values()]),
                "mean_seek_units": mean([m["seek_time"] for m in costs.values()]),
                "mean_service_units": mean([m["service_time"] for m in costs.values()]),
                **{key + "_units": metric[key] for key in ("busy_time", "idle_time", "unavailable_time")},
                "utilization_percent": metric["utilization"],
                "throughput_completed_per_unit": metric["throughput"],
                "mean_process_blocked_units": mean([p["blocked_time"] for p in result["processes"]]),
                "service_order_cylinders": json.dumps(order)})
            for key, request in result["device_requests"].items():
                tables["device/request_metrics.csv"].append({**base, "request_id": key,
                    "pid": request["pid"], "cylinder": request["spec"]["cylinder"],
                    **costs[key]})
            for point in result["device_head_history"]["disk0"]:
                tables["device/head_history.csv"].append({**base, "device_id": "disk0", **point})
            for op in result["device_timeline"]:
                tables["device/timeline.csv"].append({**base, **op})
            for process in result["processes"]:
                tables["device/process_metrics.csv"].append({**base, **process})
        else:
            metrics, packets = result["metrics"], result["packets"]
            delivered = [metrics["packets"][key] for key, p in packets.items() if p["state"] == "DELIVERED"]
            order = [p["packet_id"] for p in sorted(packets.values(),
                key=lambda p: (p["finished_at"], p["sequence"])) if p["state"] == "DELIVERED"]
            tables["network/summary.csv"].append({**base,
                **{key: metrics[key] for key in ("submitted", "delivered", "dropped", "failed", "cancelled")},
                "final_time_units": result["timestamp"],
                "mean_delivery_latency_units": metrics["average_delivery_latency"],
                "max_delivery_latency_units": maximum([p["delivery_latency"] for p in delivered]),
                "jitter_units": metrics["jitter"],
                "delivery_rate_percent": metrics["delivery_rate_percent"],
                "drop_rate_percent": metrics["drop_rate_percent"],
                "mean_queue_wait_all_units": metrics["average_queue_wait"],
                "mean_queue_wait_delivered_units": mean([p["queue_wait_time"] for p in delivered]),
                "max_queue_wait_units": maximum([p["queue_wait_time"] for p in metrics["packets"].values()]),
                "throughput_packets_per_unit": metrics["throughput"],
                "goodput_payload_bytes_per_unit": metrics["goodput"],
                "wire_bytes": sum(link["wire_bytes"] for link in metrics["links"].values()),
                "delivered_payload_bytes": metrics["delivered_payload_bytes"],
                "drop_reasons": json.dumps({reason: sum(p["reason"] == reason and p["state"] == "DROPPED" for p in packets.values())
                    for reason in sorted({p["reason"] for p in packets.values() if p["state"] == "DROPPED"})}, sort_keys=True),
                "terminal_reason_counts": json.dumps(metrics["reason_counts"], sort_keys=True),
                "completion_order": json.dumps(order)})
            for key, packet in packets.items():
                tables["network/packet_metrics.csv"].append({**base, "packet_id": key,
                    "pid": packet["pid"], "sequence": packet["sequence"], **packet["spec"],
                    **metrics["packets"][key], "path": json.dumps(result["packet_paths"][key])})
            for key, node in metrics["nodes"].items():
                tables["network/node_metrics.csv"].append({**base, "node_id": key, **node})
            for key, link in metrics["links"].items():
                tables["network/link_metrics.csv"].append({**base, "link_id": key, **link})
            for op in result["operation_timeline"]:
                tables["network/timeline.csv"].append({**base, **op})
            for priority in sorted({p["spec"]["priority"] for p in packets.values()}):
                group = [p for p in packets.values() if p["spec"]["priority"] == priority]
                successful = [metrics["packets"][p["packet_id"]] for p in group if p["state"] == "DELIVERED"]
                group_costs = [metrics["packets"][p["packet_id"]] for p in group]
                counts = {state.lower(): sum(p["state"] == state for p in group)
                          for state in ("DELIVERED", "DROPPED", "FAILED", "CANCELLED")}
                tables["network/priority_metrics.csv"].append({**base, "priority": priority,
                    "submitted": len(group), **counts,
                    "delivery_rate_percent": 100 * counts["delivered"] / len(group),
                    "drop_rate_percent": 100 * counts["dropped"] / len(group),
                    "mean_delivered_latency_units": mean([p["delivery_latency"] for p in successful]),
                    "max_delivered_latency_units": maximum([p["delivery_latency"] for p in successful]),
                    "mean_queue_wait_all_units": mean([p["queue_wait_time"] for p in group_costs]),
                    "mean_queue_wait_delivered_units": mean([p["queue_wait_time"] for p in successful]),
                    "max_queue_wait_units": maximum([p["queue_wait_time"] for p in group_costs])})
    return tables


def write_json(path: Path, value: Any) -> None:
    """Write a strict JSON artifact."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(canonical(value))


def source_metadata() -> dict:
    """Record exact simulator revision and content independently of driver edits."""
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
    if subprocess.run(["git", "diff", "--quiet", "HEAD", "--", "src", "app.py"], cwd=REPO).returncode:
        raise RuntimeError("Simulator source must match HEAD before experiments")
    files = sorted(REPO.glob("src/**/*.py")) + [REPO / "app.py"]
    payload = b"".join(str(p.relative_to(REPO)).encode() + b"\0" + p.read_bytes() for p in files)
    packages = {}
    for name in ("matplotlib", "numpy", "pillow", "Flask", "pytest"):
        try:
            packages[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            packages[name] = None
    return {"simulator_commit": sha, "simulator_source_sha256": digest(payload),
            "python": sys.version, "interpreter": sys.executable,
            "platform": platform.platform(),
            "installed_distributions": dict(sorted((d.metadata["Name"], d.version) for d in importlib.metadata.distributions())),
            "dependencies": packages, "seed": 0,
            "plan_sha256": digest((REPO / "docs/milestone4_experiment_plan.md").read_bytes())}


def check_finite_metrics(value: Any) -> None:
    """Reject nonfinite or negative metric numbers while preserving null."""
    if isinstance(value, dict):
        for item in value.values():
            check_finite_metrics(item)
    elif isinstance(value, list):
        for item in value:
            check_finite_metrics(item)
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        assert math.isfinite(value) and value >= 0, value


def verify_exports(root: Path) -> dict:
    """Reconcile raw/replay, CSVs, figure source values, and manifest hashes."""
    manifest = json.loads((root / "manifest.json").read_text())
    expected_cases = {
        (mode, name, policy): data for mode, name, policy, data in workloads()
    }
    assert len(manifest["cases"]) == len(expected_cases)
    assert len({case["case_id"] for case in manifest["cases"]}) == len(expected_cases)
    for name, expected in manifest["driver_sha256"].items():
        assert digest((Path(__file__).parent / name).read_bytes()) == expected, name
    records = []
    for case in manifest["cases"]:
        data = json.loads((root / case["input"]).read_text())
        assert data == expected_cases[(case["manager"], case["workload"], case["policy"])]
        first = json.loads((root / case["raw"]).read_text())
        replay = json.loads((root / case["replay"]).read_text())
        assert observable(first["result"]) == observable(replay["result"])
        check = check_device if case["manager"] == "device" else check_network
        check(first["result"], data)
        metric_key = "device_metrics" if case["manager"] == "device" else "metrics"
        check_finite_metrics(first["result"][metric_key])
        canonical(first)
        canonical(replay)
        assert digest(canonical(observable(first["result"]))) == case["observable_sha256"]
        records.append(first)
    for path, rows in export_rows(records).items():
        assert (root / path).read_text() == csv_text(rows), path
    for name, expected in manifest["artifacts"].items():
        assert digest((root / name).read_bytes()) == expected["sha256"], name
        assert (root / name).stat().st_size == expected["bytes"]
    if (root / "figure_data.json").exists():
        from experiments.plot_experiments import figure_data
        assert json.loads((root / "figure_data.json").read_text()) == figure_data(root)
    return {"configurations": len(records), "executions": len(records) * 2,
            "replays_equal": len(records), "csv_files": len(export_rows(records)),
            "figures": len(manifest["figures"]) // 2,
            "figure_files": len(manifest["figures"]), "accounting": "passed"}


def run(root: Path, figures: bool = False) -> dict:
    """Execute ten configurations and ten reset replays, preserving raw results."""
    if not figures and (root / "figure_data.json").exists():
        raise ValueError("Use --figures to refresh existing figure artifacts, or a new --output")
    metadata = source_metadata()
    root.mkdir(parents=True, exist_ok=True)
    records, cases = [], []
    for mode, name, policy, data in workloads():
        case_id = f"{name}_{policy.lower()}"
        input_path = f"{mode}/workloads/{case_id}.json"
        write_json(root / input_path, data)
        if mode == "device":
            engine = device_engine(data, name)
            first = engine.run()
            engine.reset()
            replay = engine.run()
            check_device(first, data)
        else:
            settings = parse_network_settings(data["network"])
            manager = NetworkManager(settings.config, scenario_id=name)
            first = network_run(manager, data)
            manager.reset()
            replay = network_run(manager, data)
            check_network(first, data)
        assert observable(first) == observable(replay), case_id
        base = {"manager": mode, "workload": name, "policy": policy,
                "case_id": case_id, "simulator_commit": metadata["simulator_commit"]}
        raw_path = f"{mode}/raw_results/{case_id}.json"
        replay_path = f"{mode}/raw_results/{case_id}_replay.json"
        write_json(root / raw_path, {**base, "run_index": 0, "result": first})
        write_json(root / replay_path, {**base, "run_index": 1, "result": replay})
        records.append({**base, "result": first})
        cases.append({**base, "input": input_path, "raw": raw_path, "replay": replay_path,
                      "observable_sha256": digest(canonical(observable(first))),
                      "replay_verified": True})
    for name, rows in export_rows(records).items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(csv_text(rows))
    paths = []
    if figures:
        from experiments.plot_experiments import generate_figures
        paths = generate_figures(root)
    generated = [p for area in ("device", "network") for p in (root / area).rglob("*") if p.is_file()]
    if (root / "figure_data.json").exists():
        generated.append(root / "figure_data.json")
    manifest = {**metadata, "command": " ".join(sys.argv),
        "driver_sha256": {name: digest((Path(__file__).parent / name).read_bytes())
                          for name in ("run_experiments.py", "plot_experiments.py")},
        "device_executions": 12, "network_executions": 8,
        "replay_ignored_fields": ["standalone numeric generation fields only"],
        "network_event_order": "timestamp, insertion ID; arrivals initially inserted first",
        "cases": cases, "figures": paths,
        "artifacts": {str(p.relative_to(root)): {"sha256": digest(p.read_bytes()),
                      "bytes": p.stat().st_size} for p in sorted(generated)}}
    write_json(root / "manifest.json", manifest)
    result = verify_exports(root)
    write_json(root / "verification.json", result)
    return result


def main() -> None:
    """Run experiments or verify existing artifacts without simulator changes."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).parent)
    parser.add_argument("--figures", action="store_true")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = verify_exports(args.output) if args.verify else run(args.output, args.figures)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
