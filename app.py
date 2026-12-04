import json
import math
import re
from typing import Any

from flask import Flask, Response, request, jsonify, send_from_directory

from src.core.process import Process
from src.parallel.parallel import compare_core_counts, TaskParallelSimulator
from src.parallel.task import ParallelTask
from src.parallel.sync import (
    SimulatedMutex,
    SimulatedSemaphore,
    race_condition_demo,
    deadlock_demo,
)
from src.core.simulation import SimulationEngine, SimulationExecutionError
from src.manager_suites import SUITES, SUITE_LOCK, run_manager_suite, suite_error
from src.managers.memory.memory_manager import MemoryManager
from src.managers.device import DeviceManager
from src.managers.device.json_inputs import (
    parse_device_configs,
    parse_device_requests,
    parse_device_events,
)
from src.managers.security import SecurityManager
from src.managers.network import NetworkManager
from src.managers.network.json_inputs import (
    parse_network_requests,
    parse_network_settings,
    validate_json_numbers,
)

app = Flask(__name__)

# Store the current simulation.
engine = None


def build_security_manager(config, process_ids):
    """Build an optional role-based access-control policy from API input.

    Security is opt-in for backward compatibility. When enabled, every process
    becomes a user; process IDs omitted from the policy receive no roles and are
    therefore denied protected operations by default.
    """
    if config is None:
        return None
    if not isinstance(config, dict):
        raise ValueError("Security settings must be an object")
    enabled = config.get("enabled", False)
    if not isinstance(enabled, bool):
        raise ValueError("Security enabled must be boolean")
    if not enabled:
        return None

    roles = config.get("roles", [])
    users = config.get("users", [])
    if not isinstance(roles, list):
        raise ValueError("Security roles must be a list")
    if not isinstance(users, list):
        raise ValueError("Security users must be a list")

    manager = SecurityManager()
    for role in roles:
        if not isinstance(role, dict):
            raise ValueError("Each security role must be an object")
        name = role.get("name")
        permissions = role.get("permissions", [])
        if not isinstance(permissions, list):
            raise ValueError("Role permissions must be a list")
        if any(not isinstance(permission, str) for permission in permissions):
            raise ValueError("Role permissions must contain only strings")
        manager.create_role(name, permissions, actor="configuration")

    configured_users = set()
    for user in users:
        if not isinstance(user, dict):
            raise ValueError("Each security user must be an object")
        username = user.get("username")
        assigned_roles = user.get("roles", [])
        if not isinstance(assigned_roles, list):
            raise ValueError("User roles must be a list")
        if any(not isinstance(role_name, str) for role_name in assigned_roles):
            raise ValueError("User roles must contain only strings")
        manager.add_user(username, assigned_roles, actor="configuration")
        configured_users.add(username)

    for process_id in process_ids:
        if process_id not in configured_users:
            manager.add_user(process_id, actor="configuration")

    return manager


