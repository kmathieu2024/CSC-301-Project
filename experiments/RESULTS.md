# Device and Network policy experiment results

## Design and provenance

The [documented plan](../docs/milestone4_experiment_plan.md) supplies all arrivals,
request cylinders, link parameters, packet priorities and waiting capacity.
Source commit: `1435cb4ad5bc430a72119979c9ee9389e842f8b8`.
See [README](README.md) for commands, exact environment, export schemas and
execution-mode rationale. No planned experimental parameter was changed.

Independent variables: disk FCFS/SSTF/SCAN and link FIFO/PRIORITY, compared within
fixed workloads. Dependent variables include movement, wait, turnaround, latency,
jitter, outcomes, utilization and throughput. All other parameters are controlled.
Six Device configurations each run/reset/replay (12 executions); four Network
configurations each run/reset/replay (8 executions). Ten replay comparisons pass.
Repeated deterministic execution is reproducibility evidence, not independent
statistical sampling. Memory experiments were neither modified nor executed.

The Device cases use the shared engine. Network cases use real standalone
NetworkManager operations to preserve exact fractional arrivals; a CPU burst
following an immediate drop must not delay later exogenous packet submission.
This is the approved backend-driver option, not a changed arrival schedule or a
new transport simulator. Device includes a fixed CPU tail of one unit; Network
ends at its last packet callback and includes no CPU overhead. Compare policies
within each manager, not the final-time scales across managers.

## Device comparisons

All times below are simulated units; movement is cylinders. Counts complete with
zero failed/cancelled requests. Queue wait ends at activation, excluding seek.
Mean turnaround equals mean process blocked time in these offset-zero workloads.
Every request has service duration 2. Tables use six significant digits only for
presentation; CSVs and raw JSON retain full backend precision.

| Workload | Policy | Requests | Movement | Mean wait | Max wait | Mean turnaround / blocked | Mean seek | Engine end |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| simultaneous | FCFS | 3 | 100 | 22 | 54 | 57.3333 | 33.3333 | 107 |
| simultaneous | SSTF | 3 | 70 | 12 | 24 | 37.3333 | 23.3333 | 77 |
| simultaneous | SCAN | 3 | 128 | 21.6667 | 53 | 56.6667 | 33 | 135 |
| staggered | FCFS | 6 | 208 | 88.8333 | 211 | 125.5 | 34.6667 | 221 |
| staggered | SSTF | 6 | 80 | 28.1667 | 85 | 43.5 | 13.3333 | 93 |
| staggered | SCAN | 6 | 130 | 40.6667 | 135 | 60.1667 | 17.5 | 143 |

Disk time and rate accounting (throughput = completions / engine elapsed time):

| Workload | Policy | Busy | Idle | Unavailable | Last I/O | Utilization % | Throughput |
| --- | --- | --- | --- | --- | --- | --- | --- |
| simultaneous | FCFS | 106 | 1 | 0 | 106 | 99.0654 | 0.0280374 |
| simultaneous | SSTF | 76 | 1 | 0 | 76 | 98.7013 | 0.038961 |
| simultaneous | SCAN | 134 | 1 | 0 | 134 | 99.2593 | 0.0222222 |
| staggered | FCFS | 220 | 1 | 0 | 220 | 99.5475 | 0.0271493 |
| staggered | SSTF | 92 | 1 | 0 | 92 | 98.9247 | 0.0645161 |
| staggered | SCAN | 142 | 1 | 0 | 142 | 99.3007 | 0.041958 |

### Observations and interpretation

- Simultaneous service order: FCFS 60→20→70; SSTF and SCAN 60→70→20.
  Completed-operation movement is respectively 100, 70 and 128 cylinders.
- Staggered service order: FCFS 60→20→70→18→72→74; SSTF and SCAN
  60→70→72→74→20→18. Movement is respectively 208, 80 and 130.
- SSTF has the smallest movement and mean wait in these two finite cases.
  This does not establish fairness under a continuing arrival stream: the two
  requests behind the head wait while the nearby upper cluster is served.
- SCAN reaches the physical cylinder 99 before reversal. For simultaneous
  requests, travel from 70 to 99 and back adds 58 cylinders compared with SSTF;
  for staggered requests, travel from 74 to 99 and back adds 50. These are true
  SCAN endpoint costs, not LOOK behavior or request service time.
