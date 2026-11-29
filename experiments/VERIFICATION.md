# Phase 5 verification record

Simulator source and Phase 4 checkpoint:
`1435cb4ad5bc430a72119979c9ee9389e842f8b8`.
Branch: `feat/device-network-experiments`. No simulator source changes.
All commands ran from the repository root. Bytecode and pytest caching were
disabled. Chromium runs required permission to launch macOS browser processes.
Full runs used the established idle-sleep inhibitor; no timeouts were changed.

## Executed commands

```bash
PYTHONDONTWRITEBYTECODE=1 /private/tmp/csc301-experiment-env/bin/python experiments/run_experiments.py --figures
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python experiments/run_experiments.py --verify
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest tests/test_policy_experiments.py -q -p no:cacheprovider
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest tests/test_device_*.py tests/test_network_*.py -q -p no:cacheprovider
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest tests/test_device_integration.py -q -p no:cacheprovider -k 'results_leave_external or results_polling_preserves or passive_results or explicit_device_update or polling_with_simultaneous or reset_discards_pending'
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest tests/test_security_manager.py tests/test_security_integration.py tests/test_security_api.py tests/test_network_api.py -q -p no:cacheprovider
caffeinate -i env PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest tests/ -q -p no:cacheprovider
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest test_parallel.py -q -p no:cacheprovider
node --check dashboard/device-results.js
node --check dashboard/network-results.js
git diff --check
```

AST parsing checked both experiment Python modules and the new test module
without generating bytecode. All generated/new text files were separately
checked for trailing whitespace because ordinary git diff omits untracked files.
All thirteen PNGs were opened and visually reviewed. Automated checks verify PNG
300-DPI metadata, SVG parsing, plot source numbers, CSV reconstruction, raw/replay
identity, strict JSON and generated artifact hashes.

## Results

| Check | Passed | Xfailed | Subtests | Notes |
| --- | ---: | ---: | ---: | --- |
| Experiment tests | 32 | 0 | 0 | Includes fresh ten-case execution and reset replay |
| Device and Network | 1,174 | 0 | 154 | Includes Chromium, lifecycle, head history, accounting |
| DM-A07 subset | 13 | 0 | 0 | 82 unrelated integration cases deselected |
| Security and API subset | 206 | 0 | 0 | Includes shared-offset six-manager API integration |
| Parallel | 24 | 0 | 0 | Existing suite unchanged |
| Final full regression | 1,687 | 4 | 154 | Finished 32-test inventory; Chromium included |
| Initial full regression | 1,682 | 4 | 154 | Collected the initial 27 experiment tests |

The initial experiment-test development pass had nine assertion errors in the
new tests (an engine `current_time` key and the one-argument plotting decoder).
Those assertions were corrected to the actual public schemas. No simulator
change or weakened invariant was needed. The final 32-test focused run passes.
Five final metric/replay tests were added after the first full suite collected,
so a second full run verified the finished test inventory: 1,687 passed,
4 xfailed and 154 subtests passed in 259.62 seconds. There were no unexpected
failures or skips in the successful final runs. The initial full run took
259.06 seconds. Repository verification used Python 3.13.15 and pytest 9.2.0.
The full-suite increase from the Phase 4 baseline is exactly 32 new tests.

Existing expected failures are the equivalent File-request-offset alias issue
and three historical File-command aliases (mkfile, cat, rm). None was modified
or reclassified. Deterministic generation stores twenty study executions;
additional development/test invocations replay those same cases, not independent
statistical samples. Only the study's initial/reset pairs are analyzed.
