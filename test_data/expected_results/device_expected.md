# Device demonstration expected results

Input: `test_data/milestone4/devices.json`. CPU FCFS, context-switch cost 0,
memory disabled. Three processes arrive at 0 and execute four CPU units each.
There are 12 synchronous requests: 5 disk, 4 printer, and 3 keyboard operations.
The scheduled controls fail printer0 at time 1 with reason `Simulated printer
failure` and recover it at time 2. Eleven requests complete and one intentionally
fails. Recovery never retries that failed request.

Verified through the actual Flask start/run workload and reset replay, with
independent interval and head-movement arithmetic:

| Device | Submitted | Completed | Failed | Busy | Idle | Unavailable | Head movement | Queue area |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| disk0 | 5 | 5 | 0 | 316 | 3 | 0 | 306 | 101 |
| printer0 | 4 | 3 | 1 | 10 | 308 | 1 | 0 | 0 |
| keyboard0 | 3 | 3 | 0 | 3 | 316 | 0 | 0 | 0 |

Final time is 319. Completion/blocked times: P1 319/315, P2 47/43, P3 10/6.
CPU execution totals 12 units. Twelve terminal notifications are delivered once:
eleven COMPLETED, one FAILED, and none CANCELLED.

## Device intervals and failure accounting

Disk path: 50 → 60 → 82 → endpoint 99 → 20 → endpoint 0 → 70 → endpoint 99 → 40.
Distances: 10 + 22 + 17 + 79 + 20 + 70 + 29 + 59 = 306 cylinders.

| Disk operation | Interval |
|---|---|
| Seek 50 → 60; service | 0–10; 10–12 |
| Seek 60 → 82; service | 12–34; 34–36 |
| SCAN endpoint 82 → 99 | 36–53 |
| Seek 99 → 20; service | 53–132; 132–134 |
| SCAN endpoint 20 → 0 | 135–155 |
| Seek 0 → 70; service | 155–225; 225–227 |
| SCAN endpoint 70 → 99 | 228–257 |
| Seek 99 → 40; service | 257–316; 316–318 |

Endpoint travel is 17 + 20 + 29 = 66 units; request seek is 240 units;
service is 5 × 2 = 10 units. Busy is 306 + 10 = 316. Idle intervals are
134–135, 227–228, and 318–319. Queue waits are 0, 12, 40, 20, and 29:
area 101 and mean wait 20.2. P1's cylinder-20 request submits at 13, activates at
53, starts service at 132, and finishes at 134 (turnaround 121).

The first P3 printer request submits/activates at 0 and fails at 1 during service.
Only its elapsed service interval 0–1 is charged. The original completion callback
at 3 becomes stale. The printer is unavailable during 1–2. Recovery at 2 restores
IDLE without retrying the failed request. P3's later printer request submits,
activates, and begins service at 6; it completes successfully at 9.
Other printer service intervals are 37–40 and 41–44. Busy is 1 + 3 + 3 + 3 = 10.
Keyboard intervals are 2–3, 4–5, and 45–46, totaling 3 units. Peripheral queue wait
is zero. P3's I/O blocking is 1 + 1 + 1 + 3 = 6 units.

Per-device utilization is busy / 319 × 100 percent, throughput is completed / 319,
and mean queue length is queue area / 319. Aggregate successful throughput is
11 / 319. Mean utilization is (316 + 10 + 3) / (3 × 319) × 100 percent.

## Configuration, history, and replay

`device_scheduled_events` preserves the two configured controls;
`device_controls_pending` decreases from 2 to 0. Existing `device_events` remains
observed history, including failure at 1 and FAILED → IDLE at 2. Timelines include
the aborted printer operation and lifecycle markers. Exported JSON contains both
configuration and observed history, without private callback tokens/generations.

Use **Load device demonstration** in the Device workspace and Run in Process
Manager. Reset and Run replays the same controls and outcomes. The fixture omits
Security: imports retain the current editor policy. Use disabled Security or grant
`device:read`, `device:write`, and `device:print` to the three process identities.
An enabled policy authorizes each of the 12 submissions once; lifecycle controls
introduce no additional authorization decisions. Audit history survives reset.

Reproduce the numeric expectations and exact reset replay with:

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest tests/test_device_api.py::test_demo_expected_values_and_independent_interval_audit tests/test_device_api.py::test_scheduled_controls_validation_is_passive_and_step_replays -q -p no:cacheprovider
```