def _simulation_response(result: dict[str, Any]) -> Response:
    """Serialize derived nonfinite numbers as null, never nonstandard JSON tokens.

    Managers retain responsibility for numerically stable metrics; this boundary
    also protects existing CPU fields and future snapshot additions.
    """

    def safe(value: Any) -> Any:
        if isinstance(value, float) and not math.isfinite(value):
            return None
        if isinstance(value, dict):
            return {key: safe(item) for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            return [safe(item) for item in value]
        return value

    return jsonify(safe(result))


def _execution_failure(error: SimulationExecutionError) -> tuple[Response, int]:
    """Report a persistent, reset-required failure without a Python traceback."""
    return (
        _simulation_response(
            {
                "error": str(error),
                "code": "simulation_failed",
                "reset_required": True,
                "cause": engine.execution_error,
            }
        ),
        400,
    )


@app.route("/")
def dashboard():
    return send_from_directory("dashboard", "index.html")


@app.post("/api/testing/manager-suite")
def manager_suite():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or set(data) != {"manager"}:
        return jsonify(suite_error("invalid_request", "Provide only a manager ID.")), 400
    manager = data["manager"]
    if not isinstance(manager, str) or manager not in SUITES:
        return jsonify(suite_error("unknown_manager", "Choose a supported manager suite.")), 400
    if not SUITE_LOCK.acquire(blocking=False):
        return jsonify(suite_error("busy", "A manager suite is already running. Try again after it finishes.")), 409
    try:
        try:
            result = run_manager_suite(manager)
        except (OSError, ValueError):
            app.logger.exception("Could not run the %s manager suite", manager)
            result = suite_error("runner_error", "The server could not run or read the pytest suite report.")
        return jsonify(manager=manager, **result)
    finally:
        SUITE_LOCK.release()


@app.route("/<path:filename>")
def dashboard_files(filename):
    scenarios = {
        "network-demo.json": "milestone4/network_failure.json",
        "device-demo.json": "milestone4/devices.json",
        "six-manager-demo.json": "milestone4/six_manager_integration.json",
        "network-jitter-demo.json": "milestone4/network_jitter.json",
        "network-drop-demo.json": "milestone4/network_drop.json",
        "parallel-demo.json": "milestone4/parallel_comparison_demo.json",
        "memory-io-demo.json": "memory_io_workload.json",
    }
    if filename in scenarios:
        return send_from_directory("test_data", scenarios[filename])
    return send_from_directory("dashboard", filename)


def reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key: " + key)
        result[key] = value
    return result


def validate_memory_references(references, burst):
    if not isinstance(references, dict):
        raise ValueError("memory_references must be an offset-to-address object")
    validated = {}
    for key, address in references.items():
        if not re.fullmatch(r"0|[1-9][0-9]*", key):
            raise ValueError("Memory offset must be a canonical nonnegative integer")
        offset = int(key)
        if (
            offset > 9007199254740991
            or not 0 <= offset < burst
            or isinstance(address, bool)
            or not isinstance(address, int)
            or not 0 <= address <= 9007199254740991
        ):
            raise ValueError("Invalid memory offset or virtual address")
        validated[offset] = address
    return validated


def validate_blocking_requests(requests, burst):
    """Convert canonical CPU offsets while preserving blocking durations."""
    if not isinstance(requests, dict):
        raise ValueError("blocking_requests must be an offset-to-duration object")
    validated = {}
    for key, duration in requests.items():
        if not re.fullmatch(r"0|[1-9][0-9]*", key):
            raise ValueError("Blocking offset must be a canonical nonnegative integer")
        offset = int(key)
        if offset > 9007199254740991 or not 0 <= offset < burst:
            raise ValueError("Invalid blocking offset")
        if (
            isinstance(duration, bool)
            or not isinstance(duration, (int, float))
            or duration <= 0
            or (isinstance(duration, float) and not math.isfinite(duration))
        ):
            raise ValueError("Blocking duration must be a positive finite number")
        validated[offset] = duration
    return validated


def build_simulation_candidate(data: Any) -> SimulationEngine:
    """Validate and allocate a detached run without touching the accepted engine."""
    if not isinstance(data, dict):
        raise ValueError("Simulation input must be an object")
    if "memory_references" in data:
        raise ValueError("Memory references must belong to an existing process")
    if "device_requests" in data:
        raise ValueError("Device requests must belong to an existing process")
    if "network_requests" in data:
        raise ValueError("Network requests must belong to an existing process")
    if "network_events" in data:
        raise ValueError("Network events must belong to network.events")
    device_configs = parse_device_configs(data.get("devices", []))
    device_events = parse_device_events(data.get("device_events", []), device_configs)
    if "network" in data:
        validate_json_numbers(data)
    network_settings = (
        parse_network_settings(data["network"]) if "network" in data else None
    )

    # Get the processes from the dashboard.
    processes = []

    for item in data["processes"]:
        process = Process(
            item["pid"],
            item["arrival_time"],
            item["burst_time"],
            item.get("priority", 1),
            memory_references=validate_memory_references(
                item.get("memory_references", {}), item["burst_time"]
            ),
            blocking_requests=validate_blocking_requests(
                item.get("blocking_requests", {}), item["burst_time"]
            ),
            file_requests={
                int(offset): command
                for offset, command in item.get("file_requests", {}).items()
            },
            device_requests=parse_device_requests(
                item.get("device_requests", {}),
                item["burst_time"],
                device_configs,
            ),
            network_requests=parse_network_requests(
                item.get("network_requests", {}),
                item["burst_time"],
                network_settings,
            ),
        )

        processes.append(process)

    # Get the scheduling settings.
    config = data["configuration"]
    memory_config = data.get("memory", {})
    if not isinstance(memory_config, dict):
        raise ValueError("Memory settings must be an object")
    if not isinstance(memory_config.get("enabled", True), bool):
        raise ValueError("Memory enabled must be boolean")

    memory_manager = None

    # Validate settings without allocating frames when memory is disabled.
    for key in ("frame_count", "page_size"):
        value = memory_config.get(key, 3 if key == "frame_count" else 4)
        if isinstance(value, int) and value > 9007199254740991:
            raise ValueError(key + " exceeds the supported integer range")
    memory_settings = {
        "frame_count": memory_config.get("frame_count", 3),
        "page_size": memory_config.get("page_size", 4),
        "algorithm": memory_config.get("algorithm", "fifo"),
        "fault_latency": memory_config.get("fault_latency", 0),
    }
    MemoryManager.validate_configuration(**memory_settings)
    if memory_config.get("algorithm", "fifo") not in ("fifo", "lru"):
        raise ValueError("Memory policy must be fifo or lru")
    if memory_config.get("enabled", True):
        memory_manager = MemoryManager(**memory_settings)
    security_manager = build_security_manager(
        data.get("security"), [process.pid for process in processes]
    )
    candidate = SimulationEngine(
        processes,
        algorithm=data["algorithm"],
        quantum=config.get("time_quantum", 4),
        aging_interval=config.get("aging_interval", 4),
        context_switch=config.get("context_switch_cost", 0),
        memory_manager=memory_manager,
        device_manager=(
            DeviceManager(list(device_configs.values())) if device_configs else None
        ),
        security_manager=security_manager,
        network_manager=(
            NetworkManager(network_settings.config)
            if network_settings is not None and network_settings.enabled
            else None
        ),
        network_events=network_settings.events if network_settings else (),
        device_events=device_events,
    )

    return candidate


def read_workload_candidate() -> SimulationEngine:
    """Parse one request with the same duplicate-key rules for Start and Validate."""
    data = json.loads(
        request.get_data(as_text=True),
        object_pairs_hook=reject_duplicate_keys,
    )
    return build_simulation_candidate(data)


@app.route("/api/validate", methods=["POST"])
def validate_workload() -> Response | tuple[Response, int]:
    """Validate a disposable candidate; never inspect or replace the accepted run."""
    try:
        candidate = read_workload_candidate()
        return jsonify(
            {"valid": True, "security_enabled": candidate.security_manager is not None}
        )
    except (ValueError, TypeError, KeyError, AttributeError) as error:
        return jsonify({"error": str(error), "code": "invalid_workload"}), 400


@app.route("/api/start", methods=["POST"])
def start():
    """Replace the accepted engine only after candidate validation succeeds."""
    global engine
    try:
        candidate = read_workload_candidate()
        result = _simulation_response(candidate.results())
        engine = candidate
        return result
    except (ValueError, TypeError, KeyError, AttributeError) as error:
        return jsonify({"error": str(error)}), 400


@app.route("/api/parallel/compare", methods=["POST"])
def compare_parallel():
    """Compare 1-, 2-, and 4-core execution using a separate simulation."""
    try:
        candidate = read_workload_candidate()
        comparisons = compare_core_counts(candidate.processes)
        return _simulation_response({"comparisons": comparisons})
    except (ValueError, TypeError, KeyError, AttributeError) as error:
        return jsonify({"error": str(error), "code": "invalid_parallel_workload"}), 400


def execute_parallel_manager_requests(tasks):
    """Execute manager requests against one shared replay environment."""
    from copy import deepcopy

    workload = {}
    processes = []

    for task in tasks:

        config = deepcopy(task.manager_requests)

        for key, value in config.items():
            if key in ("process", "processes", "algorithm"):
                continue

            if key in workload and workload[key] != value:
                raise ValueError(
                    f"Conflicting shared manager configuration: {key}"
                )

            workload[key] = value

        process = dict(config.get("process", {}))
        process.update({
            "pid": task.task_id,
            "arrival_time": task.arrival_time,
            "burst_time": task.burst_time,
            "priority": task.priority,
        })
        if task.memory_address is not None:
            refs = process.setdefault("memory_references", {})
            refs.setdefault("0", task.memory_address)
        processes.append(process)

    if not processes:
        return {}

    workload["algorithm"] = "FCFS"
    workload.setdefault("configuration", {})
    workload["processes"] = processes


    if any(p.get("memory_references") for p in processes):
        workload.setdefault("memory", {
            "enabled": True,
            "frame_count": 2,
            "page_size": 4,
            "algorithm": "fifo",
            "fault_latency": 1,
        })

    return build_simulation_candidate(workload)


@app.route("/api/parallel/demo", methods=["GET"])
def load_parallel_demo():
    import json
    from pathlib import Path

    path = (
        Path(__file__).resolve().parent
        / "test_data"
        / "milestone4"
        / "parallel_integrated.json"
    )

    return jsonify(json.loads(path.read_text()))


@app.route("/api/parallel/tasks", methods=["POST"])
def run_parallel_tasks():
    try:
        data = request.get_json()

        core_count = data.get("core_count", 2)
        policy = data.get("policy", "global")
        task_configs = data["tasks"]
        resource_configs = data.get("resources", {})

        def run_simulation(cores):
            tasks = [ParallelTask(**task) for task in task_configs]

            resources = {}

            for name, config in resource_configs.items():
                if config["type"] == "mutex":
                    resources[name] = SimulatedMutex(name)
                elif config["type"] == "semaphore":
                    resources[name] = SimulatedSemaphore(
                        name, permits=config.get("permits", 1)
                    )
                else:
                    raise ValueError("Invalid resource type")

            simulation = TaskParallelSimulator(
                tasks,
                core_count=cores,
                policy=policy,
                resources=resources,
                overhead_enabled=True,
            )
            engine = execute_parallel_manager_requests(tasks)
            simulation.shared_engine = engine
            return simulation.run()

        result = run_simulation(core_count)
        baseline = run_simulation(1)

        result["speedup"] = baseline["makespan"] / result["makespan"]
        result["sequential_time"] = baseline["makespan"]
        result["parallel_time"] = result["makespan"]

        result["core_idle_time"] = [
            result["makespan"] * (1 - utilization / 100)
            for utilization in result["core_utilization"]
        ]

        result["load_imbalance"] = max(result["core_utilization"]) - min(
            result["core_utilization"]
        )

        waiting = {}
        sync_wait = 0

        for event in result["sync_events"]:
            task_id = event["task_id"]

            if event["action"] == "blocked":
                waiting[task_id] = event["time"]

            elif event["action"] == "woken" and task_id in waiting:
                sync_wait += event["time"] - waiting.pop(task_id)

        result["synchronization_wait_time"] = sync_wait
        result["efficiency"] = result["speedup"] / core_count * 100

        result["race_condition"] = race_condition_demo()
        result["deadlock"] = deadlock_demo()

        return _simulation_response(result)

    except (ValueError, TypeError, KeyError, AttributeError, RuntimeError) as error:
        return jsonify({"error": str(error)}), 400


@app.route("/api/memory/compare", methods=["POST"])
def compare_memory():
    """Compare fresh FIFO/LRU managers; fault_rate is a fraction from 0 to 1."""
    try:
        data = json.loads(
            request.get_data(as_text=True), object_pairs_hook=reject_duplicate_keys
        )
        if not isinstance(data, dict):
            raise ValueError("Memory comparison input must be an object")
        addresses = data.get("addresses")
        if not isinstance(addresses, list) or not addresses:
            raise ValueError(
                "addresses must be a nonempty list of nonnegative integers"
            )
        for address in addresses:
            if isinstance(address, bool) or not isinstance(address, int) or address < 0:
                raise ValueError("Each address must be a nonnegative integer")

        frame_count = data.get("frame_count")
        page_size = data.get("page_size")
        MemoryManager.validate_configuration(frame_count, page_size)

        # Local managers and a synthetic process keep this independent of the engine.
        process = Process("memory-comparison", 0, len(addresses))
        results = {}
        for policy in ("fifo", "lru"):
            manager = MemoryManager(frame_count, page_size, algorithm=policy)
            for address in addresses:
                manager.reference(process, address)
            metrics = manager.metrics()
            results[policy] = {
                key: metrics[key]
                for key in ("references", "hits", "faults", "evictions", "fault_rate")
            }
        return jsonify(results)
    except (ValueError, TypeError) as error:
        return jsonify({"error": str(error)}), 400


@app.route("/api/security/login", methods=["POST"])
def security_login():
    """Select an active Security Manager account as the simulated session."""
    if engine is None:
        return jsonify({"error": "Start a simulation first"}), 400
    manager = engine.security_manager
    if manager is None:
        return jsonify({"error": "Security is not enabled for this simulation"}), 400
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get("username"), str):
        return jsonify({"error": "A username is required"}), 400
    # Authentication activity belongs to the current simulation snapshot,
    # not whichever timestamp the last authorization check happened to use.
    manager.set_context(engine.current_time, engine.scenario_id)
    try:
        success = manager.login(data["username"])
    except ValueError as error:
        return jsonify({"error": str(error)}), 400
    engine._sync_security_events()
    result = engine.results()
    result["authentication_success"] = success
    if not success:
        result["error"] = "Unknown or disabled user"
    return _simulation_response(result), (200 if success else 401)


