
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
    latestParallelResult = null;
    parallelExport.disabled = true;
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


let latestParallelResult = null;

const parallelControls = document.createElement("div");
parallelControls.style.display = "flex";
parallelControls.style.flexWrap = "wrap";
parallelControls.style.gap = "12px";
parallelControls.style.margin = "12px 0";

const parallelUpload = document.createElement("input");
parallelUpload.type = "file";
parallelUpload.accept = ".json,application/json";
parallelUpload.id = "parallel-workload-upload";

const uploadLabel = document.createElement("label");
uploadLabel.htmlFor = parallelUpload.id;
uploadLabel.textContent = "Upload Parallel Workload";

const parallelExport = document.createElement("button");
parallelExport.type = "button";
parallelExport.className = "primary";
parallelExport.textContent = "Export Parallel Results";
parallelExport.disabled = true;

const parallelReset = document.createElement("button");
parallelReset.type = "button";
parallelReset.className = "memory-secondary";
parallelReset.textContent = "Reset Results";

parallelControls.append(
    uploadLabel,
    parallelUpload,
    parallelExport,
    parallelReset
);

taskInput.before(parallelControls);

parallelUpload.addEventListener("change", async () => {
    if (taskRun.disabled) return;

    try {
        const file = parallelUpload.files[0];
        if (!file) return;

        const data = JSON.parse(await file.text());

        if (!Array.isArray(data.tasks) || !data.tasks.length) {
            throw new Error("Workload must contain a nonempty tasks array.");
        }

        if (data.core_count !== undefined &&
            ![1, 2, 4].includes(data.core_count)) {
            throw new Error("Core count must be 1, 2 or 4.");
        }

        if (data.policy !== undefined &&
            !["global", "partitioned"].includes(data.policy)) {
            throw new Error("Invalid scheduling policy.");
        }

        clearAdvancedParallelResults();

        taskInput.value = JSON.stringify(data, null, 4);
        taskInput.dispatchEvent(new Event("input"));

        if (data.core_count) {
            document.getElementById("parallel-core-count").value =
                data.core_count;
        }

        if (data.policy) {
            document.getElementById("parallel-policy").value =
                data.policy;
        }

        taskStatus.textContent = "Parallel workload loaded.";
    } catch (error) {
        taskStatus.textContent = `Upload error: ${error.message}`;
    } finally {
        parallelUpload.value = "";
    }
});

parallelExport.addEventListener("click", () => {
    if (!latestParallelResult) return;

    const blob = new Blob(
        [JSON.stringify(latestParallelResult, null, 2)],
        {type: "application/json"}
    );

    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "parallel-results.json";
    link.click();
    URL.revokeObjectURL(url);
});

parallelReset.addEventListener("click", () => {
    if (taskRun.disabled) return;
    clearAdvancedParallelResults();
    taskStatus.textContent = "Parallel results cleared.";
});