- Simultaneous SCAN mean wait (21.6667) is slightly below FCFS (22), although
  SCAN moves farther and ends later. No forced universal ranking is justified.
- All disks have one idle unit at the final CPU tail. A slower policy can
  therefore show greater utilization because it spends longer moving. High
  utilization here is not evidence of greater efficiency or throughput.
- Each completed seek/endpoint matches a committed history point, movement sums
  match backend head_movement, final history matches runtime cylinder, and all
  planned arrivals match request timestamps. No aborted movement is fabricated.
  Failures remain covered by separate demonstrations/regressions rather than
  contaminating controlled policy comparisons.

## Network comparisons

All four cases deliver four packets at final time 8.5, fail/cancel none, and have
mean delivered latency 5.125 and maximum latency 7.75. Distinct source/destination
flows are never mixed for jitter; these workloads contain one flow a→b.

| Load | Policy | Submitted | Delivered | Dropped | Delivery % | Drop % | Jitter | Mean wait all | Mean wait delivered | Max wait |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| nominal | FIFO | 4 | 4 | 0 | 100 | 0 | 1.75 | 2.625 | 2.625 | 5.25 |
| nominal | PRIORITY | 4 | 4 | 0 | 100 | 0 | 3.25 | 2.625 | 2.625 | 5.25 |
| overload | FIFO | 6 | 4 | 2 | 66.6667 | 33.3333 | 1.75 | 1.75 | 2.625 | 5.25 |
| overload | PRIORITY | 6 | 4 | 2 | 66.6667 | 33.3333 | 3.25 | 1.75 | 2.625 | 5.25 |

All four cases: throughput = 4/8.5 = 0.47058823529411764 packets/unit;
goodput = 800/8.5 = 94.11764705882354 payload bytes/unit; unique delivered
payload = 800 bytes, serialized wire = 800 bytes. Link ab busy = 8,
idle = 0.5, unavailable = 0, utilization = 8/8.5 = 94.11764705882354%.
Node a has TX 800 / RX 0 bytes, node b TX 0 / RX 800 bytes.
All overload drops are QUEUE_FULL; no packet failure is relabelled as a drop.

### Priority-specific outcomes and latency

Zero is highest priority. Mean/max latency include delivered packets only;
mean queue wait below also uses delivered packets. The per-priority CSV includes
an additional all-submitted queue-wait mean to make the denominator explicit.

| Load | Policy | Priority | Submitted | Delivered | Dropped | Mean latency | Max latency | Mean wait | Max wait |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| nominal | FIFO | 0 | 1 | 1 | 0 | 6 | 6 | 3.5 | 3.5 |
| nominal | FIFO | 1 | 1 | 1 | 0 | 2.5 | 2.5 | 0 | 0 |
| nominal | FIFO | 2 | 2 | 2 | 0 | 6 | 7.75 | 3.5 | 5.25 |
| nominal | PRIORITY | 0 | 1 | 1 | 0 | 4 | 4 | 1.5 | 1.5 |
| nominal | PRIORITY | 1 | 1 | 1 | 0 | 2.5 | 2.5 | 0 | 0 |
| nominal | PRIORITY | 2 | 2 | 2 | 0 | 7 | 7.75 | 4.5 | 5.25 |
| overload | FIFO | 0 | 2 | 1 | 1 | 6 | 6 | 3.5 | 3.5 |
| overload | FIFO | 1 | 1 | 1 | 0 | 2.5 | 2.5 | 0 | 0 |
| overload | FIFO | 2 | 3 | 2 | 1 | 6 | 7.75 | 3.5 | 5.25 |
| overload | PRIORITY | 0 | 2 | 1 | 1 | 4 | 4 | 1.5 | 1.5 |
| overload | PRIORITY | 1 | 1 | 1 | 0 | 2.5 | 2.5 | 0 | 0 |
| overload | PRIORITY | 2 | 3 | 2 | 1 | 7 | 7.75 | 4.5 | 5.25 |

### Observations and interpretation

- Packet 0 serializes from 0–2 under both policies: higher-priority arrivals do
  not preempt it. Serialization takes 200/100 = 2; propagation adds 0.5.
- FIFO completion order is 0,1,2,3 at 2.5,4.5,6.5,8.5. PRIORITY order is
  0,2,1,3 at the same completion times. Priority-0 packet 2 latency improves
  from 6 to 4; low-priority delivered mean latency rises from 6 to 7.