@app.route("/api/security/logout", methods=["POST"])
def security_logout():
    """End the active simulated Security Manager session."""
    if engine is None:
        return jsonify({"error": "Start a simulation first"}), 400
    manager = engine.security_manager
    if manager is None:
        return jsonify({"error": "Security is not enabled for this simulation"}), 400
    manager.set_context(engine.current_time, engine.scenario_id)
    if not manager.logout():
        return jsonify({"error": "No active security session"}), 400
    engine._sync_security_events()
    return _simulation_response(engine.results())


@app.route("/api/step", methods=["POST"])
def step():
    if engine is None:
        return jsonify({"error": "Start the simulation first"}), 400

    try:
        return _simulation_response(engine.step())
    except SimulationExecutionError as error:
        return _execution_failure(error)
    except (ValueError, TypeError, OverflowError) as error:
        return jsonify({"error": str(error)}), 400


@app.route("/api/run", methods=["POST"])
def run():
    if engine is None:
        return jsonify({"error": "Start the simulation first"}), 400

    try:
        return _simulation_response(engine.run())
    except SimulationExecutionError as error:
        return _execution_failure(error)
    except (ValueError, TypeError, OverflowError) as error:
        return jsonify({"error": str(error)}), 400


@app.route("/api/reset", methods=["POST"])
def reset():
    if engine is None:
        return jsonify({"error": "Start the simulation first"}), 400

    engine.reset()

    return _simulation_response(engine.results())


if __name__ == "__main__":
    app.run(debug=True)
