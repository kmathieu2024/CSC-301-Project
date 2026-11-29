"""Reproducible report figures read only exported CSVs; Matplotlib is optional."""

import csv
import json
import os
from pathlib import Path
import tempfile

COLORS = {"FCFS": "#0072B2", "SSTF": "#D55E00", "SCAN": "#009E73",
          "FIFO": "#0072B2", "PRIORITY": "#D55E00"}


def read_rows(root: Path, name: str) -> list[dict]:
    """Read CSV without coercing empty/unavailable values into zero."""
    with (root / name).open(newline="") as stream:
        return list(csv.DictReader(stream))


def number(value: str) -> float | None:
    """Decode nullable plotted numbers; raw CSV precision is preserved on disk."""
    return float(value) if value != "" else None


def grouped(rows: list[dict], column: str, policies: list[str]) -> dict:
    """Capture the exact source values consumed by grouped-bar figures."""
    names = list(dict.fromkeys(row["workload"] for row in rows))
    return {"workloads": names, "policies": policies,
            "values": [{"policy": policy, "y": [number(next(
                r[column] for r in rows if r["policy"] == policy and r["workload"] == name))
                for name in names]} for policy in policies]}


def figure_data(root: Path) -> list[dict]:
    """Build auditable figure inputs from CSV data, without importing Matplotlib."""
    device = read_rows(root, "device/summary.csv")
    network = read_rows(root, "network/summary.csv")
    policies = ["FCFS", "SSTF", "SCAN"]
    queues = ["FIFO", "PRIORITY"]
    specs = []
    for ident, title, label, rows, key, selected in (
        ("device/head_movement", "Committed disk-head movement", "Movement (cylinders)", device, "head_movement_cylinders", policies),
        ("device/turnaround", "Device request turnaround", "Mean turnaround (simulation units)", device, "mean_turnaround_units", policies),
        ("network/delivery_latency", "Delivered-packet latency", "Mean delivery latency (simulation units)", network, "mean_delivery_latency_units", queues),
        ("network/jitter", "Submission-ordered delivery-delay jitter", "Jitter (simulation units)", network, "jitter_units", queues),
    ):
        specs.append({"id": ident, "kind": "grouped", "title": title,
                      "ylabel": label, **grouped(rows, key, selected)})
    for ident, title, rows, selected, panels in (
        ("device/queue_wait", "Device request queue waiting", device, policies,
         [("Mean wait", "mean_queue_wait_units", "Queue wait (simulation units)"),
          ("Maximum wait", "max_queue_wait_units", "Queue wait (simulation units)")]),
        ("device/utilization_throughput", "Disk activity and completions", device, policies,
         [("Disk utilization", "utilization_percent", "Utilization (%)"),
          ("Device throughput", "throughput_completed_per_unit", "Completed requests / simulation unit")]),
        ("network/delivery_drop_rates", "Accepted-packet outcomes", network, queues,
         [("Delivered / submitted", "delivery_rate_percent", "Delivery rate (%)"),
          ("Dropped / submitted", "drop_rate_percent", "Drop rate (%)")]),
        ("network/throughput_goodput", "Delivered packets and unique payload", network, queues,
         [("Throughput", "throughput_packets_per_unit", "Delivered packets / simulation unit"),
          ("Goodput", "goodput_payload_bytes_per_unit", "Unique delivered bytes / simulation unit")]),
    ):
        specs.append({"id": ident, "kind": "panels", "title": title,
            "panels": [{"title": caption, "ylabel": label,
                        **grouped(rows, key, selected)} for caption, key, label in panels]})
    history = read_rows(root, "device/head_history.csv")
    names = list(dict.fromkeys(row["workload"] for row in device))
    specs.append({"id": "device/head_trajectories", "kind": "trajectories",
        "title": "Committed disk-head position (step, not physical interpolation)",
        "panels": [{"workload": name, "series": [{"policy": policy,
            "time": [number(p["timestamp"]) for p in history if p["workload"] == name and p["policy"] == policy],
            "cylinder": [number(p["cylinder"]) for p in history if p["workload"] == name and p["policy"] == policy],
            "event": [p["event"] for p in history if p["workload"] == name and p["policy"] == policy],
            "hold_until": number(next(r["final_time_units"] for r in device if r["workload"] == name and r["policy"] == policy))}
            for policy in policies]} for name in names]})
    requests = read_rows(root, "device/request_metrics.csv")
    specs.append({"id": "device/wait_distributions", "kind": "boxes",
        "title": "Individual Device queue waits (small deterministic samples)",
        "panels": [{"workload": name, "policies": policies,
                    "values": [[number(r["queue_waiting_time"]) for r in requests
                                if r["workload"] == name and r["policy"] == policy]
                               for policy in policies]} for name in names]})
    priorities = read_rows(root, "network/priority_metrics.csv")
    specs.append({"id": "network/priority_queue_wait", "kind": "panels",
        "title": "Delivered-packet waiting by priority (0 is highest)",
        "panels": [{"title": name, "ylabel": "Mean delivered queue wait (simulation units)",
                    "workloads": ["0 (high)", "1", "2 (low)"], "policies": queues,
                    "values": [{"policy": policy, "y": [number(next(
                        r["mean_queue_wait_delivered_units"] for r in priorities
                        if r["workload"] == name and r["policy"] == policy and r["priority"] == str(p)))
                        for p in (0, 1, 2)]} for policy in queues]}
                   for name in ("nominal", "overload")]})
    nodes = read_rows(root, "network/node_metrics.csv")
    specs.append({"id": "network/node_traffic", "kind": "nodes",
        "title": "Per-node wire TX and successfully received payload",
        "panels": [{"workload": row["workload"], "policy": row["policy"],
                    "nodes": [{"node_id": n["node_id"], "tx": number(n["bytes_transmitted"]),
                               "rx": number(n["bytes_received"])} for n in nodes
                              if n["case_id"] == row["case_id"]]} for row in network]})
    links = read_rows(root, "network/link_metrics.csv")
    utilization = grouped(links, "utilization", queues)
    for series in utilization["values"]:
        series["y"] = [None if y is None else y * 100 for y in series["y"]]
    specs.append({"id": "network/link_utilization", "kind": "grouped",
                  "title": "Link AB serialization utilization", "ylabel": "Utilization (%)",
                  **utilization})
    return specs


