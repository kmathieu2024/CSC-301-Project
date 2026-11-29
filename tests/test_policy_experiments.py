"""Verify the documented policy study using real managers and saved artifacts."""

from copy import deepcopy
import csv
import io
import json
from pathlib import Path
import shutil
import struct
import xml.etree.ElementTree as ET

import pytest

from experiments import run_experiments as study
from experiments.plot_experiments import figure_data, number

ARTIFACTS = Path(__file__).resolve().parents[1] / "experiments"


@pytest.fixture(scope="module")
def generated(tmp_path_factory):
    """Execute all ten configurations and reset replays without Matplotlib."""
    root = tmp_path_factory.mktemp("policy-study")
    study.run(root)
    return root


def rows(root, name):
    """Read exported CSV records without rounding."""
    return list(csv.DictReader(io.StringIO((root / name).read_text())))


def test_real_execution_and_reset_replay(generated):
    result = study.verify_exports(generated)
    assert result == {"configurations": 10, "executions": 20,
                      "replays_equal": 10, "csv_files": 11,
                      "figures": 0, "figure_files": 0, "accounting": "passed"}


@pytest.mark.parametrize("area", ["device", "network"])
def test_only_policy_changes_within_load(area):
    groups = {}
    for mode, name, _, data in study.workloads():
        if mode != area:
            continue
        data = deepcopy(data)
        if mode == "device":
            data["devices"][0].pop("policy")
        else:
            data["network"]["links"][0].pop("queue_policy")
        groups.setdefault(name, []).append(data)
    assert len(groups) == 2
    assert all(all(item == cases[0] for item in cases) for cases in groups.values())


@pytest.mark.parametrize("case,movement,final", [
    ("simultaneous_fcfs", 100, 107), ("simultaneous_sstf", 70, 77),
    ("simultaneous_scan", 128, 135), ("staggered_fcfs", 208, 221),
    ("staggered_sstf", 80, 93), ("staggered_scan", 130, 143),
])
def test_device_actual_accounting(generated, case, movement, final):
    record = json.loads((generated / f"device/raw_results/{case}.json").read_text())
    result = record["result"]
    assert sum(p["movement"] for p in result["device_head_history"]["disk0"]) == movement
    assert result["current_time"] == final
    assert all(r["state"] == "COMPLETED" for r in result["device_requests"].values())


@pytest.mark.parametrize("case,jitter,dropped", [
    ("nominal_fifo", 1.75, 0), ("nominal_priority", 3.25, 0),
    ("overload_fifo", 1.75, 2), ("overload_priority", 3.25, 2),
])
def test_network_actual_accounting(generated, case, jitter, dropped):
    result = json.loads((generated / f"network/raw_results/{case}.json").read_text())["result"]
    metrics = result["metrics"]
    assert (result["timestamp"], metrics["delivered"], metrics["dropped"]) == (8.5, 4, dropped)
    assert metrics["jitter"] == jitter
    assert metrics["nodes"] == {
        "a": {"bytes_transmitted": 800.0, "bytes_received": 0},
        "b": {"bytes_transmitted": 0, "bytes_received": 800}}
    assert metrics["goodput"] == 800 / 8.5
    assert metrics["failed"] == metrics["cancelled"] == 0
    assert [s["timestamp"] for s in result["submission_records"]][:4] == [0, .25, .5, .75]


