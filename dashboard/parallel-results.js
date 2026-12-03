
const parallelButton = document.getElementById("parallel-compare-button");
const parallelStatus = document.getElementById("parallel-status");
const parallelResultsBody = document.getElementById("parallel-results-body");

parallelButton.addEventListener("click", async () => {
    parallelButton.disabled = true;
    parallelStatus.textContent = "Running parallel comparison...";
    parallelResultsBody.replaceChildren();

    try {
        const workload = collectSimulationInput();

        const response = await fetch("/api/parallel/compare", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify(workload)
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Parallel comparison failed.");
        }

        for (const cores of [1, 2, 4]) {
            const result = data.comparisons[String(cores)];
            const row = document.createElement("tr");

            const values = [
                    cores,
                    result.makespan,
                    result.speedup.toFixed(2) + "x",
                    result.efficiency.toFixed(2) + "%",
                    result.throughput.toFixed(3),
                    result.core_utilization
                        .map(value => value.toFixed(1) + "%")
                        .join(", ")
            ];

            for (const value of values) {
                const cell = document.createElement("td");
                cell.textContent = value;
                row.appendChild(cell);
            }

            parallelResultsBody.appendChild(row);
        }

        parallelStatus.textContent = "Parallel comparison completed successfully.";

    } catch (error) {
        parallelStatus.textContent = "Error: " + error.message;
    } finally {
        parallelButton.disabled = false;
    }
});
const taskInput = document.getElementById("parallel-task-input");
const taskRun = document.getElementById("parallel-task-run");
const taskStatus = document.getElementById("parallel-task-status");

taskInput.value = JSON.stringify({
    tasks: [
        {
            task_id: "T1",
            parent_job_id: "J1",
            arrival_time: 0,
            burst_time: 4,
            required_resource: "shared"
        },
        {
            task_id: "T2",
            parent_job_id: "J1",
            arrival_time: 0,
            burst_time: 2,
            required_resource: "shared"
        },
        {
            task_id: "T3",
            parent_job_id: "J1",
            arrival_time: 0,
            burst_time: 3,
            dependencies: ["T1"]
        }
    ],
    resources: {
        shared: { type: "mutex" }
    }
}, null, 4);

function parallelOutput(id, lines) {
    const container = document.getElementById(id);
    container.replaceChildren();

    lines.forEach(line => {
        const p = document.createElement("p");
        p.textContent = line;
        container.appendChild(p);
    });
}

function parallelBar(container, label, value, maximum, suffix = "") {
    const row = document.createElement("div");
    row.className = "parallel-bar-row";

    const text = document.createElement("p");
    text.textContent = `${label}: ${value.toFixed(2)}${suffix}`;

    const track = document.createElement("div");
    track.className = "parallel-bar-track";

    const bar = document.createElement("div");
    bar.className = "parallel-bar-fill";
    bar.style.width = `${maximum > 0 ? value / maximum * 100 : 0}%`;

    track.appendChild(bar);
    row.append(text, track);
    container.appendChild(row);
}

function parallelOutputNotice(container) {
    const notice = document.createElement("p");
    notice.textContent =
        "Model: shared-clock multicore simulation. " +
        "Blocked tasks release their cores. Memory requests use FIFO service. " +
        "Scheduling uses priority, arrival time, and task ID tie-breaking.";
    container.appendChild(notice);
}

function clearAdvancedParallelResults() {
    [
        "parallel-task-metrics",
        "parallel-gantt",
        "parallel-dependencies",
        "parallel-utilization",
        "parallel-sync-events",
        "parallel-race",
        "parallel-deadlock"
    ].forEach(id => {
        document.getElementById(id)?.replaceChildren();
    });
}

const parallelDemoButton = document.createElement("button");
parallelDemoButton.type = "button";
parallelDemoButton.id = "parallel-demo-load";
parallelDemoButton.textContent = "Load Integrated Parallel Scenario";

taskInput.before(parallelDemoButton);