def draw_bars(ax, spec: dict) -> None:
    """Plot valid values only. Null is labelled N/A, never drawn as a zero bar."""
    width = 0.75 / len(spec["policies"])
    for index, series in enumerate(spec["values"]):
        policy = series["policy"]
        for position, value in enumerate(series["y"]):
            x = position + (index - (len(spec["policies"]) - 1) / 2) * width
            if value is None:
                ax.text(x, 0.05, "N/A", rotation=90, ha="center",
                        transform=ax.get_xaxis_transform(), color="#555555")
                continue
            ax.bar(x, value, width=width, color=COLORS[policy],
                   label=policy if position == 0 else None)
            ax.annotate(f"{value:.3g}", (x, value), xytext=(0, 4),
                        textcoords="offset points", ha="center", fontsize=8)
    ax.set_xticks(range(len(spec["workloads"])), spec["workloads"])
    ax.set_ylabel(spec["ylabel"])
    ax.set_ylim(bottom=0)
    ax.margins(y=0.2)
    if not ax.get_legend_handles_labels()[0]:
        ax.set_ylim(0, 1)
    else:
        ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.15),
                  ncol=len(spec["policies"]), frameon=False, fontsize=8)
    ax.grid(axis="y", alpha=0.25)
    ax.set_axisbelow(True)


