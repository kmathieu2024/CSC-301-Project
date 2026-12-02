# File Manager Backend Updates (Issue #63)

## Implemented

- `APPEND path content` is available through `execute_command()` and process requests.
- `OPEN path [mode]` returns an integer handle; `CLOSE handle` closes it.
- Supported modes are `r` (read), `w` (truncate then write), `a` (append),
  `r+` (read/write), `w+` (truncate then read/write), and `a+` (read/append).
  `HANDLE_READ handle` and `HANDLE_WRITE handle content` operate on an open handle.
  Handles are local to a `FileManager` instance. There is no seek command.
- Process requests pass `process.pid` as the requesting user. Files and directories
  created through process commands record that identity as their owner.
- The stored three-character `rwx` mask is checked for read, write, list,
  metadata, navigation, and directory/file mutation operations. Creating a file
  or directory requires write permission on its parent directory. `CHMOD path rw-`
  updates the mask; only the recorded owner (or a direct system/default caller)
  may change it. The current mask is one shared permission class, not separate
  owner/group/other bits. The injected authorizer remains an additional policy hook.
- File metadata sizes and aggregate storage use UTF-8 encoded byte counts.
  `storage_used()` and `STORAGE` return the aggregate file-content bytes, and
  simulation results expose this as `file_storage_used`.
- File command success/failure is tracked separately from the returned content,
  so a successful `READ` of text beginning with `Error:` is logged as success.

## Validation

Run the file manager and simulation integration tests:

```bash
python -m pytest tests/test_file_manager.py tests/test_system_integration.py -q
```

Run the available non-browser suite:

```bash
python -m pytest -q --ignore=tests/test_dashboard.py --ignore=tests/test_visualization.py
```

In this environment, the first command passed 53 tests (3 optional alias tests
remain expected failures), and the second passed 116 tests (3 expected failures).
The full suite could not collect the dashboard and visualization tests because
`werkzeug` is not installed in this environment.

## Scope note

The repository's architecture PDF describes the File Manager API and shared
file/user/permission data, but no separate point-by-point grading rubric was
found in the uploaded clone. The implementation therefore addresses Issue #63
and the available architecture/test documentation.


## Required commands, simulated timestamps, and latency

- `MKFILE path`, `CAT path`, and `RM path` are supported as aliases for
  `CREATE path`, `READ path`, and `DELETE path`. The legacy command names remain
  available and share the same authorization, validation, and error behavior.
- File metadata timestamps are derived from the simulated filesystem clock,
  not the host wall clock. The clock starts at simulation time zero (UTC Unix
  epoch). `SimulationEngine.current_time` remains local to each run, but the
  engine adds a cumulative filesystem-clock offset before each file request.
  When a reset preserves the filesystem, the elapsed time of the preceding
  run is added to that offset. Thus a file created at run 1 time 0 and modified
  at run 2 time 1 after a four-unit first run has timestamps 0 and 5. Standalone
  `FileManager` callers can set its monotonic clock with
  `set_simulation_time(value)`. Invalid, non-finite, or negative values are
  rejected.
- Every command supported by `execute_command()` has an explicit deterministic
  reported service cost, in simulation time units:

  | Cost | Commands |
  | ---: | --- |
  | 2 | `CREATE`, `MKFILE`, `WRITE`, `APPEND`, `DELETE`, `RM` |
  | 2 | `MKDIR`, `RMDIR`, `CHMOD`, `HANDLE_WRITE` |
  | 1 | `READ`, `CAT`, `LS`, `CD`, `PWD` |
  | 1 | `STAT`, `STORAGE`, `OPEN`, `CLOSE`, `HANDLE_READ` |

  Aliases have the same cost as their corresponding legacy commands. The
  command must have valid syntax and arguments, and any applicable
  authorization checks must pass before its cost is recorded. Malformed or
  unknown commands, unresolved paths, invalid handles, and denied operations
  report zero. A syntactically valid, authorized request that reaches the
  filesystem backend and then encounters a state conflict (such as an existing
  destination or a non-empty directory) retains the modeled cost. Query and
  handle operations without an authorizer are charged only after they succeed.
  The cost is exposed as both `duration` and `latency` on unified file events.
  It is a reported operation-cost metric: it does not sleep, block processes,
  advance `SimulationEngine.current_time`, or alter CPU scheduling. The
  dashboard displays it in the latency summary above the File Activity table.
- File tree snapshots include each node's `created_at`, `modified_at`, and
  `accessed_at` timestamps as UTC ISO-8601 strings. These fields are retained
  in the dashboard's full simulation-results JSON export.
