# CSC-301-Project

## Project Overview
This project is a Python-based operating system simulator
developed by a six-member team.

The simulator models several operating system components,
including process management, memory management, file systems,
role-based security, device management, deterministic networking, and parallel
computing.

The project uses a Python simulation backend, Flask API,
and an interactive HTML, CSS, and JavaScript dashboard to
demonstrate operating system concepts, resource management,
and system performance.

The simulator supports deterministic process scheduling,
memory page replacement, file system operations, and
event-based integration between managers.

## Team Member Names and Roles
**Kyla Jones-Atkinson** - Project Lead and Integration <br>
**Kimberly Mathieu** - Memory and Process Engineer <br>
**Quintin Ampofo** - File and Security Engineer <br>
**Danae Ludy** - Device and Network Engineer <br>
**Jonali Gaylor** - Dashboard and Visualization Engineer <br>
**Eden Hudson** - Quality and Documentation Engineer <br>

## Project Structure
- src/: Simulator source code
  - core/: Process models and discrete-event simulation engine
  - managers/: Operating system manager implementations
    - process/: CPU scheduling algorithms
    - memory/: Memory management and page replacement
    - file/: File system operations
    - security/: Role-based access control, authorization, alerts, and audit log
    - device/: Device models, scheduling, execution, and metrics
    - network/: Network topology, routing, packet execution, failures, and metrics
  - parallel/: Multicore simulation and synchronization demonstrations
- dashboard/: HTML, CSS, and JavaScript user interface
- app.py: Flask application and simulation API
- tests/: Automated unit, integration, and dashboard tests
- test_parallel*.py: Parallel computing and integration tests
- test_data/: Sample inputs, traces, and expected results
- docs/: Project documentation and development guidelines
- .github/workflows/: Automated testing workflow

## Requirements
- Python 3.11 or newer
- pip
- Flask
- pytest
- pytest-playwright (for browser-based tests)
- Chromium (for Playwright browser tests)

## Installation

1. Clone the repository.
2. Open the project in VS Code.
3. Install dependencies:

   ```bash
   python -m pip install -r requirements.txt
   ```
   
4. To install development and browser-testing dependencies:

   ```bash
   python -m pip install -r requirements-dev.txt
   python -m playwright install chromium
   ```

## Running Tests

Run the main test suite:

```bash
python -m pytest tests/ -v
```

Run the parallel computing tests:

```bash
python -m pytest test_parallel*.py -v
```

Run all tests:

```bash
python -m pytest -q
```

GitHub Actions starts Flask and uses Chromium to run the simulator and
parallel computing suites together:

```bash
python -m pytest tests/ test_parallel*.py -v
```

### Manager-specific test commands

Run these commands separately to verify each manager. Process includes
the scheduling engine's timing and blocking checks. Memory includes both
direct manager and engine tests.

```sh
# Process
python -m pytest -v tests/test_fcfs_baseline.py tests/test_fcfs_pid_tie.py tests/test_sjf_baseline.py tests/test_sjf_pid_tie.py tests/test_srtf_baseline.py tests/test_srtf_ties.py tests/test_rr_baseline.py tests/test_rr_pid_arrivals.py tests/test_priority_baseline.py tests/test_priority_pid_tie.py tests/test_priority_aging.py tests/test_priority_minimum.py tests/test_blocking.py

# Memory
python -m pytest -v tests/test_memory_integration.py

# File
python -m pytest -v tests/test_file_manager.py

# Security
python -m pytest -v tests/test_security_manager.py

# Device
python -m pytest -v tests/test_device_manager.py tests/test_device_models.py tests/test_device_scheduler.py tests/test_device_validation.py

# Network
python -m pytest -v tests/test_network_manager.py tests/test_network_models.py tests/test_network_routing.py tests/test_network_scheduler.py tests/test_network_validation.py
```

The previously unsupported File Manager command aliases
are now implemented and covered by regression tests. See the
[Milestone 4 defect list](docs/milestone4_defects.md) and
[final-month experiment plan](docs/milestone4_experiment_plan.md).

Device and Network policy comparisons are available in the
[experiment results](experiments/RESULTS.md), with exact workloads, raw results,
reset-replay verification, CSV datasets and report-ready PNG/SVG figures. See
[reproduction instructions](experiments/README.md). These deterministic
comparisons do not include teammates' Memory experiments or imply a universally
best policy.

## Development Workflow
1. Create a branch for your assigned task.
2. Make and test your changes.
3. Commit and push your branch.
4. Open a pull request.
5. Request a teammate's review before merging.

See docs/git_workflow.md for details.

## Current Status

**Milestone 1 - Completed**
- Established the repository structure and development workflow.
- Developed the system architecture and manager interfaces.
- Created the requirements traceability matrix and risk register.
- Implemented the initial interactive dashboard prototype.
- Established baseline scenarios and testing documentation.

**Milestone 2 - Completed**
- Implemented the discrete-event simulation engine.
- Implemented FCFS, SJF, SRTF, Round Robin, and Priority
  scheduling with aging.
- Added configurable quantum and context-switch overhead.
- Implemented deterministic process arrival and scheduling behavior.
- Added process state transitions, including blocking and unblocking.
- Implemented the CPU Gantt chart and process metrics table.
- Added simulation controls, event logging, and JSON results export.
- Expanded automated scheduling and simulation tests.

**Milestone 3 - Completed**
- Implemented FIFO and LRU memory page replacement.
- Added configurable memory frames, page size, and fault latency.
- Integrated page faults with process blocking and unblocking.
- Implemented the in-memory File Manager and file operations.
- Added file metadata, ownership, permissions, and storage tracking.
- Integrated Process, Memory, and File Manager events.
- Added memory statistics, frame visualization, and file tree
  displays to the dashboard.
- Implemented an initial 1-, 2-, and 4-core parallel simulator.
- Added race-condition and deadlock demonstrations.
- Expanded automated manager and integration tests.
- Completed dashboard input controls, manager comparisons,
  and visualization improvements.

**Milestone 4 - In Progress**
- Implemented the Device Manager, simulation engine integration,
  Flask workload parsing, and dashboard configuration/results.
- Added deterministic device workloads, expected results,
  and independent manager, integration, API, and browser tests.
- Implemented the Security Manager with users, roles, permissions, deny-by-default
  authorization, security alerts, and append-only audit logging.
- Exposed security events and audit records through simulation results and the
  Security Manager dashboard workspace.
- Implemented the Network Manager, deterministic routing and packet scheduling,
  simulation/Security integration, JSON inputs, and dashboard topology/results.
- Added an integrated workload that exercises all six managers through the simulation engine.
- Completed the remaining dashboard workspaces.
- Expanded independent manager and system integration testing.
- Implemented advanced shared-clock parallel scheduling
  and integration across all six managers.
- Added Scenario Builder, Testing Center, and Results workspaces.
- Added a final parallel acceptance scenario.
- Finalize performance experiments, documentation,
  and project demonstration.

### Running the Simulation Dashboard

1. Install dependencies as shown under Installation, then run `python app.py`
   from the repository root.