const parallelDemoButton = document.createElement("button");
parallelDemoButton.type = "button";
parallelDemoButton.className = "primary";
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
        taskInput.dispatchEvent(new Event("input"));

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
    taskInput.disabled = true;
    parallelUpload.disabled = true;
    parallelReset.disabled = true;
    parallelDemoButton.disabled = true;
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
    `CPU Completion: ${result.cpu_completion_time}`,
    `Pending Manager Completion Time: ${result.manager_drain_time}`,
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


        function appendTable(title, headers, rows) {
            const heading = document.createElement("h3");
            heading.textContent = title;

            const wrapper = document.createElement("div");
            wrapper.className = "table-container";

            const table = document.createElement("table");
            const header = table.createTHead().insertRow();

            for (const label of headers) {
                const th = document.createElement("th");
                th.scope = "col";
                th.textContent = label;
                header.appendChild(th);
            }

            const body = table.createTBody();

            for (const values of rows) {
                const row = body.insertRow();

                for (const value of values) {
                    row.insertCell().textContent = value ?? "—";
                }
            }

            wrapper.appendChild(table);
            metrics.append(heading, wrapper);
        }

        appendTable(
            "Task-Specific Manager Results",
            ["Task", "Blocked Time", "Device Outcomes",
             "Network Outcomes", "File Operations"],
            (result.manager_events || []).map(event => [
                event.task_id,
                event.latency,
                Object.keys(event.device_outcomes || {}).length,
                Object.keys(event.network_outcomes || {}).length,
                (event.file_events || []).length
            ])
        );

        const shared = result.shared_manager_results || {};

        appendTable(
            "Shared Device Outcomes",
            ["Task", "Device", "Outcome", "Time"],
            Object.values(shared.device_outcomes || {}).map(item => [
                item.pid,
                item.device_id,
                item.outcome,
                item.timestamp
            ])
        );

        appendTable(
            "Shared Network Outcomes",
            ["Task", "Packet", "Outcome", "Time"],
            Object.values(shared.network_outcomes || {}).map(item => [
                item.pid,
                item.packet_id,
                item.outcome,
                item.timestamp
            ])
        );

        appendTable(
            "Shared File Operations",
            ["Time", "Task", "Action", "Outcome", "Message"],
            (result.manager_timeline || [])
                .filter(event => event.manager === "file")
                .map(event => [
                    event.timestamp,
                    event.entity_id,
                    event.action,
                    event.outcome,
                    event.message
                ])
        );

        const sharedDetails = document.createElement("details");
        const summary = document.createElement("summary");
        summary.textContent = "Complete Shared Manager State";

        const details = document.createElement("pre");
        details.style.whiteSpace = "pre-wrap";
        details.textContent = JSON.stringify(shared, null, 2);

        sharedDetails.append(summary, details);
        metrics.appendChild(sharedDetails);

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


        parallelBar(metrics, "Synchronization Contention (Waiting Time)",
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
            `Resources: ${(result.deadlock.resources || []).join(", ")}`,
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

        latestParallelResult = {
            workload,
            result,
            comparisons: advancedComparisons
        };

        parallelExport.disabled = false;
        taskStatus.textContent = "Simulation completed successfully.";

    } catch (error) {
        clearAdvancedParallelResults();
        taskStatus.textContent = `Error: ${error.message}`;
    } finally {
        taskRun.disabled = false;
        taskInput.disabled = false;
        parallelUpload.disabled = false;
        parallelReset.disabled = false;
        parallelDemoButton.disabled = false;
    }
});

