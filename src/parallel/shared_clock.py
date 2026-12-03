"""Event-driven multicore scheduling with shared manager state."""

from collections import deque

from src.parallel.manager_bridge import (
    process_file_and_blocking_requests,
    process_device_and_network_requests,
)


def run_shared_clock(sim, engine, ProcessState):
    ordered = sorted(
        sim.tasks,
        key=lambda t: (t.arrival_time, t.task_id),
    )

    for task in ordered:
        task.reset()

    processes = {p.pid: p for p in engine.processes}
    owners = {
        t.task_id: i % sim.core_count
        for i, t in enumerate(ordered)
    }

    running = {}
    entry_duration = {}
    completed = set()
    started = set()
    held = set()
    grants = set()
    sync_blocked = set()

    timeline = []
    sync_events = []
    overhead_events = []
    memory_events = []
    bus_events = []

    bus_queue = deque()
    bus_active = None

    busy = [0] * sim.core_count
    useful = [0] * sim.core_count
    manager_delay = [0] * sim.core_count

    total_overhead = 0
    sync_contention = 0
    memory_contention = 0

    def sync_event(task, action):
        sync_events.append({
            "time": engine.current_time,
            "task_id": task.task_id,
            "action": action,
            "resource": task.required_resource,
        })

    def schedule(core, task, duration, phase):
        now = engine.current_time
        end = now + duration
        running[core] = (task, end, phase)
        busy[core] += duration

        if phase == "cpu":
            useful[core] += duration

        previous = next(
            (e for e in reversed(timeline)
             if e["core_id"] == core),
            None,
        )

        if (
            previous
            and previous["pid"] == task.task_id
            and previous["end"] == now
        ):
            previous["end"] = end
        else:
            timeline.append({
                "pid": task.task_id,
                "core_id": core,
                "start": now,
                "end": end,
            })

    def release_core(core, task, process):
        running.pop(core, None)
        engine.scheduler.on_cpu_stop(process)
        task.state = process.state

    def finish(core, task, process):
        now = engine.current_time
        release_core(core, task, process)

        task.state = ProcessState.TERMINATED
        task.remaining_time = 0
        task.completion_time = now

        process.state = ProcessState.TERMINATED
        process.completion_time = now
        process.turnaround_time = now - process.arrival_time
        process.waiting_time = (
            process.turnaround_time
            - process.burst_time
            - process.blocked_time
        )

        if engine.memory_manager is not None:
            engine.memory_manager.release(process)
            engine._record_memory_occupancy(
                "release", process.pid
            )

        if task.task_id in held:
            held.remove(task.task_id)
            resource = sim.resources[task.required_resource]
            next_task = resource.release(task.task_id)
            sync_event(task, "release")

            if next_task is not None:
                grants.add(next_task)

        completed.add(task.task_id)
        engine.completed += 1

    def cpu_step(core, task):
        process = processes[task.task_id]

        if process.remaining_time <= 0:
            finish(core, task, process)
            return

        if process_file_and_blocking_requests(
            engine, process
        ):
            release_core(core, task, process)
            return

        executed = (
            process.burst_time - process.remaining_time
        )
        key = (process.pid, executed)

        if (
            executed in process.memory_references
            and key not in engine._memory_done
        ):
            process.state = ProcessState.WAITING

            bus_queue.append((
                task,
                process,
                key,
                engine.current_time,
            ))

            release_core(core, task, process)
            return

        if process_device_and_network_requests(
            engine, process
        ):
            release_core(core, task, process)
            return

        offsets = []

        for requests in (
            process.file_requests,
            process.blocking_requests,
            process.memory_references,
            process.device_requests,
            process.network_requests,
        ):
            offsets.extend(
                offset for offset in requests
                if offset > executed
            )

        duration = process.remaining_time

        if offsets:
            duration = min(
                duration,
                min(offsets) - executed,
            )

        schedule(core, task, duration, "cpu")

    while len(completed) < len(ordered):
        now = engine.current_time
        engine.check_arrivals()

        # Finish memory service before starting another request.
        if bus_active and bus_active[0] <= now:
            bus_active = None

        # Finish CPU segments and execute requests at their offsets.
        for core, entry in list(running.items()):
            task, end, phase = entry

            if end != now:
                continue

            process = processes[task.task_id]
            del running[core]

            if phase == "cpu":
                process.remaining_time -= entry_duration.pop(core)
                task.remaining_time = process.remaining_time

            cpu_step(core, task)

            if core in running:
                entry_duration[core] = (
                    running[core][1] - now
                )

        # Dispatch tasks to every available core.
        # Repeat when a task immediately blocks and frees a core.
        while True:
            dispatched = False

            for core in range(sim.core_count):
                if core in running:
                    continue

                for task in sorted(
                    ordered,
                    key=lambda t: (
                        t.priority,
                        t.arrival_time,
                        t.task_id,
                    ),
                ):
                    pid = task.task_id
                    process = processes[pid]

                    if process.state != ProcessState.READY:
                        continue

                    if not all(
                        dep in completed
                        for dep in task.dependencies
                    ):
                        continue

                    if (
                        sim.policy == "partitioned"
                        and owners[pid] != core
                    ):
                        continue

                    if task.required_resource and pid not in held:
                        resource = sim.resources[
                            task.required_resource
                        ]

                        if pid in grants:
                            grants.remove(pid)
                            acquired = True
                        else:
                            acquired = resource.acquire(pid)

                        if not acquired:
                            if pid not in sync_blocked:
                                sync_blocked.add(pid)
                                sync_event(task, "blocked")
                            continue

                        held.add(pid)

                        if pid in sync_blocked:
                            sync_blocked.remove(pid)
                            sync_event(task, "woken")

                        sync_event(task, "acquire")

                    engine.scheduler.on_dispatch(process, now)

                    process.state = ProcessState.RUNNING
                    task.state = ProcessState.RUNNING
                    task.assigned_core = core

                    if pid not in started:
                        started.add(pid)
                        task.start_time = now
                        process.start_time = now
                        process.response_time = (
                            now - process.arrival_time
                        )

                        creation = int(sim.overhead_enabled)
                        scheduling = int(sim.overhead_enabled)

                        synchronization = (
                            2 if sim.overhead_enabled
                            and task.required_resource else 0
                        )

                        communication = (
                            len(task.dependencies)
                            if sim.overhead_enabled else 0
                        )

                        contention = (
                            sum(
                                1 for active, _, _ in running.values()
                                if task.required_resource
                                and active.required_resource
                                == task.required_resource
                            )
                            if sim.overhead_enabled else 0
                        )

                        cost = (
                            creation + scheduling
                            + synchronization
                            + communication + contention
                        )

                        total_overhead += cost
                        sync_contention += contention

                        overhead_events.append({
                            "task_id": pid,
                            "core_id": core,
                            "creation": creation,
                            "scheduling": scheduling,
                            "synchronization": synchronization,
                            "communication": communication,
                            "memory_contention": 0,
                            "synchronization_contention": contention,
                            "total": cost,
                        })

                        if cost:
                            schedule(core, task, cost, "overhead")
                        else:
                            cpu_step(core, task)
                    else:
                        cpu_step(core, task)

                    if core in running:
                        entry_duration[core] = (
                            running[core][1] - now
                        )

                    dispatched = True
                    break

            engine.check_arrivals()

            if not dispatched:
                break

        # One shared FIFO memory service channel.
        if bus_active is None and bus_queue:
            task, process, key, requested = bus_queue.popleft()

            address = process.memory_references[key[1]]
            translation = engine.memory_manager.reference(
                process, address
            )

            wait = now - requested
            duration = 1 + translation.latency

            memory_contention += wait
            process.blocked_time += wait

            engine._memory_done.add(key)
            engine._block_process(process, duration)

            bus_active = (now + duration, process.pid)

            bus_events.append({
                "task_id": task.task_id,
                "request_time": requested,
                "service_start": now,
                "service_end": now + duration,
                "waiting_time": wait,
            })

            memory_events.append({
                "time": now,
                "task_id": task.task_id,
                "address": address,
                "page_fault": translation.fault,
                "frame": translation.frame,
                "contention": wait,
                "fault_latency": translation.latency,
            })

            if translation.fault:
                engine._record_memory_occupancy(
                    "replacement" if translation.evicted
                    else "allocation",
                    process.pid,
                )

        if len(completed) == len(ordered):
            break

        upcoming = [
            end for _, end, _ in running.values()
        ]

        if engine.event_queue:
            upcoming.append(engine.event_queue[0][0])

        if bus_active:
            upcoming.append(bus_active[0])

        if not upcoming:
            raise RuntimeError("No runnable tasks or pending events")

        engine.advance_time(min(upcoming) - now)

    makespan = engine.current_time
    engine.timeline = timeline

    snapshot = engine.results()

    manager_events = []

    for task in ordered:
        process = processes[task.task_id]
        manager_delay[task.assigned_core] += process.blocked_time

        if task.manager_requests:
            manager_events.append({
                "task_id": task.task_id,
                "time": task.start_time,
                "latency": process.blocked_time,
                "file_tree": snapshot.get("file_tree"),
                "security_events": snapshot.get(
                    "security_events", []
                ),
                "device_outcomes": snapshot.get(
                    "device_outcomes", {}
                ),
                "network_outcomes": snapshot.get(
                    "network_outcomes", {}
                ),
                "manager_scope": "shared_clock",
            })

    return {
        "core_count": sim.core_count,
        "policy": sim.policy,
        "makespan": makespan,
        "throughput": len(ordered) / makespan,
        "timeline": sorted(
            timeline,
            key=lambda e: (e["start"], e["core_id"]),
        ),
        "sync_events": sync_events,
        "overhead_events": overhead_events,
        "memory_events": memory_events,
        "memory_bus_events": bus_events,
        "memory_bus_policy": "FIFO",
        "memory_bus_service_time": 1,
        "manager_events": manager_events,
        "manager_timing_model": "shared_clock",
        "manager_service_time": sum(
            p.blocked_time for p in processes.values()
        ),
        "core_manager_delay": manager_delay,
        "total_overhead": total_overhead,
        "memory_contention_time": memory_contention,
        "synchronization_contention_time": sync_contention,
        "memory_metrics": (
            engine.memory_manager.metrics()
            if engine.memory_manager else {}
        ),
        "core_utilization": [
            100 * b / makespan for b in busy
        ],
        "core_useful_utilization": [
            100 * b / makespan for b in useful
        ],
        "resource_states": {
            name: dict(vars(resource))
            for name, resource in sim.resources.items()
        },
        "task_states": [
            {
                "task_id": task.task_id,
                "parent_job_id": task.parent_job_id,
                "priority": task.priority,
                "state": task.state.value,
                "assigned_core": task.assigned_core,
                "start_time": task.start_time,
                "completion_time": task.completion_time,
                "dependencies": task.dependencies,
            }
            for task in sim.tasks
        ],
        "manager_timeline": engine.events,
    }
