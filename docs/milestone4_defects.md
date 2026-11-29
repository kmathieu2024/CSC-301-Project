# Milestone 4 unresolved defects and verification status (#51)

Reviewed baseline: `95e82faddf535d63d08f15e693d050c257558f56`.
Issue #50 exercised Process scheduling, Memory replacement and fault handling,
File operations and permissions, Security authorization and audit history,
Device scheduling and recovery, and Network routing, queuing and recovery.
The six-manager fixture also passed its timing and authorization checks.

| Item | Component and owner | Evidence, impact and status |
| --- | --- | --- |
| M3-F01 | File, Quintin Ampofo | Run `python -m pytest -v -rx tests/test_file_manager.py -k "required_mkfile or required_cat or required_rm"`. All three strict historical expectations returned XFAIL. Current documented commands are CREATE, READ and DELETE. Scripts relying on the aliases require updates. Keep the historical results visible and confirm with the team if a rubric or compatibility requirement still calls for alias support. |
| DM-A07 | Device and Simulation Engine | Resolved by passive `results()` and explicit `apply_device_update()` delivery. Regression tests reproduce external failure/cancellation, verify unchanged execution state across repeated reads, and prove exactly-once wakeups at the explicit boundary. The reviewed baseline exhibited the defect; the current correction removes it. |
| Equivalent File request offsets | Flask workload validation and File, owner confirmation pending from Kyla Jones-Atkinson and Quintin Ampofo | Reproduced as a strict XFAIL on the baseline and in a focused retest. A request can be silently lost when imported offsets normalize to the same integer. |
| Intermittent Memory export test timeout | Dashboard and Chromium test, owner confirmation pending | One full regression timed out at simulation time 3 while waiting five seconds for Completed in `test_memory_log_preserves_same_timestamp_order`. An earlier full run and a focused rerun passed. The cause remains unverified. The timed-out assertion checked completion before comparing export event order. |

## Reproduce the File request offset defect

Run `python -m pytest -v -rx tests/test_api_inputs.py -k equivalent_request_offsets`.
For File requests, the fixture sends two different commands at offsets
`"0"` and `"00"` to `POST /api/start`. Expected HTTP 400 and no new engine. The API returned HTTP 200
and retained only the second request at offset zero. The matching Memory case rejected equivalent offsets.

## DM-A07 resolution and regression verification

The historical reproduction used a burst-2 process with a Device request at offset
zero and a 10-unit service time. After two steps, advance to time 2 and fail the
device. Previously, `engine.results()` changed WAITING to READY and charged two
units of blocked time.

Now repeated result reads preserve WAITING, zero charged blocked time, callback
queues, notification cursors, scheduler state, manager counters, and event history.
Call `engine.apply_device_update()` at that same timestamp to deliver the failure:
the process becomes READY and receives two blocked-time units exactly once.
Cancellation uses the same boundary. Execution and `check_arrivals()` also deliver
pending notifications; callers must not use result reads as execution controls.

Run the focused regressions with:

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest tests/test_device_integration.py -q -p no:cacheprovider
```

`test_results_leave_external_device_notifications_pending` covers the original
failure and cancellation reproductions. Polling/replay tests cover FCFS, RR, SRTF,
seek/service boundaries, queued and concurrent requests. Additional tests cover
simultaneous Network completion, reset/stale callbacks, and failed explicit updates.

The defect list draws on #50's baseline and regression evidence. Both
change sets are independently based on the same revision. Read #50 first
for the detailed assertion evidence. The documentation can merge independently.
