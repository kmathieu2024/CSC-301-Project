# Memory replacement policy experiments

LRU improved one of the six FIFO/LRU comparisons. On the locality trace with
three frames it recorded 7 faults (58.3%) to FIFO's 8 (66.7%), saving one
eviction and 10 simulated time units of modeled fault latency. The other five
pairs tied on every reported metric. With one frame, the policies had no choice
of victim. With five frames, all four locality pages fit and neither policy
evicted a page. On the stress trace, every reference faulted at all three
capacities under both policies.

- [Side-by-side results](comparison.md)
- [Fault counts (SVG)](figures/fault_counts.svg) and [PNG](figures/fault_counts.png)
- [Fault rates (SVG)](figures/fault_rates.svg) and [PNG](figures/fault_rates.png)
- [Summary CSV](summary.csv), [figure data](figure_data.json), and [provenance](manifest.json)
- [Exact workload inputs](workloads/) and [raw results with reference timelines](raw_results/)

## Method

The runner reads the checked-in locality and stress address traces in order.
It sends each trace to the simulator's Memory Manager as a single process,
using 4,096-byte pages, 10 simulated time units per fault, and 1, 3, or 5 frames.
Only the policy differs within each pair. Each configuration runs twice from
empty frames via the manager's reset method. Both exports must match exactly
before aggregation. Timeline indices start at zero and follow trace order.

Fault rate is faults divided by references. The CSV and JSON store it as a
fraction. The table and rate figure display percentages. Cumulative modeled
fault latency sums the per-reference fault delays, in simulated time units.
The standalone trace replay measures replacement behavior and modeled fault
cost without CPU scheduling. The short fixture in
[the Memory expected results](../../test_data/expected_results/memory_expected.md)
also checks both policies' counters and different eviction choices.

## Reproduce

From the repository root in PowerShell, use the project interpreter and the
existing optional plotting requirements. The recorded figures use Matplotlib
3.11.2. This example installs the plotting packages in a temporary directory
and writes the rerun to a separate directory.

```powershell
uv pip install --python .venv/Scripts/python.exe --target "$env:TEMP/csc301-memory-plot" -r experiments/requirements.txt
$env:PYTHONPATH = "$env:TEMP/csc301-memory-plot"
.venv/Scripts/python.exe experiments/run_memory_experiments.py --output "$env:TEMP/csc301-memory-rerun"
.venv/Scripts/python.exe experiments/run_memory_experiments.py --verify
```

Verification replays all configurations and checks the workload, raw results,
CSV, Markdown table, and figure data against the checked-in exports. It checks
the hashes of the published figures without requiring Matplotlib. Generation
checks the plotted bar heights against the figure data and writes PNGs at
300 DPI alongside SVGs.
