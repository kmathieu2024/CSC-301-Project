from src.managers.memory.memory_manager import MemoryManager
from src.core.process import Process, ProcessState


class ParallelSimulator:
    """Simulate FCFS execution on 1, 2, or 4 CPU cores."""

    def __init__(self, processes, core_count=1):
        if core_count not in (1, 2, 4) or isinstance(core_count, bool):
            raise ValueError("Core count must be 1, 2, or 4")

        if not processes:
            raise ValueError("At least one process is required")

        self.processes = processes
        self.core_count = core_count

    def run(self):
        # Reset process execution states.
        for process in self.processes:
            process.reset()

        # Track when each core becomes available.
        core_available = [0] * self.core_count
        core_busy = [0] * self.core_count
        timeline = []

        # FCFS order: arrival time, then process ID.
        ordered = sorted(self.processes, key=lambda p: (p.arrival_time, p.pid))

        for process in ordered:
            # Select the earliest available core.
            core_id = min(
                range(self.core_count), key=lambda core: (core_available[core], core)
            )

            start = max(process.arrival_time, core_available[core_id])

            end = start + process.burst_time

            process.state = ProcessState.TERMINATED
            process.start_time = start
            process.completion_time = end
            process.remaining_time = 0
            process.response_time = start - process.arrival_time
            process.waiting_time = start - process.arrival_time
            process.turnaround_time = end - process.arrival_time

            timeline.append(
                {"pid": process.pid, "core_id": core_id, "start": start, "end": end}
            )

            core_available[core_id] = end
            core_busy[core_id] += process.burst_time

        makespan = max(core_available)

        utilization = [100 * busy / makespan if makespan else 0 for busy in core_busy]

        throughput = len(self.processes) / makespan if makespan else 0

        return {
            "core_count": self.core_count,
            "makespan": makespan,
            "throughput": throughput,
            "core_utilization": utilization,
            "timeline": sorted(
                timeline, key=lambda event: (event["start"], event["core_id"])
            ),
        }


def compare_core_counts(processes):
    """Compare performance using 1, 2, and 4 CPU cores."""

    results = {}

    for count in (1, 2, 4):
        simulation = ParallelSimulator(processes, core_count=count)
        results[count] = simulation.run()

    baseline = results[1]["makespan"]

    for count, result in results.items():
        makespan = result["makespan"]

        speedup = baseline / makespan if makespan else 0
        efficiency = speedup / count * 100

        result["speedup"] = speedup
        result["efficiency"] = efficiency

    return results


class TaskParallelSimulator:
    """Schedule dependent tasks across multiple CPU cores."""

    def __init__(
        self,
        tasks,
        core_count=2,
        policy="global",
        resources=None,
        overhead_enabled=False,
    ):
        if type(core_count) is not int or core_count not in (1, 2, 4):
            raise ValueError("Core count must be 1, 2, or 4")

        if policy not in ("global", "partitioned"):
            raise ValueError("Invalid scheduling policy")

        if not tasks:
            raise ValueError("At least one task is required")

        self.tasks = list(tasks)
        self.core_count = core_count
        self.policy = policy
        self.overhead_enabled = overhead_enabled
        self.manager_handler = None
        self.resources = dict(resources or {})

        for task in self.tasks:
            if task.required_resource is not None:
                if task.required_resource not in self.resources:
                    raise ValueError(f"Unknown resource: {task.required_resource}")
        self.validate_dependencies()

    def validate_dependencies(self):
        ids = [task.task_id for task in self.tasks]

        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate task IDs")

        graph = {task.task_id: task.dependencies for task in self.tasks}

        visited = set()
        visiting = set()

        def visit(task_id):
            if task_id in visiting:
                raise ValueError("Circular dependency detected")

            if task_id in visited:
                return

            visiting.add(task_id)

            for dependency in graph[task_id]:
                if dependency not in graph:
                    raise ValueError("Unknown dependency")

                visit(dependency)

            visiting.remove(task_id)
            visited.add(task_id)

        for task_id in graph:
            visit(task_id)

    def run(self):
        from src.parallel.shared_clock import run_shared_clock
        from src.core.simulation import SimulationEngine

        engine = getattr(self, "shared_engine", None)

        if engine is None:
            processes = [
                Process(
                    task.task_id,
                    task.arrival_time,
                    task.burst_time,
                    memory_references=(
                        {0: task.memory_address}
                        if task.memory_address is not None
                        else {}
                    ),
                )
                for task in self.tasks
            ]

            engine = SimulationEngine(
                processes,
                memory_manager=MemoryManager(
                    frame_count=2,
                    page_size=4,
                    fault_latency=1,
                ),
            )

        return run_shared_clock(self, engine, ProcessState)