parallelDemoButton.addEventListener("click", async () => {
    parallelDemoButton.disabled = true;
    clearAdvancedParallelResults();

    try {
        const response = await fetch("/api/parallel/demo");
        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Unable to load scenario.");
        }

        taskInput.value = JSON.stringify(data, null, 4);

        if (data.core_count) {
            document.getElementById("parallel-core-count").value =
                data.core_count;
        }

        if (data.policy) {
            document.getElementById("parallel-policy").value =
                data.policy;
        }

        taskStatus.textContent =
            "Integrated scenario loaded. Click Run to simulate.";
    } catch (error) {
        taskStatus.textContent = `Error: ${error.message}`;
    } finally {
        parallelDemoButton.disabled = false;
    }
});

taskRun.addEventListener("click", async () => {
    clearAdvancedParallelResults();
    taskRun.disabled = true;
    taskStatus.textContent = "Running simulation...";

    try {
        const workload = JSON.parse(taskInput.value);

        workload.core_count = Number(
            document.getElementById("parallel-core-count").value
        );

        workload.policy =
            document.getElementById("parallel-policy").value;

        const response = await fetch("/api/parallel/tasks", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify(workload)
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.error);
        }

        parallelOutput("parallel-task-metrics", [
    `Sequential Time: ${result.sequential_time}`,
    `Parallel Time: ${result.parallel_time}`,
    `Throughput: ${result.throughput.toFixed(3)}`,
    `Speedup: ${result.speedup.toFixed(2)}x`,
    `Efficiency: ${result.efficiency.toFixed(2)}%`,
    `CPU Load Imbalance: ${result.load_imbalance.toFixed(2)} percentage points`,
    `Synchronization Waiting Time: ${result.synchronization_wait_time}`,
    ...result.core_idle_time.map((time, core) =>
        `Core ${core} Idle Time: ${time.toFixed(2)}`
    )
]);

        const metrics = document.getElementById("parallel-task-metrics");

        for (const task of result.task_states || []) {
            const row = document.createElement("p");
            row.textContent =
                `${task.task_id} | Core ${task.assigned_core} | ` +
                `${task.state} | Completed: ${task.completion_time}`;
            metrics.appendChild(row);
        }

        for (const [name, state] of Object.entries(
            result.resource_states || {}
        )) {
            const row = document.createElement("p");
            row.textContent =
                `Resource ${name}: ${JSON.stringify(state)}`;
            metrics.appendChild(row);
        }


        for (const event of result.manager_events || []) {
            const details = document.createElement("pre");

            details.style.whiteSpace = "pre-wrap";

            details.textContent =
                `Manager Results: ${event.task_id}\n` +
                JSON.stringify(event, null, 2);

            metrics.appendChild(details);
        }


        if (result.memory_metrics) {
            const memorySummary = document.createElement("p");

            memorySummary.textContent =
                `Memory References: ${result.memory_metrics.references} | ` +
                `Page Faults: ${result.memory_metrics.faults} | ` +
                `Evictions: ${result.memory_metrics.evictions}`;

            metrics.appendChild(memorySummary);
        }


        parallelBar(metrics, "Total Overhead",
            result.total_overhead,
            Math.max(1, result.total_overhead), " units");

        parallelBar(metrics, "Memory Bus Contention",
            result.memory_contention_time,
            Math.max(1, result.total_overhead), " units");


        parallelBar(metrics, "Synchronization Contention",
            result.synchronization_contention_time,
            Math.max(1, result.total_overhead), " units");

        parallelBar(metrics, "Manager Service Delay",
            result.manager_service_time,
            Math.max(1, result.manager_service_time), " units");

        parallelOutputNotice(metrics);

        parallelBar(metrics, "Speedup", result.speedup,
            Math.max(result.core_count, result.speedup), "x");

        parallelBar(metrics, "Efficiency",
            result.efficiency, Math.max(100, result.efficiency), "%");

        const gantt = document.getElementById("parallel-gantt");
        gantt.replaceChildren();

        const timeAxis = document.createElement("div");

timeAxis.style.display = "flex";
timeAxis.style.justifyContent = "space-between";
timeAxis.style.marginBottom = "10px";

for (let i = 0; i <= 5; i++) {
    const tick = document.createElement("span");

    tick.textContent = (result.makespan * i / 5).toFixed(1);

    timeAxis.appendChild(tick);
}

gantt.appendChild(timeAxis);

        for (let core = 0; core < result.core_count; core++) {
            const label = document.createElement("p");
            label.textContent = `Core ${core}`;

            const track = document.createElement("div");
            track.className = "parallel-gantt-track";

            result.timeline
                .filter(event => event.core_id === core)
                .forEach(event => {
                    const block = document.createElement("div");
                    block.className = "parallel-gantt-block";

                    block.style.left =
                        `${event.start / result.makespan * 100}%`;

                    block.style.width =
                        `${(event.end - event.start) / result.makespan * 100}%`;

                    block.textContent = event.pid;
                    block.title =
                        `${event.pid}: ${event.start} - ${event.end}`;

                    track.appendChild(block);
                });

            gantt.append(label, track);
        }

        const dependencyGraph =
    document.getElementById("parallel-dependencies");

dependencyGraph.replaceChildren();

workload.tasks.forEach(task => {
    const row = document.createElement("div");

    row.style.display = "flex";
    row.style.alignItems = "center";
    row.style.gap = "12px";
    row.style.marginBottom = "12px";
    row.style.flexWrap = "wrap";

    function createNode(id) {
        const node = document.createElement("span");
        node.textContent = id;
        node.style.padding = "10px 18px";
        node.style.background = "#6366f1";
        node.style.color = "white";
        node.style.borderRadius = "6px";
        return node;
    }

    if (task.dependencies?.length) {
        task.dependencies.forEach(dep => {
            row.appendChild(createNode(dep));
        });

        const arrow = document.createElement("span");
        arrow.textContent = "→";
        arrow.style.fontSize = "24px";
        row.appendChild(arrow);
    }

    row.appendChild(createNode(task.task_id));
    dependencyGraph.appendChild(row);
});

        const utilization =
            document.getElementById("parallel-utilization");

        utilization.replaceChildren();

        result.core_utilization.forEach((value, core) => {
            parallelBar(utilization,
                `Core ${core} Utilization`, value, 100, "%");

            parallelBar(utilization,
                `Core ${core} Useful CPU`,
                result.core_useful_utilization[core], 100, "%");
        });

        parallelOutput("parallel-sync-events",
            result.sync_events.length
                ? result.sync_events.map(event =>
                    `Time ${event.time}: ${event.task_id} — ${event.action} (${event.resource})`
                )
                : ["No synchronization events."]
        );

        parallelOutput("parallel-race", [
            `Expected: ${result.race_condition.expected}`,
            `Without lock: ${result.race_condition.without_lock}`,
            `With lock: ${result.race_condition.with_lock}`,
            `Race detected: ${result.race_condition.race_detected}`
        ]);

        parallelOutput("parallel-deadlock", [
            `Deadlock detected: ${result.deadlock.deadlock_detected}`,
            `Cycle: ${result.deadlock.initial_cycle.join(" → ")}`,
            `Resolved: ${result.deadlock.resolved}`
        ]);

        
        const advancedComparisons = await Promise.all(
            [1, 2, 4].map(async cores => {
                const response = await fetch("/api/parallel/tasks", {
                    method: "POST",
                    headers: {"Content-Type": "application/json"},
                    body: JSON.stringify({
                        ...workload,
                        core_count: cores
                    })
                });

                const data = await response.json();

                if (!response.ok) {
                    throw new Error(data.error);
                }

                return data;
            })
        );

        const comparisonTitle = document.createElement("h3");
        comparisonTitle.textContent = "Advanced Multicore Comparison";
        metrics.appendChild(comparisonTitle);

        for (const comparison of advancedComparisons) {
            parallelBar(
                metrics,
                `${comparison.core_count} Core Speedup`,
                comparison.speedup,
                Math.max(4, ...advancedComparisons.map(r => r.speedup)),
                "x"
            );

            parallelBar(
                metrics,
                `${comparison.core_count} Core Efficiency`,
                comparison.efficiency,
                Math.max(100, ...advancedComparisons.map(r => r.efficiency)),
                "%"
            );
        }

        taskStatus.textContent = "Simulation completed successfully.";

    } catch (error) {
        clearAdvancedParallelResults();
        taskStatus.textContent = `Error: ${error.message}`;
    } finally {
        taskRun.disabled = false;
    }
});