def generate_figures(root: Path) -> list[str]:
    """Write 300-DPI PNG and deterministic SVG versions of thirteen figures."""
    os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "csc301-mpl"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "svg.hashsalt": "csc301-policy-experiments",
                         "axes.spines.top": False, "axes.spines.right": False})
    specs, paths = figure_data(root), []
    for spec in specs:
        kind = spec["kind"]
        if kind == "grouped":
            fig, ax = plt.subplots(figsize=(7.5, 4.6), layout="constrained")
            draw_bars(ax, spec)
            ax.set_title(spec["title"], pad=38)
        elif kind == "panels":
            fig, axes = plt.subplots(1, 2, figsize=(11, 4.8), layout="constrained")
            for ax, panel in zip(axes, spec["panels"]):
                draw_bars(ax, panel)
                ax.set_title(panel["title"], pad=38)
            fig.suptitle(spec["title"], fontsize=13)
        elif kind == "trajectories":
            fig, axes = plt.subplots(1, 2, figsize=(11, 4.8), layout="constrained")
            for ax, panel in zip(axes, spec["panels"]):
                for series in panel["series"]:
                    color = COLORS[series["policy"]]
                    ax.step(series["time"] + [series["hold_until"]],
                            series["cylinder"] + [series["cylinder"][-1]],
                            where="post", color=color, label=series["policy"])
                    for time, cylinder, event in zip(series["time"], series["cylinder"], series["event"]):
                        ax.scatter(time, cylinder, color=color, s=26,
                                   marker="D" if event == "SCAN_ENDPOINT_COMPLETED" else "o",
                                   clip_on=False)
                ax.set(title=panel["workload"] + " (diamonds: SCAN endpoints)",
                       xlabel="Simulation time (units)", ylabel="Committed cylinder",
                       ylim=(0, 99), xlim=(0, None))
                ax.set_yticks([0, 25, 50, 75, 99])
                ax.legend(frameon=False)
                ax.grid(alpha=0.25)
            fig.suptitle(spec["title"], fontsize=12)
        elif kind == "boxes":
            fig, axes = plt.subplots(1, 2, figsize=(10, 4.8), layout="constrained")
            for ax, panel in zip(axes, spec["panels"]):
                labels = [f"{p}\n(n={len(v)})" for p, v in zip(panel["policies"], panel["values"])]
                boxes = ax.boxplot(panel["values"], tick_labels=labels, patch_artist=True,
                                   medianprops={"color": "black"})
                for box, policy in zip(boxes["boxes"], panel["policies"]):
                    box.set_facecolor(COLORS[policy])
                    box.set_alpha(0.7)
                ax.set(title=panel["workload"], ylabel="Queue wait (simulation units)", ylim=(0, None))
                ax.grid(axis="y", alpha=0.25)
            fig.suptitle(spec["title"], fontsize=13)
        else:
            fig, axes = plt.subplots(2, 2, figsize=(9, 6.8), layout="constrained")
            for ax, panel in zip(axes.flat, spec["panels"]):
                for i, node in enumerate(panel["nodes"]):
                    for offset, key, hatch in [(-0.18, "tx", ""), (0.18, "rx", "//")]:
                        value = node[key]
                        if value is None:
                            ax.text(i + offset, 0.05, "N/A", ha="center",
                                    transform=ax.get_xaxis_transform())
                            continue
                        ax.bar(i + offset, value, 0.34, color=COLORS[panel["policy"]],
                               hatch=hatch, alpha=0.85, edgecolor="black",
                               label=("TX wire" if key == "tx" else "RX committed") if i == 0 else None)
                        ax.annotate(f"{value:g}", (i + offset, value), xytext=(0, 3),
                                    textcoords="offset points", ha="center", fontsize=8)
                ax.set_xticks(range(len(panel["nodes"])), [n["node_id"] for n in panel["nodes"]])
                ax.set(title=panel["workload"] + " / " + panel["policy"], ylabel="Bytes", ylim=(0, 1000))
                ax.legend(frameon=False, fontsize=8)
                ax.grid(axis="y", alpha=0.25)
            fig.suptitle(spec["title"], fontsize=13)
        manager, name = spec["id"].split("/")
        stem = root / manager / "figures" / name
        stem.parent.mkdir(parents=True, exist_ok=True)
        for extension in ("png", "svg"):
            path = stem.with_suffix("." + extension)
            metadata = {"Date": None, "Creator": "CSC-301 experiment driver"} if extension == "svg" else {"Software": "CSC-301 experiment driver"}
            fig.savefig(path, dpi=300, bbox_inches="tight", metadata=metadata)
            if extension == "svg":
                # Matplotlib emits whitespace-only lines; keep patches reviewable.
                path.write_text("\n".join(line.rstrip() for line in
                                          path.read_text().splitlines()) + "\n")
            paths.append(str(path.relative_to(root)))
        plt.close(fig)
    (root / "figure_data.json").write_text(json.dumps(specs, indent=2, sort_keys=True,
                                                     allow_nan=False) + "\n")
    return paths
