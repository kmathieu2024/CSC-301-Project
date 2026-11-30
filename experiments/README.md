# Device and Network policy experiments

This directory executes the Device/Network portions of
[the team's experiment plan](../docs/milestone4_experiment_plan.md). The
[Memory study](memory/README.md) has its own runner and exports.
See [RESULTS.md](RESULTS.md) for tables,
interpretation and figure links, and [inventory.txt](inventory.txt) for every
prospective artifact. Simulator source: `1435cb4ad5bc430a72119979c9ee9389e842f8b8`.

## Reproduce

From the repository root, using Python 3.11+:

```bash
# No plotting dependencies needed for simulation, CSVs or existing-data checks.
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python experiments/run_experiments.py --output /tmp/csc301-policy-data
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python experiments/run_experiments.py --verify
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest tests/test_policy_experiments.py -q -p no:cacheprovider

# Optional isolated plotting environment; never simulator runtime dependencies.
.venv/bin/python -m venv /tmp/csc301-experiment-env
/tmp/csc301-experiment-env/bin/python -m pip install -r experiments/requirements.txt
PYTHONDONTWRITEBYTECODE=1 /tmp/csc301-experiment-env/bin/python experiments/run_experiments.py --figures
```

The actual generation used `/private/tmp/csc301-experiment-env/bin/python`,
Python 3.13.15 and Matplotlib 3.11.2. `manifest.json` records the platform,
interpreter, dependency versions, command, source and driver hashes, exact plan
hash, case identities and SHA-256/size of each generated data/figure artifact.
The optional requirements lock records all plotting dependencies, including
NumPy, without changing runtime requirements. This exact plotting lock requires
Python 3.12+ (NumPy/contourpy); Python 3.13.15 was used. Simulation and CSV-only
commands retain the project's Python 3.11+ requirement. No randomness is used (engine
seed 0). Export verification needs only the standard library and simulator.

Generation overwrites the named experiment outputs. Use a different `--output`
to preserve an earlier study. Existing figure outputs require `--figures` when
regenerating, preventing stale plots from being retained after new runs.

## Controlled workloads and execution

Six Device configurations compare FCFS, SSTF and SCAN under simultaneous
cylinders 60/20/70 and staggered (arrival, cylinder) pairs
(0,60), (1,20), (2,70), (3,18), (4,72), (5,74). All use bounds 0–99,
head 50 UP, seek cost 1 time unit/cylinder and service 2 units. CPU FCFS,
context-switch cost 0, one burst-unit process per request, offset 0, no Memory,
Security or lifecycle failures are used. Only disk policy differs within a case.
The real SimulationEngine admits all requests at their exact planned arrivals;
the exported engine final time includes one CPU unit after the last I/O.

Four standalone Network configurations compare FIFO and nonpreemptive PRIORITY
at nominal and overload loads. Directed link a→b has bandwidth 100 bytes/unit,
propagation 0.5, routing cost 1, three **waiting** slots and 200-byte packets.
Nominal (arrival, priority): (0,1), (.25,2), (.5,0), (.75,2). Overload adds
(1,0), (1.25,2). Hop limit 16; no failures or security authorization are involved.
Only queue policy differs. Lower numeric priority is higher priority.

Network inputs intentionally use `packet_arrivals` for the standalone driver,
not dashboard CPU-offset requests. This preserves fractional exogenous arrivals
without rounding or CPU dispatch delays. The real manager supplies selection,
routing, timing, metrics and NetworkUpdate operations. The harness only delivers
arrivals/callbacks by (timestamp, insertion sequence), initially inserting arrivals
first. No planned arrival ties a completion, so that tie rule does not affect the
comparisons. No simulated CPU time or process blocked time is claimed for these
standalone runs. The engine and dashboard contracts are unchanged.

Each of ten configurations runs once and once after **reset**: twelve Device
and eight Network executions, twenty total. Development/test reruns repeat these
same cases; they are not additional independent statistical samples. Full raw
results of both study executions are retained. Reset changes standalone packet
and notification `generation` fields to invalidate callbacks. Replay comparisons
ignore only numeric fields named `generation`, retaining every other timestamp,
sequence, event, notification, path and metric. No other differences are accepted.

## Exports and units

- `device/workloads/`, `network/workloads/`: exact ten inputs.
- `device/raw_results/`, `network/raw_results/`: first and reset-replay JSONs.
- Device CSVs: summary, per-request metrics, committed head history, operation
  timeline and per-process blocked/completion metrics.
- Network CSVs: summary, per-packet, per-node, per-link, per-priority and operation
  timeline. Packet IDs link outcomes to raw histories and callback intervals.
- `figure_data.json`: exact source numbers for all thirteen figures.
- `*/figures/`: thirteen PNGs (300 DPI) and thirteen SVG vector equivalents.
- `verification.json`: latest artifact-check result; `manifest.json`: provenance.

Every CSV row includes workload, policy and case ID. Headers ending `_units`
use simulated time; cylinders and bytes are explicit. Throughput is completed
requests or delivered packets per simulated time; goodput is unique delivered
payload bytes per time. Utilization columns ending `_percent` use 0–100; raw
backend `utilization` columns use 0–1. Other scalar metric names retain backend
units: queue areas are packet×time, queue lengths packets, busy/idle/unavailable
times simulated time, and wire bytes bytes (partial serialization may be
fractional). All backend floats retain full serialization precision. Tables and
figure annotations round only for presentation. JSON null becomes a **blank CSV
cell**, plotted as unavailable (N/A), never zero. Genuine zero remains numeric.
JSON-encoded list/dictionary cells retain orders and reason counts.

Jitter is mean absolute successive delivered delay variation within each original
source/destination flow, sorted by submission sequence. Aggregate variation is
weighted by adjacent-pair count; fewer than two delivered packets gives null.
Delivery/drop percentages divide their distinct terminal counts by submitted
packets, including in-flight packets; FAILED/CANCELLED remain separate. Security
denials never create packets. TX sums outgoing serialized wire bytes, including
aborts; RX counts only committed complete hop arrivals. Unique delivered payload
counts one successful packet once, while multihop wire traffic can count more.

Device head history is a passive projection of completed seeks and physical SCAN
endpoints. Curves use actual timestamps, hold the last committed cylinder through
the snapshot time, and do not fabricate continuous trajectories. Initial/head
and movement sums are reconciled with runtime and metrics. Aborted movement must
contribute zero. Reported queue wait ends at activation; turnaround also includes
seek and service. Endpoint time belongs to the disk, not request service.

## Verification and limitations

The verifier checks exact planned inputs, all ten reset comparisons, head and
traffic accounting, jitter/rate definitions, no nonfinite/negative metric values,
strict JSON, byte-for-byte CSV reconstruction, figure source numbers, and all
artifact hashes. Driver hashes are checked to identify outdated exports.
It does not infer visual correctness from hashes; figures were separately opened
and visually reviewed. PNGs and SVGs show the same generated data.

Only two finite workloads per manager are studied. Deterministic replays establish
reproducibility, not significance, confidence intervals or universal policy
rankings. No sustained starvation, topology diversity, failures, RBAC or CPU
policy comparisons are claimed. Existing failure/recovery demonstrations and
regressions remain separate and unchanged. The authoritative instructor handout
was not available; compliance beyond the checked-in plan is not asserted.
