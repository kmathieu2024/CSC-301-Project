"""Replay the milestone Memory traces through the simulator's Memory Manager."""

import argparse
import csv
from dataclasses import asdict
import io
import json
from pathlib import Path
import platform
import subprocess

from run_experiments import REPO, Process, canonical, digest
from src.managers.memory import MemoryManager


FRAMES = (1, 3, 5)
POLICIES = ("FIFO", "LRU")
TRACES = ("locality", "stress")
METRICS = ("hits", "faults", "fault_rate", "evictions", "fault_latency_units")


def replay(manager, addresses):
    manager.reset()
    initial = manager.frames.copy()
    assert initial == [None] * manager.frame_count
    process = Process("trace", 0, len(addresses))
    timeline = [
        {"reference_index": index, **asdict(manager.reference(process, address))}
        for index, address in enumerate(addresses)
    ]
    metrics = manager.metrics()
    faults = sum(event["fault"] for event in timeline)
    assert metrics["references"] == len(addresses)
    assert metrics["hits"] == len(addresses) - faults
    assert metrics["faults"] == faults
    assert metrics["fault_rate"] == faults / len(addresses)
    assert metrics["evictions"] == sum(event["evicted"] is not None for event in timeline)
    assert metrics["fault_latency"] == sum(event["latency"] for event in timeline)
    return {"initial_frames": initial, "timeline": timeline, "metrics": metrics,
            "final_frames": manager.frames}


def read_trace(path):
    return [int(line, 0) for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()]


def sanity_check():
    addresses = read_trace(REPO / "test_data/trace.txt")
    for policy, evicted in zip(POLICIES, (1, 2)):
        result = replay(MemoryManager(3, 1, policy, 2), addresses)
        metrics = result["metrics"]
        assert (metrics["hits"], metrics["faults"], metrics["evictions"],
                metrics["fault_rate"], metrics["fault_latency"]) == (1, 4, 1, 0.8, 8)
        assert result["timeline"][-1]["evicted"] == ("trace", evicted)