@pytest.mark.parametrize("load", ["nominal", "overload"])
def test_priority_tradeoff_and_drop_tail(generated, load):
    selected = [r for r in rows(generated, "network/priority_metrics.csv") if r["workload"] == load]
    indexed = {(r["policy"], r["priority"]): r for r in selected}
    assert float(indexed["FIFO", "0"]["mean_delivered_latency_units"]) == 6
    assert float(indexed["PRIORITY", "0"]["mean_delivered_latency_units"]) == 4
    assert float(indexed["FIFO", "2"]["mean_delivered_latency_units"]) == 6
    assert float(indexed["PRIORITY", "2"]["mean_delivered_latency_units"]) == 7
    assert indexed["FIFO", "1"]["mean_delivered_latency_units"] == "2.5"
    assert indexed["PRIORITY", "1"]["mean_delivered_latency_units"] == "2.5"
    if load == "overload":
        for policy in ("FIFO", "PRIORITY"):
            result = json.loads((generated / f"network/raw_results/{load}_{policy.lower()}.json").read_text())["result"]
            dropped = [p for p in result["packets"].values() if p["state"] == "DROPPED"]
            assert [p["finished_at"] for p in dropped] == [1, 1.25]


def test_exported_study_and_figure_sources_match():
    result = study.verify_exports(ARTIFACTS)
    assert result["figures"] == 13
    assert result["figure_files"] == 26
    assert json.loads((ARTIFACTS / "figure_data.json").read_text()) == figure_data(ARTIFACTS)


def test_figures_are_vector_and_300dpi():
    manifest = json.loads((ARTIFACTS / "manifest.json").read_text())
    for name in manifest["figures"]:
        path = ARTIFACTS / name
        if path.suffix == ".svg":
            assert ET.parse(path).getroot().tag.endswith("svg")
        else:
            data = path.read_bytes()
            assert data[:8] == b"\x89PNG\r\n\x1a\n"
            index = data.index(b"pHYs")
            x, y, units = struct.unpack(">IIB", data[index + 4:index + 13])
            assert units == 1 and x == y and abs(x * .0254 - 300) < .1


@pytest.mark.parametrize("value", [None, 0, 1.2345678901234567])
def test_null_and_precision_in_csv(value):
    exported = study.csv_text([{"value": value}])
    row = next(csv.DictReader(io.StringIO(exported)))
    assert row["value"] == ("" if value is None else str(value))
    assert number(row["value"]) == value


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -float("inf")])
def test_strict_json_rejects_nonfinite(value):
    with pytest.raises(ValueError):
        study.canonical({"metric": value})


@pytest.mark.parametrize("path", ["device/summary.csv", "network/node_metrics.csv",
                                  "network/raw_results/nominal_fifo_replay.json"])
def test_tampered_artifacts_are_rejected(generated, tmp_path, path):
    root = tmp_path / "tampered"
    shutil.copytree(generated, root)
    target = root / path
    if target.suffix == ".json":
        data = json.loads(target.read_text())
        data["result"]["timestamp"] = 99
        target.write_bytes(study.canonical(data))
    else:
        target.write_text(target.read_text() + "unexpected\n")
    with pytest.raises(AssertionError):
        study.verify_exports(root)


def test_regeneration_cannot_retain_stale_figures(tmp_path):
    (tmp_path / "figure_data.json").write_text("{}")
    with pytest.raises(ValueError, match="--figures"):
        study.run(tmp_path)


def test_replay_normalization_preserves_semantic_identity():
    initial = {"generation": 0, "operation_generation": 7,
               "nested": [{"generation": 0, "sequence": 1, "timestamp": 2}]}
    replay = deepcopy(initial)
    replay["generation"] = 1
    replay["nested"][0]["generation"] = 1
    assert study.observable(initial) == study.observable(replay)
    replay["nested"][0]["sequence"] = 2
    assert study.observable(initial) != study.observable(replay)
    assert initial["generation"] == 0


@pytest.mark.parametrize("value", [-1, float("inf"), float("nan")])
def test_metric_audit_rejects_unsafe_values(value):
    with pytest.raises(AssertionError):
        study.check_finite_metrics({"nodes": [{"bytes": value}]})


def test_metric_audit_keeps_unavailable_and_zero_distinct():
    study.check_finite_metrics({"jitter": None, "drop_rate_percent": 0})
    assert study.mean([]) is None
    assert study.mean([None, 0]) is None
    assert study.mean([0, 0]) == 0
