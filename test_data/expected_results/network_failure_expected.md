# Network failure and rerouting scenario

Input: `test_data/milestone4/network_failure.json`.
Submit it to the existing `/api/start` endpoint, followed by `/api/run`.
Step and reset/replay use the same workload. In the dashboard, open Network
Manager and select **Load network failure demonstration**, then use Process
Manager **Run** or **Step**. The same JSON can be loaded through the existing
workload import control. Network results show the paths, timelines, and metrics
below; Reset followed by Run reproduces them.

The fixture has no Security policy and leaves the Security editor unchanged.
The expected results below assume Security is disabled or permits both sends.
Combined workloads apply an explicitly imported Security policy after complete
candidate validation; differing policies no longer require manual editor changes.
Rejected imports preserve accepted inputs and results. This fixture has no
Device requests, so Device authorization introduces no additional decisions or
timing changes. With Security enabled and both sends allowed, there are two
Network authorization decisions; reset/replay adds two more audit decisions.

Two processes submit 100-byte packets at CPU offset zero. Each has one CPU time
unit. Links are directed, carry 100 bytes per simulated time unit, and have zero
propagation delay. AB costs 1; alternate AC and CB each cost 2. Thus both packets
initially choose AB. Link AB fails at 0.5 and recovers at 3. Recovery does not retry
failed packets.

| Packet/process | Result | Physical activity | Blocked time | CPU completion |
|---|---|---|---:|---:|
| packet-0 / A | FAILED, LINK_FAILURE at 0.5 | AB transmits 0–0.5, then aborts | 0.5 | 1.5 |
| packet-1 / B | DELIVERED at 2.5 | Waits 0–0.5; AC transmits 0.5–1.5; CB transmits 1.5–2.5 | 2.5 | 3.5 |

The CPU initially idles 0–0.5, then A runs 0.5–1.5. It idles again
1.5–2.5, then B runs 2.5–3.5.
The recovery at time 3 occurs during B's CPU execution and consumes no CPU time.
Transmission and propagation completion boundaries remain separate even when
propagation duration is zero. Invalidated AB callbacks cannot complete A again.

Expected final simulation time: **3.5**. CPU busy time: **2**.

| Metric | Expected |
|---|---:|
| Submitted / delivered / failed | 2 / 1 / 1 |
| Dropped / cancelled | 0 / 0 |
| Terminal notifications | 2 |
| Delivered payload | 100 bytes |
| Delivered throughput | 1 / 3.5 packets per time unit |
| Payload goodput | 100 / 3.5 bytes per time unit |
| B queue wait / transmission / propagation | 0.5 / 2 / 0 time units |
| B committed path | AC, CB |

| Link | Busy | Idle | Unavailable | Wire bytes | Fully serialized bytes |
|---|---:|---:|---:|---:|---:|
| ab | 0.5 | 0.5 | 2.5 | 50 | 0 |
| ac | 1 | 2.5 | 0 | 100 | 100 |
| cb | 1 | 2.5 | 0 | 100 | 100 |

Each link's time totals sum to 3.5. Utilization is busy / 3.5, expressed as a
fraction. AB's queue integral is 1 waiting packet × 0.5 time units = 0.5;
its average queue length is 0.5 / 3.5. Alternate queues never accumulate waiters.
Wire traffic includes aborted serialization and counts each hop; delivered
payload counts B once, so 250 wire bytes do not imply 250 delivered bytes.

All configured controls are processed by a full Run, including controls after
process completion. This fixture's last control is before its final CPU completion.
At identical timestamps the engine compares owner PID or topology target ID,
then insertion ID; there is no universal failure-before-completion priority.

Regression evidence: `tests/test_network_api.py`,
`test_deterministic_failure_demo_reroutes_and_matches_hand_calculation`.


## Final performance statistics and node bytes

Actual execution preserves all timing and traffic values above. New metrics:

| Metric | Verified value |
|---|---:|
| delivery_rate_percent | 50 |
| drop_rate_percent | 0 |
| jitter | null |

One of two submitted packets is delivered. The other is FAILED, not DROPPED, so
the drop rate is zero. Jitter has no valid adjacent delivered pair in this flow.