(function initializeTaskEditor() {
    const editor = document.createElement("details");
    const summary = document.createElement("summary");
    summary.textContent = "Advanced JSON Configuration";
    editor.appendChild(summary);

    taskInput.before(editor);
    editor.appendChild(taskInput);

    const panel = document.createElement("div");
    panel.className = "parallel-task-editor";
    editor.before(panel);

    panel.innerHTML = `
        <h3>Task Information</h3>
        <form id="parallel-task-form">
            <div class="parallel-fields">
                <label>Task ID
                    <input name="task_id" required>
                </label>
                <label>Parent Job
                    <input name="parent_job_id" value="J1" required>
                </label>
                <label>Arrival Time
                    <input name="arrival_time" type="number" min="0" value="0" required>
                </label>
                <label>CPU Burst
                    <input name="burst_time" type="number" min="1" value="4" required>
                </label>
                <label>Priority
                    <input name="priority" type="number" min="1" value="1" required>
                </label>
                <label>Dependencies
                    <input name="dependencies" placeholder="T1, T2">
                </label>
                <label>Shared Resource
                    <input name="required_resource" placeholder="Optional">
                </label>
                <label>Resource Type
                    <select name="resource_type">
                        <option value="mutex">Mutex</option>
                        <option value="semaphore">Semaphore</option>
                    </select>
                </label>
                <label>Memory Address
                    <input name="memory_address" type="number" min="0" placeholder="Optional">
                </label>
            </div>
            <button type="submit" class="primary">Add Task</button>
            <button type="button" id="parallel-cancel-edit">Cancel Edit</button>
        </form>
        <div class="table-container">
            <table>
                <thead><tr>
                    <th>Task</th><th>Job</th><th>Arrival</th>
                    <th>Burst</th><th>Priority</th>
                    <th>Dependencies</th><th>Resource</th><th>Actions</th>
                </tr></thead>
                <tbody id="parallel-task-rows"></tbody>
            </table>
        </div>
    `;

    const form = panel.querySelector("form");
    const body = panel.querySelector("tbody");
    const submit = form.querySelector('[type="submit"]');
    let editing = null;

    function workload() {
        return JSON.parse(taskInput.value);
    }

    function resetForm() {
        editing = null;
        form.reset();
        submit.textContent = "Add Task";
    }

    function save(data) {
        taskInput.value = JSON.stringify(data, null, 4);
        clearAdvancedParallelResults();
        render();
    }

    function render() {
        body.replaceChildren();

        let data;
        try {
            data = workload();
        } catch {
            return;
        }

        (data.tasks || []).forEach((task, index) => {
            const row = body.insertRow();

            [
                task.task_id,
                task.parent_job_id,
                task.arrival_time,
                task.burst_time,
                task.priority ?? 1,
                (task.dependencies || []).join(", "),
                task.required_resource || "—"
            ].forEach(value => {
                row.insertCell().textContent = value;
            });

            const actions = row.insertCell();

            const edit = document.createElement("button");
            edit.type = "button";
            edit.textContent = "Edit";

            edit.onclick = () => {
                if (taskRun.disabled) return;
                editing = index;

                Object.keys(task).forEach(key => {
                    if (form.elements[key]) {
                        form.elements[key].value =
                            Array.isArray(task[key])
                            ? task[key].join(", ")
                            : task[key] ?? "";
                    }
                });

                form.elements.priority.value = task.priority ?? 1;
                form.elements.dependencies.value =
                    (task.dependencies || []).join(", ");
                form.elements.required_resource.value =
                    task.required_resource || "";
                form.elements.memory_address.value =
                    task.memory_address ?? "";
                form.elements.resource_type.value =
                    data.resources?.[task.required_resource]?.type || "mutex";

                submit.textContent = "Save Task";
            };

            const remove = document.createElement("button");
            remove.type = "button";
            remove.textContent = "Remove";

            remove.onclick = () => {
                if (taskRun.disabled) return;

                const current = workload();

                if (current.tasks.some(item =>
                    (item.dependencies || []).includes(task.task_id))) {
                    taskStatus.textContent =
                        "Remove dependent task references first.";
                    return;
                }

                current.tasks.splice(index, 1);
                resetForm();
                save(current);
            };

            actions.append(edit, remove);
        });
    }

    form.addEventListener("submit", event => {
        event.preventDefault();
        if (taskRun.disabled) return;

        try {
            const data = workload();
            const fields = new FormData(form);

            const task = {
                ...(editing === null ? {} : data.tasks[editing]),
                task_id: fields.get("task_id").trim(),
                parent_job_id: fields.get("parent_job_id").trim(),
                arrival_time: Number(fields.get("arrival_time")),
                burst_time: Number(fields.get("burst_time")),
                priority: Number(fields.get("priority")),
                dependencies: fields.get("dependencies")
                    .split(",").map(value => value.trim()).filter(Boolean)
            };

            if (!task.task_id || !task.parent_job_id) {
                throw new Error("Task and job IDs are required.");
            }

            if (data.tasks.some((item, index) =>
                index !== editing && item.task_id === task.task_id)) {
                throw new Error("Duplicate task ID.");
            }

            if (editing !== null &&
                data.tasks[editing].task_id !== task.task_id) {
                throw new Error("Task IDs cannot be renamed during editing.");
            }

            const resource = fields.get("required_resource").trim();

            if (resource) {
                task.required_resource = resource;
                data.resources ||= {};
                const resourceType = fields.get("resource_type");

                if (data.resources[resource]?.type !== resourceType) {
                    data.resources[resource] = {
                        type: resourceType
                    };
                }
            } else {
                delete task.required_resource;
            }

            const address = fields.get("memory_address");

            if (address !== "") {
                task.memory_address = Number(address);
            } else {
                delete task.memory_address;
            }

            if (editing === null) {
                data.tasks.push(task);
            } else {
                data.tasks[editing] = task;
            }

            save(data);
            resetForm();
            taskStatus.textContent = "Task configuration updated.";
        } catch (error) {
            taskStatus.textContent = error.message;
        }
    });

    panel.querySelector("#parallel-cancel-edit")
        .addEventListener("click", resetForm);

    taskInput.addEventListener("input", () => {
        clearAdvancedParallelResults();
        resetForm();
        render();
        taskStatus.textContent =
            "Configuration changed. Run simulation to refresh results.";
    });

    render();
})();