- By submission order, FIFO delivered delays are 2.5,4.25,6,7.75, producing
  jitter (1.75+1.75+1.75)/3 = 1.75. PRIORITY delays are
  2.5,6.25,4,7.75, giving (3.75+2.25+3.75)/3 = 3.25.
  Earlier delivery of one packet does not imply lower aggregate jitter.
- At times 1 and 1.25, overload arrivals 4 and 5 find all three waiting slots
  full while packet 0 remains active. Drop-tail rejects both under either
  policy, including the priority-0 arrival; priority selection does not evict
  a buffered packet. Both deliver 4/6 and drop 2/6.
- The backend average queue wait includes immediately dropped packets with
  zero wait. Its overload mean falls from 2.625 to 1.75 even though the four
  delivered packets' mean remains 2.625. This denominator effect is not an
  improvement in delivered-packet queueing. Both means are exported separately.
- Identical counts/payload and serialization times explain unchanged throughput,
  goodput and utilization. Priority redistributes delay rather than increasing
  link capacity. Neither finite workload demonstrates sustained starvation.
  SSTF and strict priority have no aging: continuing nearby/high-priority
  arrivals can delay other queued work indefinitely. These finite traces do
  not measure that risk or prove fairness under sustained load.

## Accounting and reproducibility

Ten exact reset comparisons pass after excluding only standalone numeric
`generation` fields that intentionally invalidate old callback tokens. Every
other observable value matches. Raw initial/replay files preserve those original
generations for inspection; each manifest case records an observable SHA-256.

Verified invariants include head movement/history agreement, exact admissions,
completed operation busy intervals, node TX = link wire totals, RX = committed
hop payload, unique payload = delivered packet sizes, terminal counts, jitter
submission-order arithmetic and percentage denominators. Strict JSON has no
NaN/Infinity; null remains unavailable in CSV and plotting code. These workloads
produce numeric jitter; insufficient-sample null behavior remains covered by
Network metrics and new export-format regression tests. All thirteen figures
are generated from exported CSVs; figure_data.json and reconstruction checks
validate that correspondence. Both PNG and SVG artifacts are content-hashed.
All thirteen PNGs were opened and visually inspected for readable labels,
units, legends and unclipped content.

## Figures

PNG files are 300 DPI; each has a same-name SVG vector alternative.

- [device: head movement](device/figures/head_movement.png) ([SVG](device/figures/head_movement.svg)).
- [device: head trajectories](device/figures/head_trajectories.png) ([SVG](device/figures/head_trajectories.svg)).
- [device: queue wait](device/figures/queue_wait.png) ([SVG](device/figures/queue_wait.svg)).
- [device: turnaround](device/figures/turnaround.png) ([SVG](device/figures/turnaround.svg)).
- [device: utilization throughput](device/figures/utilization_throughput.png) ([SVG](device/figures/utilization_throughput.svg)).
- [device: wait distributions](device/figures/wait_distributions.png) ([SVG](device/figures/wait_distributions.svg)).
- [network: delivery latency](network/figures/delivery_latency.png) ([SVG](network/figures/delivery_latency.svg)).
- [network: jitter](network/figures/jitter.png) ([SVG](network/figures/jitter.svg)).
- [network: delivery drop rates](network/figures/delivery_drop_rates.png) ([SVG](network/figures/delivery_drop_rates.svg)).
- [network: throughput goodput](network/figures/throughput_goodput.png) ([SVG](network/figures/throughput_goodput.svg)).
- [network: priority queue wait](network/figures/priority_queue_wait.png) ([SVG](network/figures/priority_queue_wait.svg)).
- [network: node traffic](network/figures/node_traffic.png) ([SVG](network/figures/node_traffic.svg)).
- [network: link utilization](network/figures/link_utilization.png) ([SVG](network/figures/link_utilization.svg)).

## Limits and review status

This study covers two workloads per manager, one disk geometry and one directed
link; it is not a general performance proof. Continuous arrivals, adversarial
starvation, varied packet sizes, multihop failures and RBAC are outside these
comparisons and retain separate functional tests. No confidence interval or
statistical significance is inferred from identical replays. The authoritative
instructor handout was unavailable; the checked-in team plan is the design
source. Existing four expected failures remain unresolved. Simulator algorithms,
Device/Network metrics, DM-A07 behavior and teammates' experiments are unchanged.