| Node | bytes_transmitted | bytes_received |
|---|---:|---:|
| a | 150 | 0 |
| b | 0 | 100 |
| c | 100 | 100 |
| d | 0 | 0 |
| Total | 250 | 200 |

A serializes 50 aborted AB bytes plus 100 AC bytes. C receives the complete AC
hop and serializes 100 CB bytes. B receives the complete CB hop. D has no traffic.
The aborted AB transmission adds no RX. Unique delivered payload remains 100;
per-hop reception totals 200, and per-hop wire TX totals 250.

`network_metrics.nodes` includes all nodes in sorted ID order. TX projects exact
per-link wire accounting, including partial/fractional and aborted serialization,
before final float conversion. RX uses committed packet paths, not operation end
timestamps: cancelled/failed propagation can end without receiving a payload.
Committed intermediate RX remains counted even after downstream failure or drop.
Local delivery adds no wire TX/RX. Recovery preserves traffic; reset clears it.

Jitter uses end-to-end delay `finished_at - submitted_at` of DELIVERED packets.
Within each original source/destination flow, order by submission sequence. Sum
absolute differences of adjacent delivered delays; divide aggregate variation by
aggregate valid-pair count. Flows with fewer than two deliveries add no pairs.
No pairs gives null; identical delays give zero. Failed/dropped/cancelled/in-flight
packets are excluded. Priority reordering does not change sample order. Units are
simulated time, and no random timing is introduced.

Delivery/drop percentages are `100 * outcome_count / submitted`, null for zero
submissions. In-flight packets remain in the denominator; Security-denied requests
that never become packets do not. FAILED and CANCELLED remain separate outcomes,
so the two percentages need not sum to 100. Existing latency, throughput, and
goodput definitions are unchanged. Exact arithmetic avoids intermediate overflow;
unrepresentable final metrics are JSON null. Only dashboard display is rounded.
Standalone snapshots, engine/API results, and exported JSON share the new fields.
The Network summary shows jitter/rates; the node table labels wire TX and complete
received bytes, including zero-traffic nodes. Null displays as —, never false zero.

## Numeric jitter and genuine queue-drop fixtures

These small additional workloads exercise statistics the failure demo cannot.
They do not replace this failure fixture or execute the policy experiment plan.

| Fixture | Delivered | Dropped | Delays of delivered packets | Jitter | Delivery/drop % | TX / RX | Final time |
|---|---:|---:|---|---:|---|---|---:|
| network_jitter.json | 3 | 0 | 1, 2, 3 | 1 | 100 / 0 | 300 / 300 | 4 |
| network_drop.json | 1 | 1 | 1 | null | 50 / 50 | 100 / 100 | 2 |

Both use a directed a → b link, size 100 bytes, bandwidth 100 bytes/time unit,
zero propagation, FIFO, and synchronous requests at CPU offset zero. All processes
arrive at 0 with burst 1; Memory is disabled and context-switch cost is zero.

`network_jitter.json` has three processes and waiting capacity 4. Serializations
are 0–1, 1–2, 2–3; delays are 1, 2, 3. Jitter is (|2−1| + |3−2|)/2 = 1.
CPU executions are 1–2, 2–3, 3–4. All packets deliver; a TX = b RX = 300.

`network_drop.json` has two processes and waiting capacity 0. A's packet starts
serialization at 0 and delivers at 1. B's packet drops immediately at 0 with
QUEUE_FULL; B runs 0–1, then A runs 1–2. One delivered packet gives no jitter pair.
No bytes are charged to the dropped packet; a TX = b RX = 100.

Import these files through the dashboard's existing upload control. They contain
no Security policy, so use disabled Security or grant network:send to their process
identities. Start/Run and Reset/Step reproduce their full results exactly.

Regression commands:

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest tests/test_network_metrics.py tests/test_network_api.py -q -p no:cacheprovider
```

Unit coverage additionally verifies priority delays in submission order 1,4,3,2
(jitter 5/3), and weighted flows with delays 1,2,3 and 2,4 (jitter 4/3), singleton
exclusion, partial/aborted traffic, local delivery, strict JSON, and passive reads.