2. Open [the local dashboard](http://127.0.0.1:5000/). Use the navigation
   buttons to open Process Manager (scheduling and CPU results), Memory
   Manager (references and frames), File Manager (operations and tree),
   Security Manager (policy and audit history), Device Manager (queues and
   timelines), Network Manager (topology and packet results),
   Parallel Computing, Scenario Builder, Testing Center,
   and Results.
3. In Process Manager, use Run, Pause, Step, or Reset. Select
   **Download results (JSON)** after results appear to save the simulation
   snapshot as `simulation-results.json`. Partial snapshots can also be
   exported. Averages are final once the simulation completes.

#### Reproduce the six-manager integration scenario

1. Start Flask and open **Scenario Builder**. Select **Load Scenario** on
   **Six-manager integration**, then **Open Simulation Controls**.
   The library uses [six_manager_integration.json](test_data/milestone4/six_manager_integration.json).
2. Select **Run**, wait for completion, and download the results.
3. Check `current_time` for 6.0 and process P's `blocked_time` for 5.0.
   The shared `events` should contain all six manager names. The
   `security_events` should record allowed File, Device, and Network requests.
   See the [fixture's expected results](test_data/expected_results/six_manager_integration_expected.md).

### Memory simulation

Pass a `MemoryManager` to `SimulationEngine` and provide each process with a
`memory_references` dictionary mapping elapsed CPU time to virtual addresses:

```python
from src.core.process import Process
from src.core.simulation import SimulationEngine
from src.managers.memory import MemoryManager

process = Process("P1", 0, 5, memory_references={0: 0, 1: 8, 3: 0})
memory = MemoryManager(frame_count=3, page_size=4, algorithm="lru", fault_latency=2)
results = SimulationEngine([process], memory_manager=memory).run()
print(results["memory_metrics"])
```

Addresses are split into pages and offsets using `page_size`. Frames are shared
across processes; FIFO and LRU select victims globally. A fault with latency
blocks the requesting process while other ready processes can run.
Memory is released when a process terminates. Memory events include the
translation and any evicted `(pid, page)` pair. `memory.frames`,
`memory.page_tables`, and `memory.metrics()` expose current state; reset clears
memory and counters. Simulation reset also resets its memory manager.

`memory.metrics()` returns `average_access_time` in simulation units. It assumes
a base hit access time of 1 unit and adds the configured `fault_latency` to each
fault, averaged over all references. It is `None` until at least one reference
has executed. Simulation results also include `memory_occupancy_history`, with
timestamped frame snapshots for initial occupancy, allocations, replacements,
and process releases; the dashboard displays these snapshots as a table.

#### Memory Manager Status

The Memory Manager currently supports FIFO and LRU page
replacement, configurable page sizes and frame counts,
virtual-to-physical address translation, and page-fault
latency.

Memory references are integrated with process execution.
Page faults with nonzero latency cause a process to enter
the WAITING state until its unblock event occurs.

The manager tracks page references, hits, faults,
evictions, fault rates, and occupied frames.

The dashboard displays memory statistics and physical
frame allocation. Additional memory input controls and
visualizations are available in the Memory Manager workspace.

Optimal page replacement is not implemented on the
current main branch. A separate implementation was
proposed in PR #65 but was closed without merging.

#### Memory Manager inputs

In Memory Manager, enable memory simulation and choose FIFO/LRU, frame count,
page size in bytes, and page-fault latency in simulation time units. Select an
existing PID to add references; use Edit or Remove on a reference row.
CPU offsets count time already executed by that process, **not global time**.
Addresses are virtual byte addresses; page number is `floor(address / page_size)`.
Offsets must be integers from zero through `burst_time - 1`; addresses must be
nonnegative integers. Numeric integers must fit JavaScript's safe integer range.
Latency may be fractional but must be finite and nonnegative.

Upload a JSON file from Process Manager, for example:

```json
{
  "algorithm": "FCFS",
  "configuration": {"context_switch_cost": 0},
  "memory": {
    "enabled": true,
    "frame_count": 3,
    "page_size": 4,
    "algorithm": "fifo",
    "fault_latency": 0
  },
  "processes": [
    {
      "pid": "P1",
      "arrival_time": 0,
      "burst_time": 4,
      "priority": 1,
      "memory_references": {"0": 8, "2": 9},
      "file_requests": {"1": "mkdir /example"}
    }
  ]
}
```

When `memory` or its optional settings are absent, both dashboard and API use
memory enabled, 3 frames, 4-byte pages, FIFO (`fifo`), and zero fault latency.
Missing `memory_references` means no references; missing priority means 1.
Older process files remain supported. Missing scheduling configuration retains
current dashboard scheduling controls. Imported configuration values update those
controls when supplied. Process fields, including `file_requests`, are preserved.

Reference maps belong inside their process, use canonical decimal keys (`"0"`,
`"1"`, etc.), and cannot contain duplicate keys or offset aliases such as `"01"`.
The complete import is validated before replacing inputs. Disabling memory keeps
references visible, but Run/Step are blocked until memory is enabled again or all
references are explicitly removed. Disabled memory configuration fields retain
their displayed values for re-enabling.

Accepted input changes clear previous results and disable export. Run or Step
starts a fresh simulation. Rejected edits and imports preserve existing inputs
and results. Workload editing is disabled while a simulation is running.

#### Memory Manager results

Frame cards show the current frame number, owning PID, resident page, or empty
state. **Resident Page Mappings** lists each resident `(PID, page number)` and
its physical frame. Identically numbered pages in different processes stay
separate. Termination releases frames and removes those resident mappings;
release is not an eviction.

**Memory Reference History** retains executed events after release: timestamp,
PID, virtual byte address, page number, frame number, physical byte address,
hit/fault, evicted PID/page, and modeled fault latency. History follows event
order, including events with the same timestamp. Only executed references appear.
Hit and fault rates are percentages; zero references show 0%.
**Cumulative modeled page-fault latency** sums the modeled latency of faults in
simulation time units. This differs from the configured latency per fault and
from elapsed simulation delay or total/average memory access time.

**Process State Transitions** shows timestamped old/new states, event type, and
recorded action. WAITING means blocked and does not necessarily indicate a page
fault. Actions are displayed as recorded, without inferring a blocking cause.

Displays update from simulation snapshots during Run, Step, and Reset, rather
than at every simulated time unit. FCFS can execute several references inside one
Step, while RR separates dispatch and CPU-slice snapshots. Reset clears memory
counters, resident mappings, and activity histories while preserving the file
system. Empty states distinguish disabled memory, no executed references, and
no resident pages.

For a quick check, select RR with quantum 1, FIFO, 2 frames, page size 4, fault
latency 0. Add P1 (arrival 0, burst 6) with references `0:1`, `1:5`, `2:2`, `3:9`,
`4:6` (offset: virtual address). After eight Steps, page 2 occupies frame 0 and
page 1 occupies frame 1. Run to finish: 5 references, 3 faults, 2 hits, 1 eviction, 
40% hit rate, 60% fault rate, cumulative latency 0, and empty frames with history retained.

#### FIFO vs. LRU comparison

In Memory Manager, enter virtual byte addresses separated by commas or whitespace,
set the frame count and page size in bytes, then select **Compare FIFO and LRU**.
Each policy starts with empty frames and receives the same trace. The table shows
references, hits, faults, evictions, and fault rate. The API returns fault rate as
a fraction from 0 to 1; the dashboard displays a percentage.

For `0, 4, 0, 8, 0`, 2 frames, and 4-byte pages, FIFO produces 1 hit, 4 faults,
2 evictions, and an 80% fault rate; LRU produces 2 hits, 3 faults, 1 eviction,
and a 60% fault rate. Both process 5 references. Comparison inputs and results
are separate from the active simulation and its exports. Comparing does not
start, advance, or reset that simulation. Editing comparison inputs clears the
previous comparison table.

### Simulating a blocked process

`blocking_requests` maps elapsed CPU time to a positive blocking duration. For
example, `Process("P1", 0, 3, blocking_requests={1: 3})` runs for one CPU
time unit, waits for three simulated time units, then becomes ready again.
Other ready processes can run during that wait. Blocked time is reported
separately from time waiting in the ready queue. Reset clears the results so
the same requests can be simulated again. Page faults with nonzero latency use
the same waiting and ready transitions.

Workload JSON can also include `"blocking_requests": {"1": 3}` inside a
process. Keys are canonical nonnegative integer CPU offsets less than the
process burst time; durations must be finite positive numbers. The dashboard
preserves these requests when importing a workload and passes them to the API.

Simulation results include a `dispatch_count` and `preemption_count` for each
process. Dispatches count each time a process starts or resumes execution;
preemptions count times it is returned to the ready queue before completion,
such as an expired Round Robin quantum. Blocking is tracked separately.
`context_switch_overhead` is the total time spent in context switches.

A page loaded for a fault with nonzero latency is temporarily protected from
FIFO or LRU eviction until the requesting process resumes and uses it. If all
frames are protected, another process requesting a missing page waits for a
frame instead of replacing one. When protection ends, a waiting process is
made ready to retry. Time spent waiting for a frame counts as blocked time;
the page fault is counted when a frame can be assigned. This prevents the
simulator from repeatedly replacing pages before their owners can use them.
This is a simplified simulation of memory pressure, not a complete model of
an operating system's page reclaim or disk I/O.

### File system simulation

The file system is implemented by `FileManager` in
`src/managers/file/__init__.py`. It provides a hierarchical, in-memory file
system for creating and managing files and directories. Its contents are held
in memory and are reset when a new `FileManager` instance is created.

#### Features

- Create files with optional initial text content.
- Read, replace, append to, and delete files.
- Create and remove directories; directories must be empty before removal.
- List directory contents and change the current working directory.
- Retrieve file and directory metadata, including creation, modification, and
  access timestamps, owner, size (UTF-8 bytes), and permissions.
- Open and close files using integer handles and explicit read/write/append modes.
- Report aggregate file-content storage with `storage_used()` or `STORAGE`.
- Enforce the stored three-character `rwx` mask; the mask is a simple shared
  permission class applied to requests, while `owner` records the creator identity.
  Creating a file or directory also requires write permission on its parent directory.
- Maintain a separate current working directory for each process while sharing
  the same file and directory tree. Pass a `process_id` to use a process-specific
  working directory. Omitting it uses the default context for compatibility.
- Delegate authorization checks to an injected authorizer. The default
  `AllowAllAuthorizer` permits all operations.

#### Python usage

```python
from src.managers.file import FileManager

file_system = FileManager()

# Create a directory and a file.
file_system.make_directory("/home")
file_system.make_directory("/home/P1")
file_system.create_file("/home/P1/notes.txt", "Initial notes")

# Give process P1 its own current working directory.
file_system.change_directory("/home/P1", process_id="P1")

# Relative paths are resolved from P1's working directory.
print(file_system.present_working_directory(process_id="P1"))
print(file_system.read_file("notes.txt", process_id="P1"))

# Append content and inspect the directory.
file_system.write_file(
    "notes.txt", "\\nMore notes", append=True, process_id="P1"
)
print(file_system.list_directory(".", process_id="P1"))
```

#### File system methods

| Method | Description |
| --- | --- |
| `create_file(path, content="")` | Create a file, optionally with initial content. |
| `read_file(path)` | Return a file's text content. |
| `write_file(path, content, append=False)` | Replace content or append when `append=True`. |
| `delete_file(path)` | Delete a file. |
| `make_directory(path)` | Create one directory; its parent must already exist. |
| `remove_directory(path)` | Remove an empty directory. The root directory and directories used as a process's current directory (or their ancestors) are protected. |
| `list_directory(path=".")` | Return sorted entry names in a directory. |
| `change_directory(path)` | Change the selected process's current working directory. |
| `present_working_directory()` | Return the selected process's absolute working directory. |
| `get_metadata(path)` | Return a `FileMetadata` snapshot for a file or directory. |
| `execute_command(command)` | Execute a supported command string and return its result or a user-friendly error message. |

The methods that access paths accept an optional keyword-only `process_id`.
Use the same ID for successive operations by the same simulated process so
relative paths and `CD`/`PWD` behave consistently. Absolute paths beginning
with `/` are resolved from the file system root.

#### Command interface

`execute_command()` supports these commands:

| Command | Example | Purpose |
| --- | --- | --- |
| `CREATE` | `CREATE notes.txt` | Create an empty file. |
| `MKFILE` | `MKFILE notes.txt` | Alias for CREATE. |
| `WRITE` | `WRITE notes.txt "Hello world"` | Replace a file's content. |
| `READ` | `READ notes.txt` | Display file content. |
| `CAT` | `CAT notes.txt` | Alias for READ. |
| `DELETE` | `DELETE notes.txt` | Delete a file. |
| `RM` | `RM notes.txt` | Alias for DELETE. |
| `MKDIR` | `MKDIR documents` | Create a directory. |
| `RMDIR` | `RMDIR documents` | Remove an empty directory. |
| `LS` | `LS` or `LS /home` | List directory entries. |
| `CD` | `CD /home/P1` | Change the working directory. |
| `PWD` | `PWD` | Display the working directory. |
| `STAT` | `STAT notes.txt` | Return file or directory metadata. |
| `APPEND` | `APPEND notes.txt " more"` | Append text to a file. |
| `OPEN` | `OPEN notes.txt r` | Open a file and return a handle. Modes: `r`, `w`, `a`, `r+`, `w+`, `a+`. |
| `CLOSE` | `CLOSE 1` | Close an open handle. |
| `HANDLE_READ` | `HANDLE_READ 1` | Read through an open handle. |
| `HANDLE_WRITE` | `HANDLE_WRITE 1 "more"` | Write through an open handle. |
| `CHMOD` | `CHMOD notes.txt rw-` | Set the three-character permission mask. |
| `STORAGE` | `STORAGE` | Return aggregate UTF-8 bytes used by all files. |

Pass the process ID separately when executing a command:

```python
file_system.execute_command("CD /home/P1", process_id="P1")
print(file_system.execute_command("PWD", process_id="P1"))
```

Direct method calls raise file-system exceptions derived from `FileSystemError`,
including `FileNotFoundError`, `FileAlreadyExistsError`, `NotADirectoryError`,
`IsADirectoryError`, `DirectoryNotEmptyError`, and `AuthorizationError`.
`execute_command()` catches supported operation and input errors and returns
user-friendly error strings.

#### Authorization

A custom authorizer can be supplied when creating a `FileManager`. It must
implement `authorize(user, action, path)` and return `True` to allow the
operation or `False` to reject it. Operations accept an optional `user`
argument, which is passed to the authorizer.

```python
from src.managers.file import FileManager

class ReadOnlyAuthorizer:
    def authorize(self, user, action, path):
        return action in {"read", "list", "metadata"}

file_system = FileManager(authorizer=ReadOnlyAuthorizer())
```

The built-in `AllowAllAuthorizer` is intended as the default policy for
standalone use; it does not enforce access restrictions.

#### File Manager Updates

The File Manager backend has been expanded to support
additional operations and validation requirements.

Recent improvements include:

- APPEND support for existing files.
- OPEN and CLOSE operations with file handles.
- HANDLE_READ and HANDLE_WRITE operations.
- Read, write, append, and read/write file modes.
- Process-specific working directories.
- File ownership associated with requesting processes.
- Three-character permission masks (rwx).
- CHMOD operations for updating permissions.
- File metadata and storage usage tracking.
- UTF-8 byte-based file size calculations.
- Improved command error handling and event logging.

The File Manager is integrated with the Simulation Engine,
allowing file requests to be executed at specified CPU-time
offsets and recorded in the shared event history.

File operations report deterministic command latency in
simulation units: 2 units for mutating operations and
1 unit for lookup, read, navigation, and handle-management
operations. These reported costs do not independently advance
the simulation clock or block the requesting process.

The following command aliases are supported:
- MKFILE (CREATE)
- CAT (READ)
- RM (DELETE)

These aliases retain the behavior and reported latency of
their corresponding commands and are covered by regression tests.

See `docs/file_manager_issue63.md` for additional details.

#### File Manager requests

In File Manager, select an existing PID and enter a CPU-execution offset and a
command. The offset counts CPU time already executed by that process, not global
simulation time, and must be an integer from 0 through `burst_time - 1`. Each
process can have one command per offset. Use Edit, Save Request, Cancel Edit, or
Remove in the request table. Commands, including quoted text and spaces, are
preserved; command syntax and operation errors are reported when executed.

Supported commands are `CREATE`, `WRITE`, `APPEND`, `READ`, `DELETE`, `MKDIR`,
`RMDIR`, `LS`, `CD`, `PWD`, `STAT`, `OPEN`, `CLOSE`, `HANDLE_READ`, `HANDLE_WRITE`,
`CHMOD`, and `STORAGE`. For example, upload this workload in Process Manager:

```json
{
  "algorithm": "FCFS",
  "processes": [{
    "pid": "P1", "arrival_time": 0, "burst_time": 4,
    "file_requests": {
      "0": "MKDIR /docs",
      "1": "CREATE /docs/notes.txt",
      "2": "WRITE /docs/notes.txt \"Hello OS\"",
      "3": "READ /docs/notes.txt"
    }
  }]
}
```

Run produces `/docs/notes.txt` containing `Hello OS`. The activity log shows four
successful operations at times 0, 1, 2, and 3; READ returns `Hello OS`, while the
other operations show No output. The tree and activity log use actual simulation
results, and directory expansion is retained across snapshot updates.

Processes share one file tree but have separate working directories, initially
`/`. `CD /docs` changes only the requesting process's working directory; absolute
paths let another process access the same files. Requests without a `file_requests`
map default to none. Invalid imports and edits leave valid inputs and results intact.

`APPEND /docs/notes.txt " more text"` adds content to an existing file.
`OPEN /docs/notes.txt r` returns a handle in the activity log; use that number in
`HANDLE_READ`, `HANDLE_WRITE`, and `CLOSE` requests. Modes are `r`, `w`, `a`,
`r+`, `w+`, and `a+`; modes starting with `w` truncate existing content. Create
the file before opening it. Handle numbers belong to the current simulation;
requests use literal numbers, without automatic substitution of OPEN results.
Reset preserves handle state as well as files; use a fresh simulation for scripts
that rely on handle numbering starting at 1.

The tree shows recorded owners and UTF-8 file sizes. The Stored File Content
metric shows the aggregate UTF-8 bytes from the displayed snapshot; Reset keeps
this storage because it preserves files, while input changes clear the display.
`STORAGE` also returns the byte count in the activity log. Process-created entries
are owned by the creating PID. `CHMOD /docs/notes.txt r--` changes the shared
permission mask, and only its owner can change it through process commands.
`STAT` returns metadata, including permissions. The mask is one shared class,
not separate owner/group/other permissions. Operation outcomes come directly
from the backend, including successful reads whose content starts with `Error:`.

Reset restarts process execution and clears the activity history while preserving
the file tree and working directories. Repeating CREATE or MKDIR after Reset can
therefore report an already-exists error. Accepted input changes clear displayed
results; the next Run/Step starts a fresh simulation with an empty file system.
Request editing is locked while a simulation runs.

#### Memory and File Manager exports

Memory Manager provides **Export Memory History CSV** and **Export Memory Log**.
The CSV contains timestamp, PID, virtual address, page, frame, physical address,
hit/fault, evicted PID/page, and modeled fault latency. File Manager provides
**Export File Activity CSV** and **Export File Log** for timestamp, PID, command,
backend outcome, and returned details. Timestamps and latency use simulation time
units; addresses use bytes.

Exports contain the latest displayed snapshot, including partial and paused runs.
CSV files are UTF-8 with headers and quoted fields preserving commas, quotes,
spaces, Unicode, and embedded line breaks. The `.log` files are UTF-8 text with
one original event encoded as JSON per line, in recorded order; escaped newlines
remain part of their original field values. Missing CSV values are empty fields.

The buttons are disabled during Run or a simulation request and whenever the
corresponding history is empty. Reset and accepted input changes clear stale
activity exports; rejected inputs preserve them. Downloading does not advance
or reset the simulation. The existing **Download results (JSON)** button continues
to export the entire displayed snapshot.

### System integration

The `SimulationEngine` in `src/core/simulation.py` connects the
Scheduler, Memory Manager, and File Manager. It coordinates process
execution and keeps track of simulation time.

The Scheduler determines which process uses the CPU. The Memory
Manager handles memory references and page replacement, while the
File Manager handles file and directory operations.

These components work through the Simulation Engine so their
activities can be recorded together.

#### Updated architecture

The Simulation Engine is the central component of the simulator.
It connects the different managers and coordinates their operations
during process execution.

The main components are:

- `app.py`: Receives simulation input and creates the engine.
- `src/core/process.py`: Stores process information and requests.
- `src/core/simulation.py`: Coordinates execution, timing, and events.
- `src/managers/process/`: Handles CPU scheduling.
- `src/managers/memory/`: Handles memory references and page replacement.
- `src/managers/file/`: Handles file and directory operations.
- `dashboard/`: Provides the interface for viewing simulation results.

When a simulation runs, the Scheduler selects a process for
execution. If the process has a memory reference or file request,
the Simulation Engine sends the request to the appropriate manager.

The managers handle their operations, and the Simulation Engine
records the activity in a shared event history. These results
can then be used by the dashboard.

#### Process requests

Processes can include memory references and file requests that
occur at specific points during CPU execution.

For example:

```python
from src.core.process import Process
from src.core.simulation import SimulationEngine
from src.managers.memory import MemoryManager

process = Process(
    "P1",
    0,
    5,
    memory_references={0: 0, 2: 8},
    file_requests={
        0: "CREATE notes.txt",
        3: "READ notes.txt"
    }
)

memory = MemoryManager(
    frame_count=3,
    page_size=4,
    algorithm="fifo",
    fault_latency=2
)

engine = SimulationEngine([process], memory_manager=memory)
results = engine.run()

print(results["events"])
```

The Memory Manager handles page references and records page faults.
A page fault with nonzero latency causes the process to enter the
waiting state until it can resume execution.

The File Manager executes commands using the requesting process ID.
This allows each process to maintain its own working directory.

#### Unified event logging

The Simulation Engine records process, memory, and file-system
events using the same simulation timeline.

File-system events include:

- Timestamp
- Manager and event type
- Process ID
- Command
- Previous and new process states
- Success or error outcome
- Duration and message
- Scenario ID

Memory events also include page information, frame assignments,
address translation, and eviction details when applicable.

File operations report deterministic command latency in
simulation units: 2 units for mutating operations and
1 unit for lookup, read, navigation, and handle-management
operations. These reported costs do not independently advance
the simulation clock or block the requesting process.

#### Reset behavior

Reset clears the simulation clock, event queue, event
history, execution timeline, completed requests, and
process execution states.

The scheduler is reinitialized using the current
configuration. The Memory Manager resets its frame
allocation, page tables, and memory statistics.

The File Manager is preserved during simulation reset.
Existing files, directories, and file metadata remain
available after resetting the simulation.

This allows process execution to restart without
automatically deleting the simulated file system.

A new SimulationEngine instance creates a new default
File Manager unless an existing instance is supplied.

Reset also preserves process-specific working directories
and open file-handle state in the existing File Manager.

Accepted workload changes clear the displayed results,
and the next Run or Step creates a fresh simulation with
a new file system. This differs from Reset, which preserves
the current file system and may cause repeated CREATE or
MKDIR commands to report already-existing entries.

#### Integration testing

Automated integration tests are located in
`tests/test_system_integration.py`.

The integration tests cover process scheduling, memory
references, file operations, blocking and unblocking,
event logging, and reset behavior.

Additional tests verify manager interactions, invalid
inputs, deterministic behavior, and expected results.

The verified main-branch GitHub Actions run
(December 4, 2026, commit `280c19e`) completed with:

| Verification | Result |
|---|---:|
| Passing tests | 1,803 |
| Failed tests | 0 |
| Expected failures | 1 |
| Passing subtests | 154 |
| Parallel computing tests | 48 |

See [GitHub Actions run #252](https://github.com/kmathieu2024/CSC-301-Project/actions/runs/47282392122).

Browser-based tests use Playwright and Chromium.
The GitHub Actions workflow installs these dependencies
before running the main test suite.

Run the integration tests:

```bash
python -m pytest -q tests/test_system_integration.py
```

#### Manager test scenarios

Open **Testing Center** and select **Run Test** for Memory, File, or
Six-manager Integration. Each test replaces the active workload and previous
results, then runs in a fresh simulation. Testing Center shows the expected
and actual values, the check statuses, and the outcome counts. Scenario Builder
still loads the Memory and File samples for manual runs.

The memory scenario expects 5 references, 2 hits, 3 faults, and 1 eviction with
FIFO, 2 frames, and 4-byte pages. The file scenario creates `/demo/notes.txt`,
writes and reads `Hello OS`, then deliberately reads `/missing.txt`; the reported
missing-file error is an expected passing check.

Reset and accepted workload changes clear the verdict. Normal Reset preserves
files, while each new Testing Center attempt starts with a fresh file system.

**Manager Unit Suites** runs the six [manager-specific pytest selections](#manager-specific-test-commands)
from the dashboard. It uses the Flask server’s Python environment, runs one
suite at a time with a 45-second limit, and leaves the active simulation and
its exports intact. The suite report displays pytest counts and available
diagnostics. Expected failures and unexpected passes have separate counts.

### Parallel computing

The parallel computing module is located in `src/parallel/`.
It provides standalone FCFS comparisons and advanced shared-clock
task scheduling using 1, 2, and 4 CPU cores.

The `ParallelSimulator` class uses FCFS scheduling and assigns
processes to the earliest available core. Each core can execute
a different process at the same time.

#### Performance metrics

The simulator calculates:

- Makespan: Total time required to complete all processes.
- Speedup: Single-core makespan divided by multicore makespan.
- Efficiency: Speedup divided by the number of cores, as a percentage.
- Throughput: Number of completed processes per unit of time.
- Core utilization: Percentage of simulation time each core is busy.

The `compare_core_counts()` function runs the same workload
using 1, 2, and 4 cores and compares the results.

#### Synchronization and deadlocks

The `src/parallel/sync.py` module provides demonstrations of
synchronization, race conditions, and deadlocks.

The race-condition demonstration shows how two processes updating
the same shared counter without synchronization can lose an update.
It compares the incorrect result with the correct result produced
when updates are performed in a synchronized order.

The deadlock demonstration shows two processes holding resources
while waiting for resources owned by each other. It detects the
circular wait and demonstrates resolution by releasing a resource.

These are deterministic demonstrations rather than actual
multithreaded execution or a general-purpose deadlock detector.

#### Parallel computing tests

Automated tests are located in the root-level `test_parallel*.py` files.

The tests verify core counts, makespan, speedup, efficiency,
throughput, utilization, overlapping execution, input validation,
race conditions, synchronization, deadlock detection, and
repeatability.

Run the parallel computing tests:

```bash
python -m pytest -q test_parallel*.py
```


#### Parallel Computing Status

The Parallel Computing module supports FCFS execution across
1, 2, and 4 simulated CPU cores.

The Flask endpoint `/api/parallel/compare` connects the
original `ParallelSimulator` to the dashboard, allowing
users to compare:

- Makespan
- Speedup
- Efficiency
- Throughput
- Per-core utilization

The `TaskParallelSimulator` additionally supports:

- Global and partitioned multicore scheduling
- Task dependencies and circular dependency validation
- Mutex and semaphore synchronization
- Task blocking, wakeups, and synchronization events
- Per-core execution timelines
- Priority-aware dispatch and task migration
- Shared integration across all six OS managers
- Memory contention and modeled scheduling overhead
- Manager delay attribution before core migration
- Processing pending Device and Network events after CPU completion
- Separate shared manager state and task-specific outcomes

The synchronization module also includes race-condition
demonstrations and wait-for-graph deadlock detection.

The advanced task scheduling and synchronization features
are available through the dashboard and the
`/api/parallel/tasks` endpoint.

The advanced simulator uses a shared simulation engine and
clock. Manager requests execute at their specified CPU offsets.
Blocked tasks release their cores, allowing other ready tasks
to execute. Blocked time is excluded from CPU utilization.

Synchronization waiting is reported separately from modeled
synchronization overhead. Per-core manager delay is attributed
to the core associated with a blocking operation before migration.

#### Advanced Parallel Dashboard

1. Open the **Parallel Computing** workspace.
2. Select 1, 2, or 4 CPU cores and a scheduling policy.
3. Configure tasks using the graphical task editor,
   Advanced JSON Configuration, or workload import.
4. Select **Run Advanced Simulation**.
5. Review the performance metrics, execution timelines,
   dependency graph, synchronization events, and manager results.
6. Select **Export Parallel Results** to save the workload
   and its results.

Accepted task configuration edits invalidate previous results.
Run the updated workload to generate a new export.

#### Integrated Parallel Scenarios

The **Load Integrated Parallel Scenario** button loads
[`parallel_integrated.json`](test_data/milestone4/parallel_integrated.json).

The final acceptance scenario,
[`parallel_acceptance.json`](test_data/milestone4/parallel_acceptance.json),
can be imported using **Upload Parallel Workload**.

The acceptance scenario covers all six managers, security
authorization and denial, shared memory and resource release,
device failure and recovery, network delivery, and task termination.

The parallel simulator models execution in simulated time.
It does not create native operating system threads or measure
physical multicore hardware performance.

Automated tests cover the parallel scheduler and
synchronization features, shared manager interactions,
CPU accounting, resource contention, lifecycle events,
task migration, deterministic execution, and integrated
acceptance scenarios.

All 48 parallel tests passed in the final regression
run for PR #89.


### Dashboard Development Status

The dashboard currently includes functional process
scheduling controls, process tables, a CPU Gantt chart,
simulation metrics, memory statistics, physical memory
frames, file system visualization, and file activity logs.

The dashboard improvements introduced in PR #62 include:

- Editable memory configuration and per-process references.
- File request editing and execution controls.
- Improved JSON import validation.
- Memory and File Manager activity histories.
- CSV and log exports for both managers.
- Built-in manager test scenarios with pass/fail comparisons.
- FIFO vs. LRU memory replacement comparisons.
- Expanded browser-based testing.

These additional features are documented in the Memory
Manager and File Manager sections above. 

The Device Manager workspace includes configuration, request editing,
device status, histories, timelines, and performance metrics.
See Device Manager inputs and execution below.

The Security and Network workspaces expose their implemented configuration and results.

The Parallel Computing dashboard supports FCFS performance
comparisons and advanced task scheduling across 1, 2, and 4 CPU cores,
including synchronization, manager integration, workload editing,
performance visualizations, and results export.

Scenario Builder provides built-in workloads for manual
simulation. Testing Center provides automated scenario
checks and manager-specific test suites. The Results
workspace summarizes simulation results and provides
JSON results export.


### Port 5000 Troubleshooting

On some macOS systems, another service may occupy port 5000, resulting in HTTP 403 errors.

To launch the dashboard on port 5001 instead:

```bash
flask --app app run --debug --port 5001
```

Then open `http://127.0.0.1:5001` in your browser.

### Browser Testing Dependencies

Install the Playwright testing dependencies using:

```bash
python -m pip install pytest-playwright
```

Run the automated tests using:

```bash
python -m pytest -q
```

Browser tests that use a hardcoded local server URL require the server to be available at that address.


## Memory Manager inputs

In Memory Manager, enable memory simulation and choose FIFO/LRU, frame count,
page size in bytes, and page-fault latency in simulation time units. Select an
existing PID to add references; use Edit or Remove on a reference row.
CPU offsets count time already executed by that process, **not global time**.
Addresses are virtual byte addresses; page number is `floor(address / page_size)`.
Offsets must be integers from zero through `burst_time - 1`; addresses must be
nonnegative integers. Numeric integers must fit JavaScript's safe integer range.
Latency may be fractional but must be finite and nonnegative.

Upload a JSON file from Process Manager, for example:

```json
{
  "algorithm": "FCFS",
  "configuration": {"context_switch_cost": 0},
  "memory": {
    "enabled": true,
    "frame_count": 3,
    "page_size": 4,
    "algorithm": "fifo",
    "fault_latency": 0
  },
  "processes": [
    {
      "pid": "P1",
      "arrival_time": 0,
      "burst_time": 4,
      "priority": 1,
      "memory_references": {"0": 8, "2": 9},
      "file_requests": {"1": "mkdir /example"}
    }
  ]
}
```

When `memory` or its optional settings are absent, both dashboard and API use
memory enabled, 3 frames, 4-byte pages, FIFO (`fifo`), and zero fault latency.
Missing `memory_references` means no references; missing priority means 1.
Older process files remain supported. Missing scheduling configuration retains
current dashboard scheduling controls. Imported configuration values update those
controls when supplied. Process fields, including `file_requests`, are preserved.

Reference maps belong inside their process, use canonical decimal keys (`"0"`,
`"1"`, etc.), and cannot contain duplicate keys or offset aliases such as `"01"`.
The complete import is validated before replacing inputs. Disabling memory keeps
references visible, but Run/Step are blocked until memory is enabled again or all
references are explicitly removed. Disabled memory configuration fields retain
their displayed values for re-enabling.

Accepted input changes clear previous results and disable export. Run or Step
starts a fresh simulation. Rejected edits and imports preserve existing inputs
and results. Workload editing is disabled while a simulation is running.


## Memory Manager results

Frame cards show the current frame number, owning PID, resident page, or empty
state. **Resident Page Mappings** lists each resident `(PID, page number)` and
its physical frame. Identically numbered pages in different processes stay
separate. Termination releases frames and removes those resident mappings;
release is not an eviction.

**Memory Reference History** retains executed events after release: timestamp,
PID, virtual byte address, page number, frame number, physical byte address,
hit/fault, evicted PID/page, and modeled fault latency. History follows event
order, including events with the same timestamp. Only executed references appear.
Hit and fault rates are percentages; zero references show 0%.
**Cumulative modeled page-fault latency** sums the modeled latency of faults in
simulation time units. This differs from the configured latency per fault and
from elapsed simulation delay or total/average memory access time.

**Process State Transitions** shows timestamped old/new states, event type, and
recorded action. WAITING means blocked and does not necessarily indicate a page
fault. Actions are displayed as recorded, without inferring a blocking cause.

Displays update from simulation snapshots during Run, Step, and Reset, rather
than at every simulated time unit. FCFS can execute several references inside one
Step, while RR separates dispatch and CPU-slice snapshots. Reset clears memory
counters, resident mappings, and activity histories while preserving the file
system. Empty states distinguish disabled memory, no executed references, and
no resident pages.

For a quick check, select RR with quantum 1, FIFO, 2 frames, page size 4, fault
latency 0. Add P1 (arrival 0, burst 6) with references `0:1`, `1:5`, `2:2`, `3:9`,
`4:6` (offset:virtual address). After eight Steps, page 2 occupies frame 0 and
page 1 frame 1. Run to finish: 5 references, 3 faults, 2 hits, 1 eviction, 40% hit
rate, 60% fault rate, cumulative latency 0, and empty frames with history retained.


## File Manager requests

In File Manager, select an existing PID and enter a CPU-execution offset and a
command. The offset counts CPU time already executed by that process, not global
simulation time, and must be an integer from 0 through `burst_time - 1`. Each
process can have one command per offset. Use Edit, Save Request, Cancel Edit, or
Remove in the request table. Commands, including quoted text and spaces, are
preserved; command syntax and operation errors are reported when executed.

Supported commands are `CREATE`, `WRITE`, `APPEND`, `READ`, `DELETE`, `MKDIR`,
`RMDIR`, `LS`, `CD`, `PWD`, `STAT`, `OPEN`, `CLOSE`, `HANDLE_READ`, `HANDLE_WRITE`,
`CHMOD`, and `STORAGE`. For example, upload this workload in Process Manager:

```json
{
  "algorithm": "FCFS",
  "processes": [{
    "pid": "P1", "arrival_time": 0, "burst_time": 4,
    "file_requests": {
      "0": "MKDIR /docs",
      "1": "CREATE /docs/notes.txt",
      "2": "WRITE /docs/notes.txt \"Hello OS\"",
      "3": "READ /docs/notes.txt"
    }
  }]
}
```

Run produces `/docs/notes.txt` containing `Hello OS`. The activity log shows four
successful operations at times 0, 1, 2, and 3; READ returns `Hello OS`, while the
other operations show No output. The tree and activity log use actual simulation
results, and directory expansion is retained across snapshot updates.

Processes share one file tree but have separate working directories, initially
`/`. `CD /docs` changes only the requesting process's working directory; absolute
paths let another process access the same files. Requests without a `file_requests`
map default to none. Invalid imports and edits leave valid inputs and results intact.

`APPEND /docs/notes.txt " more text"` adds content to an existing file.
`OPEN /docs/notes.txt r` returns a handle in the activity log; use that number in
`HANDLE_READ`, `HANDLE_WRITE`, and `CLOSE` requests. Modes are `r`, `w`, `a`,
`r+`, `w+`, and `a+`; modes starting with `w` truncate existing content. Create
the file before opening it. Handle numbers belong to the current simulation;
requests use literal numbers, without automatic substitution of OPEN results.
Reset preserves handle state as well as files; use a fresh simulation for scripts
that rely on handle numbering starting at 1.

The tree shows recorded owners and UTF-8 file sizes. The Stored File Content
metric shows the aggregate UTF-8 bytes from the displayed snapshot; Reset keeps
this storage because it preserves files, while input changes clear the display.
`STORAGE` also returns the byte count in the activity log. Process-created entries
are owned by the creating PID. `CHMOD /docs/notes.txt r--` changes the shared
permission mask, and only its owner can change it through process commands.
`STAT` returns metadata, including permissions. The mask is one shared class,
not separate owner/group/other permissions. Operation outcomes come directly
from the backend, including successful reads whose content starts with `Error:`.


Reset restarts process execution and clears the activity history while preserving
the file tree and working directories. Repeating CREATE or MKDIR after Reset can
therefore report an already-exists error. Accepted input changes clear displayed
results; the next Run/Step starts a fresh simulation with an empty file system.
Request editing is locked while a simulation runs.


## Memory and File Manager exports

Memory Manager provides **Export Memory History CSV** and **Export Memory Log**.
The CSV contains timestamp, PID, virtual address, page, frame, physical address,
hit/fault, evicted PID/page, and modeled fault latency. File Manager provides
**Export File Activity CSV** and **Export File Log** for timestamp, PID, command,
backend outcome, and returned details. Timestamps and latency use simulation time
units; addresses use bytes.

Exports contain the latest displayed snapshot, including partial and paused runs.
CSV files are UTF-8 with headers and quoted fields preserving commas, quotes,
spaces, Unicode, and embedded line breaks. The `.log` files are UTF-8 text with
one original event encoded as JSON per line, in recorded order; escaped newlines
remain part of their original field values. Missing CSV values are empty fields.

The buttons are disabled during Run or a simulation request and whenever the
corresponding history is empty. Reset and accepted input changes clear stale
activity exports; rejected inputs preserve them. Downloading does not advance
or reset the simulation. The existing **Download results (JSON)** button continues
to export the entire displayed snapshot.


## Manager test scenarios

The [Testing Center workflows](#manager-test-scenarios) run the Memory, File,
and Six-manager Integration checks. Use Scenario Builder if you want to load
and edit the Memory or File sample before running it manually.

## FIFO vs. LRU comparison

In Memory Manager, enter virtual byte addresses separated by commas or whitespace,
set the frame count and page size in bytes, then select **Compare FIFO and LRU**.
Each policy starts with empty frames and receives the same trace. The table shows
references, hits, faults, evictions, and fault rate. The API returns fault rate as
a fraction from 0 to 1; the dashboard displays a percentage.

For `0, 4, 0, 8, 0`, 2 frames, and 4-byte pages, FIFO produces 1 hit, 4 faults,
2 evictions, and an 80% fault rate; LRU produces 2 hits, 3 faults, 1 eviction,
and a 60% fault rate. Both process 5 references. Comparison inputs and results
are separate from the active simulation and its exports. Comparing does not
start, advance, or reset that simulation. Editing comparison inputs clears the
previous comparison table.

## Device Manager inputs and execution

The Device Manager supports disks, printers, and keyboards. Device configuration
is immutable and separate from runtime queues, active operations, and history.

| Device type | Operations | Scheduling policies |
|---|---|---|
| `DISK` | `READ`, `WRITE` | `FCFS`, `SSTF`, `SCAN` |
| `PRINTER` | `PRINT` | `FCFS` |
| `KEYBOARD` | `READ` | `FCFS` |

FCFS selects by submission timestamp, then deterministic sequence number. SSTF
selects the nearest cylinder to the committed disk head, breaking ties by that
same arrival order. SSTF has no aging and can starve distant requests. SCAN serves
the current cylinder first, then the nearest request in its direction. When work
remains only behind the head, it travels to the physical endpoint before reversing;
this is SCAN, not LOOK. An empty queue causes no unnecessary endpoint travel.

### JSON workload configuration

Upload workloads through Process Manager or pass them to `POST /api/start`.
The existing `/api/step`, `/api/run`, and `/api/reset` controls also handle devices.
The following complete input configures one SCAN disk and one request:

```json
{
  "algorithm": "FCFS",
  "configuration": {"context_switch_cost": 0},
  "memory": {"enabled": false},
  "devices": [
    {
      "device_id": "disk0",
      "device_type": "DISK",
      "policy": "SCAN",
      "default_service_time": 2,
      "disk": {
        "min_cylinder": 0,
        "max_cylinder": 99,
        "initial_head": 50,
        "initial_direction": "UP",
        "seek_time_per_cylinder": 1
      }
    }
  ],
  "processes": [
    {
      "pid": "P1",
      "arrival_time": 0,
      "burst_time": 4,
      "device_requests": {
        "1": {
          "device_id": "disk0",
          "operation": "READ",
          "cylinder": 82,
          "service_time": 2
        }
      }
    }
  ]
}
```

Device IDs must be unique. Enum values are uppercase strings. Policy defaults to
`FCFS`; default service time is 1. Disks require `disk` bounds and an initial head:
`min_cylinder < max_cylinder`, with the head and request cylinders inside those
inclusive bounds. Initial direction defaults to `UP` and may be `DOWN`; seek time
per cylinder defaults to 1. Printers and keyboards prohibit disk geometry and
request cylinders. Seek and service durations must be finite, nonnegative numbers;
zero duration is supported, and booleans are rejected as numeric inputs. JSON
cylinders and CPU offsets must fit JavaScript's nonnegative safe integer range.

Request maps belong inside their process. Keys are canonical integer strings such
as `"0"` or `"1"`, representing CPU time already executed, not global time. Each
offset must be less than the CPU burst, with at most one synchronous device request
per offset. An omitted request service time uses the device default. Unknown
devices, incompatible operations, malformed enums, and offset aliases are rejected.
Flask constructs typed `DeviceRequestSpec` objects through `json_inputs.py` and
validates the complete candidate before replacing the accepted simulation. Missing
`devices` and `device_requests` retain existing workloads without device I/O.

### Engine integration and lifecycle

Python callers pass `DeviceManager(configs)` as the optional `device_manager`
argument to `SimulationEngine`; `Process(..., device_requests={offset: spec})`
uses integer offsets and preserves existing positional constructor arguments.
The engine alone owns simulated time, CPU scheduling, and Process transitions.
DeviceManager owns request queues, scheduling, operations, notifications, and
device accounting. It receives explicit timestamps rather than advancing time.

At a shared CPU offset, file operations, explicit blocking, and memory references
retain their existing order; device submission follows them and occurs once.
Submission queues the request and changes RUNNING to WAITING. The engine schedules
token/generation-protected device callbacks. Disk seek completion commits the head
and starts service; it does not wake the process. A terminal notification wakes
only the matching request's process, adds its actual blocked duration once, and
calls the CPU scheduler's ready callback. Interrupt delivery has zero CPU overhead;
existing scheduler rules decide preemption. Different devices can run concurrently,
while each device serializes its own operations.

Requests transition from QUEUED to ACTIVE, then COMPLETED, FAILED, or CANCELLED.
Activation (`start_time`) is when a request leaves its queue and begins seek or
service. `service_start_time` marks service after any seek and may follow
activation. Committed seek, service, and SCAN endpoint operations are not preempted
by new arrivals. Requests at cylinders passed during movement wait for a later
scheduling boundary.

Failure aborts active work, fails active and queued requests, invalidates callbacks,
and preserves the last committed head position. Explicit recovery restores IDLE,
preserving head and direction without retries. Cancellation removes queued work or
aborts active request work; terminal cancellation is an idempotent no-op. Aborted
seeks do not commit partial head movement, although elapsed busy time remains
counted. Canceling queued work does not interrupt committed endpoint travel.
OFFLINE is allowed only for an idle device with an empty queue; explicit online
restoration is required before submissions resume.

`reset()` restores initial device geometry and availability, clears request history
and metrics, and changes callback generation. Engine reset also clears device waits,
outcomes, and callbacks and restores Process state; existing File Manager reset
behavior preserves its file system. Standalone lifecycle methods include
`cancel_request`, `fail_device`, `recover_device`, `set_offline`, and `set_online`.
These standalone actions have no separate immediate-action
Flask endpoints. Scheduled failure and recovery controls
are supported through workload configuration and the Device
Manager dashboard.

### Metrics, snapshots, and dashboard

All durations and timestamps use simulated time units. Disk movement uses cylinders.
Request metrics include submission, activation, service start, terminal time, queue
wait, elapsed seek/service time, turnaround, outcome, and failure/cancellation reason.
Queue wait ends at activation; turnaround runs from submission through terminal
completion, including queue wait and seek. Seek/service costs include elapsed work
before an abort. Average request waiting time uses all terminal requests, including
failed and canceled requests.

Per-device metrics include submitted/completed/failed/canceled counts, pending and
active work, busy/idle/unavailable time, queue statistics, movement, and terminal
notification count. Busy, idle, and unavailable time partition elapsed time since
the run epoch. Utilization is `busy / elapsed * 100` percent, including unavailable
time in the denominator. Throughput is successful completions per elapsed unit.
Time-weighted average queue length is pending-queue area divided by elapsed time;
the active request is excluded. Maximum queue length records the largest pending
count. Zero-elapsed backend rates are zero; the dashboard shows them as unavailable
until elapsed time is positive.

SCAN endpoint travel counts once toward device busy time and committed head
movement. It is separate from request seek/service costs, and reversal adds no
duration. Snapshot/metric reads on DeviceManager project partial accounting without
mutating its runtime. Exceptional arithmetic intermediates retain exact values;
final derived metrics outside the representable float range become JSON `null`,
including nonzero underflow. Ordinary calculations retain their existing precision.
The dashboard displays unavailable metrics as `—`, without a percent sign. A mean
utilization is unavailable if any contributing device utilization is unavailable;
genuine numeric zero utilization displays `0%` when elapsed time is positive.

Engine/API results include `devices`, `device_requests`, `device_metrics`,
`device_events`, `device_timeline`, and `device_outcomes`. Callback tokens and
generations remain internal. Device Manager controls add/remove configurations and
edit process requests, with conditional disk geometry and operation choices.
Results show device states, committed head/direction, queues, request history and
filters, metrics, and timelines for queue wait, seek, service, endpoint travel, and
abort events. Run/Step/Reset and existing results export include device data.
Rejected imports preserve accepted inputs, results, and drafts.

### Deterministic demonstration and limitations

In **Scenario Builder**, load **Device scheduling and failure**, or import
[`test_data/milestone4/devices.json`](test_data/milestone4/devices.json).
Its three devices and three processes submit 12 requests: 11 complete and one
intentionally fails. Printer0 fails during active service at 1 and recovers at 2;
P3 successfully prints again during 6–9. Final time remains 319:

| Device | Completed requests | Busy time | Head movement |
|---|---:|---:|---:|
| Disk | 5 | 316 | 306 |
| Printer | 3 | 10 | 0 |
| Keyboard | 3 | 3 | 0 |

See [device expected results](test_data/expected_results/device_expected.md) for
interval arithmetic, SCAN reversals, queue waits, and process blocking totals.
Independent queued-cylinder fixtures (0–99, head 50, UP, requests 60/20/70) produce
movement of 100 for FCFS, 70 for SSTF, and 128 for SCAN.

### Committed disk-head history

Standalone `DeviceManager.head_history(timestamp)` and snapshot `head_history`
project disk positions from the existing operation timeline. Engine/API responses
and JSON exports expose the same data as `device_head_history`, keyed by disk ID:

```json
{"device_head_history": {"disk0": [
  {"sequence": 0, "timestamp": 0, "cylinder": 50, "event": "INITIAL",
   "movement": 0, "source_cylinder": null, "target_cylinder": 50,
   "request_id": null},
  {"sequence": 1, "timestamp": 10, "cylinder": 60, "event": "SEEK_COMPLETED",
   "movement": 10, "source_cylinder": 50, "target_cylinder": 60,
   "request_id": "request-0"}
]}}
```

The initial point uses the run/reset epoch. Each completed `REQUEST_SEEK` or
`SCAN_ENDPOINT` operation adds a point at its actual completion timestamp;
endpoint points use `SCAN_ENDPOINT_COMPLETED` and have no owning request.
Per-disk sequence starts at zero and preserves callback order at equal times.
Times use simulation units; cylinders and movement use cylinder units.
Printers/keyboards have no entries. Returned lists and records are detached.

This is committed position, not a continuous physical seek trajectory. Active or
aborted seeks/endpoint travel add no movement point, even if an active snapshot
has reached the operation's due timestamp. A completed seek remains recorded if
subsequent service fails or is cancelled. Zero-duration movement commits remain
visible; a zero-distance request goes straight to service under existing semantics
and creates no synthetic seek point. The sum of movement equals existing
`head_movement`, and the last cylinder equals the current committed runtime head.
Failure/recovery retain that head. Reset discards prior timeline/history and
restores the initial point. Projection and result polling remain passive.

The Device workspace provides a disk selector, labelled time/cylinder axes, a
committed-position step plot, current cylinder and total movement, and an accessible
history table. Circles identify initial/seek positions and diamonds identify SCAN endpoints.
The plot holds the last committed cylinder through the snapshot time without
adding a synthetic history record. Same-time points may overlap visually; their
full sequence is available in the table. The selector and scroll region support
keyboard access; no chart dependency is required. No-disk workloads show an empty
state. Partial results, reset responses, and JSON exports use the same history.

The demonstration commits `(time, cylinder)` values
`(0,50), (10,60), (34,82), (53,99), (132,20), (155,0), (225,70),
(257,99), (316,40)` and holds cylinder 40 through final time 319. Total movement
remains 306 cylinders; printer failure/recovery does not alter this disk trajectory.

### Scheduled Device lifecycle controls

Workloads may include an optional top-level `device_events` array alongside
`devices`. Omitted or empty controls preserve existing workloads:

```json
"device_events": [
  {"timestamp": 1, "action": "DEVICE_FAIL", "device_id": "printer0",
   "reason": "Simulated printer failure"},
  {"timestamp": 2, "action": "DEVICE_RECOVER", "device_id": "printer0"}
]
```

Timestamps are finite nonnegative simulated-time numbers; booleans, unknown
fields/actions/targets, and malformed collections are rejected atomically by
`/api/validate` and `/api/start`. Failure requires a nonempty reason without outer
whitespace. Recovery prohibits a reason. Structural validation does not predict
future runtime state: failing an already FAILED device or recovering a nonfailed
device raises an execution error requiring reset, preserving manager contracts.

Controls use the shared event queue's timestamp, target/owner ID, and insertion
order. There is no failure-before-completion priority. Equal-time controls for one
device retain configuration order; fail then recover succeeds, whereas recover
then fail from initial IDLE fails. Callbacks use process PID (device ID for SCAN
endpoint travel), so equal-time completion/failure outcomes follow those existing
keys. Arrivals are registered first, then Device controls, then Network controls.

Failure aborts the active operation, fails queued requests, preserves committed
head/direction, and delivers exactly-once terminal notifications through
`apply_device_update()`. Aborted seek/endpoint travel charges elapsed busy time
without committing partial head movement. Recovery restores IDLE and never retries
terminal requests. Submission while FAILED/OFFLINE is rejected before registration
or blocking; engine execution then requires reset, with no silent retry or orphan.
Per-request Security authorization still occurs before submission.

Run processes future configured controls even after CPU completion. Reset restores
initial devices, invalidates callbacks, and requeues the same controls. Results
remain passive. `device_scheduled_events` exposes configuration and
`device_controls_pending` counts pending controls; existing `device_events` remains
observed history. JSON result exports include these fields.

The Device workspace supports adding, editing, cancelling drafts, and removing
controls. Invalid edits/imports retain accepted configuration and results; controls
lock during execution. Device history, failure/recovery timeline markers, outcomes,
and unavailable-time metrics show actual effects. Recovery is visible as
`device_idle` with previous state FAILED. Disk-head history follows the committed-position rules described above.

Only one synchronous device request per CPU offset is supported. There is no SSTF
aging or automatic retry. Positive operation durations must advance their floating
point timestamp, and derived due times must be finite. Execution failures return
HTTP 400 with `code: "simulation_failed"` and `reset_required: true`; subsequent
Step/Run calls retain the original error until reset. Reset does not repair invalid
input, which must be corrected before repeating the run.

**DM-A07 is resolved:** `SimulationEngine.results()` is observational. It does
not deliver Device notifications, wake processes, charge blocked time, or schedule
operations. After an external failure or cancellation at the engine's current
timestamp, call `engine.apply_device_update()` to deliver terminal notifications
and schedule eligible work. No update object is needed because the Device Manager
retains authoritative notification history. Repeated delivery cannot wake the
same request twice. Unexpected delivery/scheduling failures require reset.
Existing `check_arrivals()` and execution boundaries also synchronize Device
state; result polling alone never does. Recovery preserves existing manager
semantics and does not retry failed requests. Original instructor rubric compliance
has not been verified against an available authoritative handout.


## Security Manager

Issue #43 is implemented as an optional role-based access-control manager. Open
the **Security Manager** dashboard tab and set `enabled` to `true` in the JSON
policy to activate it. Process IDs are the usernames for File and Network requests.
Create roles with permissions such as `file:read`, `file:write`, `file:*`, or `*`,
then assign those roles to users. Users without roles are denied protected
operations. Path-scoped permissions such as `file:/private/*:read` are supported.

The Security Manager supplies File and Network authorization, records allowed and
denied decisions, emits warning-level alerts for denials, and retains an
append-only audit log across simulation resets. Results include `security_users`,
`security_roles`, `security_events`, `security_alerts`, and `audit_log`; security
events also appear in the shared `events` list. Security is disabled by default
to preserve existing simulation workloads. See
[docs/security_manager.md](docs/security_manager.md) for the policy format, API
details, and examples. This is an instructional RBAC simulation, not a production
authentication or security system.

### Cross-manager authorization and atomic imports

Enabled Security protects File, Device, and Network requests using the same
SecurityManager. Each process PID is its username; omitted process users are
registered without roles and denied protected requests. Existing wildcards and
scoped permissions apply without a separate permission system.

| Device | Operation | Required permission |
|---|---|---|
| Disk | READ | `device:read` |
| Disk | WRITE | `device:write` |
| Printer | PRINT | `device:print` |
| Keyboard | READ | `device:read` |

Device targets are `/devices/<percent-encoded-device-id>`, including encoded
slashes and dots. A scoped example is `device:/devices/keyboard:read`;
`device:*` and `*` also work. The engine authorizes once before creating a Device
request or blocking. Denial creates an engine-level `device_outcomes` DENIED
record with `request_id: null`, an alert, and an audit decision, but no Device
queue entry, callback, or blocked time. Other requests at that CPU offset can
still execute. DeviceManager scheduling and notification behavior are unchanged.
Security-enabled workloads that use devices must now grant the corresponding
permissions; disabled workloads retain their behavior.

Workload imports explicitly containing `security` apply that policy to the
Security editor, including `enabled: false`. If Security is omitted, the current
editor policy is retained for legacy and demonstration compatibility. An explicit
`security: null` uses the existing disabled-policy behavior and is displayed as
`{"enabled": false}`. Unused roles/users in disabled policies remain unvalidated,
as before. Imports still require the normal workload format; bare policy
documents are not supported.

The dashboard parses and validates the full detached candidate before replacing
any accepted configuration. Imports require the Flask-served dashboard; static
`file://` previews cannot perform authoritative backend validation.
`POST /api/validate` shares candidate construction
with `/api/start` and returns `{"valid": true, "security_enabled": true}` for an
enabled valid policy (false when disabled). Invalid input returns HTTP 400 with
`code: "invalid_workload"` and an explanatory `error`. Validation never replaces
the accepted engine or advances it, delivers callbacks, reads its results, or
changes its audit history. Only Start accepts a new engine after validation.

Rejected imports preserve inputs, editor drafts, results, exports, filters, and
execution state. A generation counter rejects stale responses after newer
imports, editor changes, or simulation activity. Editor Edit/Cancel/Clear actions
and draft submissions also invalidate pending imports; ordinary navigation and
read-only interactions do not. A validated import's own field resets preserve
its generation. Only a current upload updates status/errors, and file cleanup
checks the captured File identity, including when filenames match. Uploads and
built-in scenarios await validation before applying state. A successful import
accepts dashboard
inputs; Run/Step subsequently uses the existing Start workflow to create the run.
Reset retains audit history; replay adds one new decision per protected request.
For the combined shared-offset File/Memory/Device/Network regression, the three
allowed decisions occur for File at 0, Device at 2, and Network at 3. Final time
6 and blocked time 5 are unchanged when `device:read` is granted. Device result
polling is passive; external Device actions use the explicit notification-delivery
boundary described above.


## Network Manager

Issue #45 is implemented from typed models through standalone execution,
SimulationEngine, Flask, and the Network Manager dashboard workspace. It models
packets and simulated transport, not real sockets or operating-system networking.

### Topology, routing, and scheduling

Nodes have stable IDs and optional display addresses. Links are directed; full
duplex requires two links. Parallel links and self-links are supported. Node and
link configuration is immutable and separate from runtime availability, queues,
operations, and packet history.

Routing uses Dijkstra with positive static link costs and excludes unavailable
nodes and links. Equal-cost paths are resolved lexicographically by their complete
link-ID sequences, independent of configuration insertion order. Routing costs
select paths; they are not transmission durations or congestion weights.

Each link selects waiting packets with FIFO or nonpreemptive PRIORITY scheduling.
FIFO orders by link enqueue time, then enqueue sequence. PRIORITY orders by lower
numeric priority first, then enqueue time and sequence. Neither policy interrupts
an active transmission; priority scheduling has no aging and may starve traffic.

Buffer capacity counts waiting packets only, excluding transmission and
propagation. A free transmitter can accept a packet with zero waiting capacity.
Overflow drops the arriving packet with `QUEUE_FULL`; priority does not displace
an existing waiter. Unreachable destinations produce `NO_ROUTE`. The positive hop
limit bounds completed forwarding hops; delivery at the limit is allowed, while
attempting another hop produces `HOP_LIMIT`.

### JSON workload input

Networking is disabled when the top-level `network` object is absent. When the
object is present, `enabled` defaults to `true`. Disabled configuration is still
validated and must not contain scheduled events or nonempty process requests.

```json
{
  "algorithm": "FCFS",
  "configuration": {},
  "memory": {"enabled": false},
  "network": {
    "enabled": true,
    "nodes": [{"node_id": "a"}, {"node_id": "b", "address": "destination"}],
    "links": [{
      "link_id": "ab",
      "source": "a",
      "destination": "b",
      "bandwidth_bytes_per_time_unit": 100,
      "propagation_delay": 0.5,
      "routing_cost": 1,
      "queue_policy": "FIFO",
      "queue_capacity_packets": 0
    }],
    "hop_limit": 16,
    "events": [
      {"timestamp": 3, "action": "LINK_DOWN", "link_id": "ab"},
      {"timestamp": 4, "action": "LINK_UP", "link_id": "ab"}
    ]
  },
  "processes": [{
    "pid": "P",
    "arrival_time": 0,
    "burst_time": 1,
    "network_requests": {
      "0": {"source": "a", "destination": "b", "size_bytes": 100, "priority": 1}
    }
  }]
}
```

Defaults are empty `nodes`, `links`, and `events`, and a hop limit of 16.
Links require IDs, endpoint references, and positive bandwidth. Optional link
defaults are propagation delay 0, routing cost 1, FIFO policy, and waiting capacity
0. Packet priority defaults to 1. Packet sizes and hop limits must be positive
integers; priorities and queue capacities must be nonnegative integers.

Process `network_requests` use canonical string CPU offsets such as `"0"` and
`"1"`, less than the CPU burst duration. Aliases such as `"01"`, negative offsets,
duplicate JSON keys, unknown fields/references, invalid enums, boolean numeric
values, and nonfinite values are rejected. JSON integer fields must fit the
JavaScript safe integer range. There is one synchronous network request per CPU
offset. Typed Python callers use `NetworkRequestSpec` with integer offset keys.

### Timing, lifecycle, and simulation controls

All durations use simulated time units. Bandwidth is bytes per simulated time
unit, so serialization duration is `size_bytes / bandwidth`. Propagation begins
when serialization finishes and lasts the configured propagation delay.
Transmission and propagation are separate callbacks, even with zero propagation
delay. Propagating packets release the transmitter, allowing another transmission
to overlap. Multi-hop delivery is store-and-forward, with routing at each node.

Use the existing `/api/start`, `/api/step`, `/api/run`, and `/api/reset` endpoints,
or Process Manager Start/Step/Run/Reset controls. The engine owns the only
simulation clock, event queue, process transitions, and CPU scheduling. A request
blocks its process until its matching terminal notification; queue waiting,
transmission, and propagation contribute to actual blocked time without consuming
CPU burst time. Local delivery and immediate drops also receive exactly-once
notification handling. Network requests execute after file, explicit blocking,
memory, and device requests at a shared CPU offset.

Terminal packet states are DELIVERED, DROPPED, FAILED, and CANCELLED. Link failures
fail affected transmitting/propagating packets and reroute waiting packets in
deterministic order, enforcing the destination link's waiting capacity. Node
failures terminate affected resident/in-flight packets and reroute eligible
upstream waiters. Recovery does not retry or resurrect terminal packets.

Scheduled events support `LINK_DOWN`/`LINK_UP` with only `link_id`, and
`NODE_DOWN`/`NODE_UP` with only `node_id`, plus `timestamp` and `action`. The engine
orders events by timestamp, owner PID or topology target ID, then insertion ID;
there is no universal failure-before-completion priority. Equal-target controls
retain configuration order. Run processes all configured controls, including
those after CPU completion. In the example, delivery is at 1.5, process completion
at 2.5, and the last recovery extends final simulation time to 4.

Reset preserves configuration, restores UP topology, clears packet history and
associations, invalidates prior callbacks, and replays configured events.
Unrepresentable operation times are rejected. Execution failures retain the
existing HTTP 400 `simulation_failed`/`reset_required` contract; reset and correct
invalid input before retrying.

### Security and standalone interfaces

With Security enabled, each process send is authorized once using `network:send`.
The process PID is the security username. Scoped permissions use the canonical
target `/nodes/<encoded-source>/to/<encoded-destination>`, for example
`network:/nodes/a/to/b:send`. Denial creates an audited DENIED process outcome
without creating a packet or blocking the process. Security-disabled workloads
retain their existing behavior.

The dashboard applies an explicitly imported Security policy after validating
the complete workload, even when it differs from the editor's current policy.
If an import omits Security, the editor is retained; those settings can affect a
demonstration's outcomes. Invalid imports preserve accepted inputs and results.

Standalone callers use `NetworkManager` configuration, submission, scheduling,
completion, cancellation, failure/recovery, snapshot, metrics, validation, and
reset methods with explicit timestamps. Returned `NetworkUpdate.operations` must
be registered in order. If callback registration fails, pass only the unregistered
suffix to `abort_operations()` and preserve the registered prefix. Engine callers
apply external lifecycle updates through `engine.apply_network_update(update)` at
the engine's current time. Network result reads never deliver notifications.
Device callers use `engine.apply_device_update()` as described above; neither
manager delivers notifications through result inspection.

### Results, metrics, and dashboard

Existing API results include `network_topology`, `network_packets`,
`network_metrics`, `network_events`, `network_timeline`, and `network_outcomes`.
These expose topology availability, packet specifications, committed paths, hop
histories, terminal reasons, process-associated outcomes, and separate transmission
and propagation intervals. Public engine results hide callback tokens and
generations. Snapshots are detached; active intervals end at the snapshot time.

Metrics include submitted/delivered/dropped/failed/cancelled counts, delivery
latency, queue waiting, elapsed transmission/propagation, per-link busy/idle/
unavailable time, queue integrals and lengths, utilization, throughput, and goodput.
Latency and duration units are simulated time; queue integrals are packet-time.
Average delivery latency includes delivered packets only; average queue wait
includes all accepted packets, including current partial waits and terminal drops.

Utilization is serialization busy time divided by elapsed time since reset,
including unavailable intervals. Throughput is delivered packets per elapsed time
unit. Goodput is unique delivered payload bytes per elapsed time unit.
`delivered_payload_bytes` counts a delivered packet once; per-link `wire_bytes`
counts partial and aborted serialization at every hop. `serialized_bytes` counts
only fully serialized hop payloads. Propagation does not count as link busy time.
Zero-denominator rates and unrepresentable derived metrics are JSON `null`,
displayed as `—`, without substituting an incorrect zero or emitting Infinity/NaN.

The additive `network_metrics` fields `jitter`, `delivery_rate_percent`,
`drop_rate_percent`, and `nodes` are available in standalone metrics/snapshots,
engine/API responses, partial results, reset responses, and full JSON exports:

```json
{"jitter": null, "delivery_rate_percent": 50, "drop_rate_percent": 0,
 "nodes": {"a": {"bytes_transmitted": 150, "bytes_received": 0},
           "b": {"bytes_transmitted": 0, "bytes_received": 100}}}
```

Jitter measures variation; it does not introduce random delay. For each DELIVERED
packet, delay = finished_at − submitted_at, including queue wait, serialization,
and propagation. Group by original `(source, destination)` and sort by stable
packet submission sequence, not completion order. Within a flow, sum
`abs(delay[i] - delay[i-1])`. Aggregate jitter is total absolute variation across
flows divided by the total number of valid adjacent pairs. Singleton flows add
no pairs; no pairs means JSON null, while equal adjacent delays yield numeric zero.
Units are simulated time. Failed, dropped, cancelled, and in-flight packets are
excluded. Priority delivery reordering does not change the submission-order rule.
Only aggregate jitter is exposed; no optional per-flow interface is added.

Delivery rate is `100 * delivered / submitted`; drop rate is
`100 * dropped / submitted`. Both are percentages, not fractions, and are null
when nothing has been submitted. Submitted includes accepted queued/in-flight and
terminal packets, including immediate drops. Security-denied sends create no
packet and do not enter the denominator. FAILED and CANCELLED remain distinct
from DROPPED, so delivery/drop percentages need not sum to 100. Existing
throughput, goodput, and delivery-latency definitions are unchanged.

`nodes` contains every configured node in sorted ID order. `bytes_transmitted`
sums outgoing per-link wire bytes before final numeric conversion. It includes
fractional active serialization, interrupted transmissions, forwarding, and
traffic whose propagation later fails. `bytes_received` counts one full payload
per successfully committed hop arrival, including intermediate arrivals followed
by forwarding, downstream failure, or a queue drop. Aborted propagation end times
are not evidence of reception; committed packet paths are authoritative. Queued
packets contribute no TX before serialization. Zero-hop local delivery contributes
no wire TX/RX, although it still counts as delivered payload and a successful send.
Parallel/full-duplex links are independent; positive-cost self-links are not used
for local delivery. Failure/recovery never erase historical traffic; reset does.

Node TX totals agree with aggregate wire traffic within normal float conversion
precision. RX totals equal successful hop payload arrivals; neither is unique
end-to-end payload. Exact arithmetic preserves representable aggregate results
through large or tiny intermediates. Unrepresentable final metrics become JSON
null, not Infinity or a fabricated zero. Backend results are not display-rounded.
The dashboard shows jitter in simulation units, rates with `%`, and transmitted
wire/successfully received bytes in the node table. Unavailable values display
`—`; genuine zero displays `0` or `0%`. Projections remain detached and passive.

The Network workspace supports topology/request/event editing, a directed graph
with distinct parallel-link and self-link geometry, status tables, filtered packet
and hop histories, queue/transport timelines, metrics, and events. Invalid edits
or imports preserve accepted data; workload controls lock during execution.
The existing full JSON results export includes Network results.

### Failure demonstration

In **Scenario Builder**, load **Network failure and rerouting**, or import
`test_data/milestone4/network_failure.json`, then Run from Process Manager. Expected
results and arithmetic are in
[network_failure_expected.md](test_data/expected_results/network_failure_expected.md).
With Security disabled or permitting both sends, AB fails at 0.5; the waiting
packet reroutes through AC/CB and arrives at 2.5. One packet fails, one is delivered,
and final simulation time is 3.5. AB/AC/CB busy times are 0.5/1/1; total wire traffic
is 250 bytes while delivered payload is 100 bytes. Delivery rate is 50%, drop
rate is 0%, and jitter is null (one delivered packet). Node TX/RX are a 150/0,
b 0/100, c 100/100, and d 0/0; total RX is 200 bytes. Reset and replay reproduce the
same results. Tests cover standalone, engine, API, and Chromium dashboard behavior.


### Focused Network metric examples

Import [`network_jitter.json`](test_data/milestone4/network_jitter.json) to send
three 100-byte packets at time 0 over a 100-byte/time-unit FIFO link with zero
propagation and capacity 4. Deliveries at 1, 2, and 3 have delays 1, 2, 3:
jitter = (1 + 1) / 2 = 1 unit. Delivery/drop rates are 100%/0%, TX/RX are 300/300,
and final simulation time is 4.

Import [`network_drop.json`](test_data/milestone4/network_drop.json) for two sends
at 0 with waiting capacity 0. One transmits and the other drops as QUEUE_FULL.
Delivery/drop rates are 50%/50%, jitter is null, TX/RX are 100/100, and final time
is 2. Both examples use existing Start/Step/Run/Reset controls and replay exactly.
They are focused correctness fixtures, not the full policy experiments.