def table(rows):
    lines = [
        "| Trace | Frames | Hits FIFO / LRU | Faults FIFO / LRU | Fault rate FIFO / LRU | "
        "Evictions FIFO / LRU | Fault latency FIFO / LRU (time units) |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for fifo, lru in zip(rows[::2], rows[1::2]):
        cells = [fifo["trace"], str(fifo["frames"])]
        for metric in METRICS:
            if metric == "fault_rate":
                cells.append(f'{fifo[metric]:.1%} / {lru[metric]:.1%}')
            else:
                cells.append(f'{fifo[metric]} / {lru[metric]}')
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def plot(rows):
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt

    matplotlib.rcParams["svg.hashsalt"] = "csc301-memory"
    for metric, title, label, filename in (
        ("faults", "Page faults by replacement policy", "Page faults", "fault_counts"),
        ("fault_rate", "Page fault rate by replacement policy", "Fault rate (%)", "fault_rates"),
    ):
        fig, axes = plt.subplots(1, 2, sharey=True, figsize=(8, 3.4), layout="constrained")
        fig.suptitle(title, fontsize=14, fontweight="bold")
        for trace, ax in zip(TRACES, axes):
            for policy, offset, color, hatch in (
                ("FIFO", -0.35, "#245881", ""), ("LRU", 0.35, "#b55b28", "//")
            ):
                scale = 100 if metric == "fault_rate" else 1
                values = [row[metric] * scale for row in rows
                          if row["trace"] == trace and row["policy"] == policy]
                bars = ax.bar([frame + offset for frame in FRAMES], values, width=0.64,
                              label=policy, color=color, hatch=hatch, edgecolor="#253343")
                assert [bar.get_height() for bar in bars] == values
                ax.bar_label(bars, fmt="%.1f" if scale == 100 else "%d", padding=3, fontsize=8)
            ax.set_title(trace.capitalize())
            ax.set_xticks(FRAMES, labels=FRAMES)
            ax.set_xlabel("Frames")
            ax.set_axisbelow(True)
            ax.grid(axis="y", alpha=0.25)
            ax.spines[["top", "right"]].set_visible(False)
        axes[0].set_ylabel(label)
        axes[0].set_ylim(0, max(row[metric] for row in rows) * scale * 1.18)
        fig.legend(*axes[0].get_legend_handles_labels(), loc="outside lower center",
                   ncols=2, frameon=False)
        for extension, metadata in (("png", {}), ("svg", {"Date": None})):
            buffer = io.BytesIO()
            fig.savefig(buffer, format=extension, dpi=300, metadata=metadata)
            yield f"figures/{filename}.{extension}", buffer.getvalue()
        plt.close(fig)


def build(output, verify):
    sanity_check()
    artifacts = {}
    source_paths = ["experiments/run_memory_experiments.py", "experiments/run_experiments.py",
                    "docs/milestone4_experiment_plan.md",
                    "src/managers/memory/memory_manager.py", "src/core/process.py",
                    "test_data/trace.txt"]
    rows = []
    for trace in TRACES:
        path = f"test_data/milestone3/trace_{trace}.txt"
        source_paths.append(path)
        addresses = read_trace(REPO / path)
        for frames in FRAMES:
            for policy in POLICIES:
                case_id = f"{trace}_{frames}_{policy.lower()}"
                settings = {"frame_count": frames, "page_size": 4096,
                            "algorithm": policy, "fault_latency": 10}
                manager = MemoryManager(**settings)
                first = replay(manager, addresses)
                second = replay(manager, addresses)
                assert first == second, case_id
                assert [event["address"] for event in first["timeline"]] == addresses
                artifacts[f"workloads/{case_id}.json"] = canonical({
                    "trace": path, "addresses": addresses, "memory": settings,
                })
                artifacts[f"raw_results/{case_id}.json"] = canonical(first)
                artifacts[f"raw_results/{case_id}_replay.json"] = canonical(second)
                metrics = first["metrics"]
                rows.append({"case_id": case_id, "trace": trace, "frames": frames,
                             "policy": policy, "references": metrics["references"],
                             **{key: metrics[key] for key in METRICS[:-1]},
                             "fault_latency_units": metrics["fault_latency"]})

    csv_buffer = io.StringIO()
    writer = csv.DictWriter(csv_buffer, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    artifacts["summary.csv"] = csv_buffer.getvalue().encode()
    artifacts["comparison.md"] = table(rows).encode()
    artifacts["figure_data.json"] = canonical(rows)
    if verify:
        for name in ("fault_counts", "fault_rates"):
            for extension in ("png", "svg"):
                path = f"figures/{name}.{extension}"
                artifacts[path] = (output / path).read_bytes()
        matplotlib_version = json.loads((output / "manifest.json").read_bytes())["matplotlib"]
    else:
        artifacts.update(plot(json.loads(artifacts["figure_data.json"])))
        import matplotlib
        matplotlib_version = matplotlib.__version__
    artifacts["manifest.json"] = canonical({
        "simulator_commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip(),
        "python": platform.python_version(), "matplotlib": matplotlib_version,
        "configurations": len(rows), "executions": 2 * len(rows),
        "seed": None, "reset_replays_match": True,
        "source_sha256": {path: digest((REPO / path).read_bytes().replace(b"\r\n", b"\n"))
                          for path in source_paths},
        "artifact_sha256": {path: digest(data) for path, data in artifacts.items()},
    })
    return artifacts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=REPO / "experiments/memory")
    parser.add_argument("--verify", action="store_true",
                        help="Replay cases and compare generated artifacts against the exports.")
    args = parser.parse_args()
    artifacts = build(args.output, args.verify)
    for filename, data in artifacts.items():
        path = args.output / filename
        if args.verify:
            if filename == "manifest.json":
                # Keep the recorded provenance after a merge or on another host.
                saved = json.loads(path.read_bytes())
                current = json.loads(data)
                for key in ("source_sha256", "artifact_sha256", "configurations",
                            "executions", "seed", "reset_replays_match"):
                    if saved[key] != current[key]:
                        parser.exit(1, f"Manifest mismatch: {key}\n")
            elif path.read_bytes() != data:
                parser.exit(1, f"Artifact mismatch: {path}\n")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
    print(f"{'Verified' if args.verify else 'Exported'} 12 cases and 12 reset replays.")


if __name__ == "__main__":
    main()
