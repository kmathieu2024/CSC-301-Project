function showPage(pageId, button) {

    const pages = document.querySelectorAll(".page");

    pages.forEach(page => {
        page.classList.remove("active-page");
    });

    document.getElementById(pageId).classList.add("active-page");


    const buttons = document.querySelectorAll(".sidebar .nav");

    buttons.forEach(btn => {
        const current = btn === button;
        btn.classList.toggle("active", current);
        if (current) {
            btn.setAttribute("aria-current", "page");
        } else {
            btn.removeAttribute("aria-current");
        }
    });
}

const algorithmSelect = document.getElementById("algorithm");

function updateConfigurationFields() {
    const selectedAlgorithm = algorithmSelect.value;

    document.getElementById("quantum-field").hidden =
        selectedAlgorithm !== "RR";

    document.getElementById("aging-field").hidden =
        selectedAlgorithm !== "PRIORITY";
}

algorithmSelect.addEventListener("change", updateConfigurationFields);

updateConfigurationFields();

// Store the processes entered by the user.
const processes = [];
let workloadImportGeneration = 0;

function invalidateWorkloadImports() {
    workloadImportGeneration += 1;
}

const workloadEditorFields = [
    '#process input', '#process select',
    '#file-request-form input', '#file-request-form textarea', '#file-request-form select',
    '#memory-enabled', '#memory-policy', '#memory-frame-count', '#memory-page-size',
    '#memory-fault-latency', '#reference-form input', '#reference-form select',
    '#device form input', '#device form select', '#network form input',
    '#network form select', '#security-config'
].join(", ");
// Draft edits count too. Result filters and independent comparisons do not edit
// the workload, so they must not invalidate an otherwise current import.
for (const type of ["input", "change"]) document.addEventListener(type, event => {
    if (event.target.matches(workloadEditorFields)) invalidateWorkloadImports();
}, true);

// These actions populate/reset drafts without input/change events. Accepted
// Save/Remove actions already invalidate through inputChanged; navigation and
// read-only controls are deliberately excluded. Programmatic import resets do
// not emit clicks, so they cannot invalidate their own validated transaction.
const editorDraftActions = [
    '#file-request-table-body button[aria-label^="Edit "]',
    '#reference-table-body button[aria-label^="Edit "]',
    '#network table button[aria-label^="Edit "]',
    '#device-config-body button[aria-label^="Edit "]',
    '#device-input-body button[aria-label^="Edit "]',
    '#device-event-body button[aria-label^="Edit "]', '#device-event-clear',
    '#file-request-cancel', '#reference-cancel',
    '#device-clear-draft', '#device-request-clear-draft',
    '#network form button[id$="-clear"]',
    '#process-form button[type="reset"]', '#file-request-form button[type="reset"]',
    '#reference-form button[type="reset"]', '#device form button[type="reset"]',
    '#network form button[type="reset"]'
].join(", ");
document.addEventListener("click", event => {
    const action = event.target.closest(editorDraftActions);
    if (action && !action.disabled && !busy) invalidateWorkloadImports();
}, true);

// Failed submissions also change draft validation/editing state. Successful
// submissions already call inputChanged, so only invalidate if they did not.
const editorForms = "#process-form, #reference-form, #file-request-form, #device form, #network form";
const editorSubmissionGenerations = new WeakMap();
document.addEventListener("submit", event => {
    if (busy || !event.target.matches(editorForms)) return;
    editorSubmissionGenerations.set(event, workloadImportGeneration);
}, true);
document.addEventListener("submit", event => {
    // Observe after the editor's handler, without relying on microtask timing
    // between capture and target listeners. This is event identity, not a clock.
    const generation = editorSubmissionGenerations.get(event);
    if (generation !== undefined && generation === workloadImportGeneration)
        invalidateWorkloadImports();
    editorSubmissionGenerations.delete(event);
});

const processForm = document.getElementById("process-form");
const processError = document.getElementById("process-error");
const processTableBody = document.getElementById("process-table-body");

// Handle clicking Add Process or pressing Enter in the form.
processForm.addEventListener("submit", function (event) {
    // Prevent the form from refreshing the page.
    event.preventDefault();
    if (busy) return;
    processError.textContent = "";

    if (!validateConfiguration()) {
        processError.textContent =
            "Fix the scheduling configuration before adding a process.";
        return;
    }

    const pid = document.getElementById("process-id").value.trim();
    const arrivalInput = document.getElementById("arrival-time").value;
    const burstInput = document.getElementById("burst-time").value;
    const priorityInput = document.getElementById("process-priority").value;

    // Check for empty fields before converting numbers.
    // Number("") would otherwise become 0.
    if (pid === "" || arrivalInput === "" ||
        burstInput === "" || priorityInput === "") {
        processError.textContent = "Please fill in all process fields.";
        return;
    }

    const arrivalTime = Number(arrivalInput);
    const burstTime = Number(burstInput);
    const priority = Number(priorityInput);

    if (!Number.isSafeInteger(arrivalTime) || arrivalTime < 0) {
        processError.textContent =
            "Arrival time must be a whole number of 0 or greater.";
        return;
    }

    if (!Number.isSafeInteger(burstTime) || burstTime < 1) {
        processError.textContent =
            "Burst time must be a whole number of 1 or greater.";
        return;
    }

    if (!Number.isSafeInteger(priority) || priority < 1) {
        processError.textContent =
            "Priority must be a whole number of 1 or greater.";
        return;
    }

    // Each process must have a unique ID.
    const duplicateExists = processes.some(function (process) {
        return process.pid === pid;
    });

    if (duplicateExists) {
        processError.textContent = "That process ID already exists.";
        return;
    }

    // Use the same field names as the Python process model.
    processes.push({
        pid: pid,
        arrival_time: arrivalTime,
        burst_time: burstTime,
        priority: priority
    });

    renderProcessTable();
    inputChanged();
    processForm.reset();
    document.getElementById("process-id").focus();
});

// Rebuild the table using the current processes.
function renderProcessTable() {
    renderDeviceInputs();
    renderNetworkInputs();
    renderReferenceEditor();
    renderFileRequestEditor();
    processTableBody.replaceChildren();

    if (processes.length === 0) {
        const row = document.createElement("tr");
        const cell = document.createElement("td");

        cell.colSpan = 5;
        cell.textContent = "No processes added yet.";

        row.appendChild(cell);
        processTableBody.appendChild(row);
        return;
    }

    processes.forEach(function (process, index) {
        const row = document.createElement("tr");

        const values = [
            process.pid,
            process.arrival_time,
            process.burst_time,
            process.priority
        ];

        values.forEach(function (value) {
            const cell = document.createElement("td");
            cell.textContent = value;
            row.appendChild(cell);
        });

        const actionCell = document.createElement("td");
        const removeButton = document.createElement("button");

        removeButton.type = "button";
        removeButton.textContent = "Remove";
        removeButton.setAttribute("aria-label", "Remove " + process.pid);

        removeButton.addEventListener("click", function () {
            if (busy) return;
            processes.splice(index, 1);
            processError.textContent = "";
            renderProcessTable();
            inputChanged();
        });

        actionCell.appendChild(removeButton);
        row.appendChild(actionCell);
        processTableBody.appendChild(row);
    });
}

const processFileInput = document.getElementById("process-file");
const uploadStatus = document.getElementById("upload-status");

async function loadWorkload(data, generation = ++workloadImportGeneration) {
    if (generation !== workloadImportGeneration)
        throw new Error("Import superseded by newer inputs or simulation activity. Retry the import.");
    if (busy || running) throw new Error("Pause before importing a workload.");
    const validAlgorithms = ["FCFS", "SJF", "SRTF", "RR", "PRIORITY"];

    if (data === null || typeof data !== "object" ||
        Array.isArray(data)) {
        throw new Error("The file must contain a JSON object.");
    }
    data = structuredClone(data);

    if (!validAlgorithms.includes(data.algorithm)) {
        throw new Error(
            "Algorithm must be FCFS, SJF, SRTF, RR, or PRIORITY."
        );
    }

    validateMemoryAssociations(data);
    if (Object.hasOwn(data, "device_requests"))
        throw new Error("Place device_requests inside an existing process.");
    const importedDevices = validateDevices(data.devices);
    const importedDeviceEvents = validateDeviceEvents(data.device_events, importedDevices);
    const importedMemory = validateMemory(data.memory);
    if (Object.hasOwn(data, "network_requests") || Object.hasOwn(data, "network_events"))
        throw new Error("Place network_requests inside processes and events inside network.events.");
    if (Object.hasOwn(data, "network")) networkFiniteJson(data);
    const importedNetwork = validateNetwork(data.network);
    const importedConfiguration = data.configuration;
    if (importedConfiguration !== undefined) {
        if (!isObject(importedConfiguration)) throw new Error("Configuration must be an object.");
        for (const [key, minimum] of [["context_switch_cost", 0], ["time_quantum", 1], ["aging_interval", 1]]) {
            if (importedConfiguration[key] !== undefined &&
                (!Number.isSafeInteger(importedConfiguration[key]) || importedConfiguration[key] < minimum))
                throw new Error(key + " must be a whole number of " + minimum + " or greater.");
        }
    }

    if (!Array.isArray(data.processes) || data.processes.length === 0) {
        throw new Error("The file must contain a nonempty processes list.");
    }

    const uploadedProcesses = [];
    const usedIds = new Set();

    data.processes.forEach(function (process, index) {
        const rowLabel = "Process " + (index + 1) + ": ";

        if (process === null || typeof process !== "object" ||
            Array.isArray(process)) {
            throw new Error(rowLabel + "must be a process object.");
        }

        if (typeof process.pid !== "string" ||
            process.pid.trim() === "") {
            throw new Error(rowLabel + "ID must be nonempty text.");
        }

        const pid = process.pid.trim();

        if (usedIds.has(pid)) {
            throw new Error(rowLabel + "duplicate ID " + pid + ".");
        }

        if (!Number.isSafeInteger(process.arrival_time) ||
            process.arrival_time < 0) {
            throw new Error(
                rowLabel + "arrival time must be a whole number of 0 or greater."
            );
        }

        if (!Number.isSafeInteger(process.burst_time) ||
            process.burst_time < 1) {
            throw new Error(
                rowLabel + "burst time must be a whole number of 1 or greater."
            );
        }

        // Match the Python model's default priority when omitted.
        const priority =
            process.priority === undefined ? 1 : process.priority;

        if (!Number.isSafeInteger(priority) || priority < 1) {
            throw new Error(
                rowLabel + "priority must be a whole number of 1 or greater."
            );
        }

        usedIds.add(pid);

        // Keep memory references and file requests from uploaded processes.
        uploadedProcesses.push({
            ...process,
            pid: pid,
            arrival_time: process.arrival_time,
            burst_time: process.burst_time,
            priority: priority,
            memory_references: validateReferences(
                process.memory_references === undefined ? {} : process.memory_references,
                process.burst_time
            ),
            ...(process.blocking_requests === undefined ? {} : {
                blocking_requests: validateBlockingRequests(
                    process.blocking_requests,
                    process.burst_time
                )
            }),
            ...(process.device_requests === undefined ? {} : {
                device_requests: validateDeviceRequests(
                    process.device_requests, process.burst_time, importedDevices
                )
            }),
            ...(process.network_requests === undefined ? {} : {
                network_requests: validateNetworkRequests(
                    process.network_requests, process.burst_time, importedNetwork
                )
            }),
            file_requests: validateFileRequests(
                process.file_requests === undefined ? {} : process.file_requests,
                process.burst_time
            )
        });
    });

    if (!importedMemory.enabled && uploadedProcesses.some(p => Object.keys(p.memory_references).length))
        throw new Error("Enable memory simulation or remove memory references before importing.");
    validateNetworkCandidate(importedNetwork, uploadedProcesses);
    const security = prepareSecurityImport(data);
    const configuration = {...importedConfiguration};
    for (const [key, id, minimum] of [["context_switch_cost", "context-switch-cost", 0],
        ...(data.algorithm === "RR" ? [["time_quantum", "time-quantum", 1]] : []),
        ...(data.algorithm === "PRIORITY" ? [["aging_interval", "aging-interval", 1]] : [])]) {
        if (configuration[key] === undefined) configuration[key] = readWholeNumber(id, key, minimum);
    }
    if (location.protocol === "file:")
        throw new Error("Open the dashboard through Flask (http://127.0.0.1:5000/) to validate imported workloads.");
    await sendRequest("validate", {
        ...data, processes: uploadedProcesses, configuration,
        memory: importedMemory, devices: importedDevices, device_events: importedDeviceEvents,
        ...(importedNetwork ? {network: importedNetwork} : {}),
        security: security.value,
    });
    if (generation !== workloadImportGeneration || busy || running)
        throw new Error("Import superseded by newer inputs or simulation activity. Retry the import.");
    // Update the dashboard only after every process passes validation.
    // Clear Add drafts too: they have no fileRequestEdit object for redraw cleanup.
    cancelFileRequestEdit();
    configuredDevices.splice(0, configuredDevices.length, ...importedDevices);
    configuredDeviceEvents.splice(0, configuredDeviceEvents.length, ...importedDeviceEvents);
    clearDeviceDrafts();
    applyMemoryConfiguration(importedMemory);
    applyNetworkConfiguration(importedNetwork);
    applySecurityImport(security);
    if (importedConfiguration) {
        for (const [key, id] of [["context_switch_cost", "context-switch-cost"], ["time_quantum", "time-quantum"], ["aging_interval", "aging-interval"]]) {
            if (importedConfiguration[key] !== undefined) document.getElementById(id).value = importedConfiguration[key];
        }
    }
    processes.length = 0;

    uploadedProcesses.forEach(function (process) {
        processes.push(process);
    });

    algorithmSelect.value = data.algorithm;
    updateConfigurationFields();
    renderProcessTable();
    // This validated import still owns its generation through caller feedback.
    inputChanged(false);

}

processFileInput.addEventListener("change", async function () {
    const file = processFileInput.files[0];

    if (busy || !file) {
        return;
    }

    processError.textContent = "";
    uploadStatus.textContent = "";
    const generation = ++workloadImportGeneration;

    try {
        // Reading a file takes time, so await waits for its text.
        const fileText = await file.text();
        const data = parseInputJson(fileText);

        await loadWorkload(data, generation);

        if (generation !== workloadImportGeneration) return;
        uploadStatus.textContent =
            "Loaded " + processes.length + " processes from " + file.name + ".";
    } catch (error) {
        if (generation !== workloadImportGeneration) return;
        if (error instanceof SyntaxError) {
            processError.textContent = "The file contains invalid JSON.";
        } else {
            processError.textContent = "Upload failed: " + error.message;
        }
    } finally {
        // Only clear the exact selection this invocation owns. A superseded
        // request must not clear a newer file, even if its name is identical.
        if (processFileInput.files[0] === file) processFileInput.value = "";
    }
});

const simulationError = document.getElementById("simulation-error");
const simulationStatus = document.getElementById("simulation-status");

function collectSimulationInput() {
    if (processes.length === 0) {
        throw new Error("Add or upload at least one process first.");
    }

    const algorithm = algorithmSelect.value;
    const validAlgorithms = ["FCFS", "SJF", "SRTF", "RR", "PRIORITY"];

    if (!validAlgorithms.includes(algorithm)) {
        throw new Error("Select a supported scheduling algorithm.");
    }

    const configuration = collectConfiguration(algorithm);

    // Create separate copies so backend changes won't alter the input table.
    // Preserve memory references and file requests for each process.
    const processCopies = processes.map(function (process) {
        return {
            ...process,
            pid: process.pid,
            arrival_time: process.arrival_time,
            burst_time: process.burst_time,
            priority: process.priority,
            memory_references: validateReferences(
                process.memory_references === undefined ? {} : process.memory_references,
                process.burst_time
            ),
            ...(process.device_requests === undefined ? {} : {
                device_requests: validateDeviceRequests(
                    process.device_requests, process.burst_time
                )
            }),
            ...(process.network_requests === undefined ? {} : {
                network_requests: validateNetworkRequests(
                    process.network_requests, process.burst_time
                )
            }),
            file_requests: validateFileRequests(
                process.file_requests === undefined ? {} : process.file_requests,
                process.burst_time
            )
        };
    });

    // Send the scheduling and memory settings to the simulator.
    return {
        algorithm: algorithm,
        configuration: configuration,
        processes: processCopies,
        ...(configuredDevices.length ? {devices: validateDevices(configuredDevices)} : {}),
        device_events: validateDeviceEvents(configuredDeviceEvents),
        ...(configuredNetwork ? {network: validateNetworkCandidate(configuredNetwork)} : {}),
        memory: collectMemoryConfiguration(),
        security: collectSecurityConfiguration()
    };
}

function collectSecurityConfiguration() {
    const text = document.getElementById("security-config").value;
    let configuration;
    try {
        configuration = parseInputJson(text);
    } catch (error) {
        document.getElementById("security-config-error").textContent =
            "Security configuration must contain valid JSON.";
        throw new Error("Correct the Security Manager JSON configuration before starting.");
    }
    if (!configuration || typeof configuration !== "object" || Array.isArray(configuration)) {
        document.getElementById("security-config-error").textContent =
            "Security configuration must be a JSON object.";
        throw new Error("Correct the Security Manager JSON configuration before starting.");
    }
    document.getElementById("security-config-error").textContent = "";
    return configuration;
}

function readWholeNumber(inputId, fieldName, minimum) {
    const input = document.getElementById(inputId);
    const text = input.value.trim();
    const value = Number(text);

    if (text === "" || !Number.isSafeInteger(value) || value < minimum) {
        throw new Error(
            fieldName + " must be a whole number of " + minimum + " or greater."
        );
    }

    return value;
}


let started = false;
let running = false;
let simulationPhase = "In progress";
let busy = false;
let savedInput = "";
let resultsJson = "";

// Capture the HTML's initial placeholders so invalidation restores every display
// consistently, without resetting the backend or manufacturing simulation results.
const initialResultDisplays = Array.from(document.querySelectorAll(
    ".simulation-results .metric p, #process-metrics-body, #gantt-chart, #gantt-empty, " +
    "#memory .metric p, #memory-frame-grid, #memory-mapping-body, #memory-history-body, " +
    "#memory-transition-body, #file-storage-used, #file-tree-container, #file-activity-body, " +
    "#security-status, #security-users-body, #security-roles-body, #security-events-body, #security-audit-body"
), element => ({element, initial: element.cloneNode(true)}));

function inputChanged(invalidateImport = true) {
    if (invalidateImport !== false) invalidateWorkloadImports();
    clearDeviceResults();
    clearNetworkResults();
    clearManagerTestMode();
    started = false;
    savedInput = "";
    resultsJson = "";
    updateManagerExportButtons();
    updateManagerTestButtons();
    for (const {element, initial} of initialResultDisplays) {
        element.replaceChildren(...Array.from(initial.childNodes, node => node.cloneNode(true)));
        element.hidden = initial.hidden;
    }
    renderRunSummary(null);
    document.getElementById("step-button").disabled = false;
    setSimulationError("");
    setSimulationStatus("Inputs changed. Run or Step to start a new simulation.");
}

let lockedWorkloadControls = [];

function lockWorkloadEditing() {
    lockedWorkloadControls = Array.from(document.querySelectorAll(
        "#process input, #process select, #process-form button, #process-table-body button, " +
        "#memory input, #memory select, #memory button, " +
        "#device form input, #device form select, #device form button, #device-config-body button, #device-input-body button, #device-event-body button, #load-device-demo, " +
        "#file-request-form input, #file-request-form textarea, #file-request-form select, #file-request-form button, #file-request-table-body button, " +
        "#network form input, #network form select, #network form button, #network table button, #load-network-demo, " +
        "#security-config"
    )).filter(control => !control.closest("#memory-comparison"))
        .map(control => ({control, disabled: control.disabled}));
    for (const {control} of lockedWorkloadControls) control.disabled = true;
}

function unlockWorkloadEditing() {
    for (const {control, disabled} of lockedWorkloadControls) control.disabled = disabled;
    lockedWorkloadControls = [];
    document.getElementById("load-device-demo").disabled = busy || deviceDemoLoading;
    document.getElementById("load-network-demo").disabled = busy || networkDemoLoading;
}


let securityActionGeneration = 0;

function refreshSecuritySessionControls() {
    if (typeof window.updateSecuritySessionControls === "function")
        window.updateSecuritySessionControls();
}

function beginSecuritySessionAction() {
    if (busy || running) return null;
    busy = true;
    const token = ++securityActionGeneration;
    invalidateWorkloadImports();
    lockWorkloadEditing();
    updateManagerExportButtons();
    updateManagerTestButtons();
    refreshSecuritySessionControls();
    return token;
}

function isSecuritySessionActionCurrent(token) {
    return token === securityActionGeneration && busy;
}

function finishSecuritySessionAction(token) {
    if (token !== securityActionGeneration) return;
    busy = false;
    unlockWorkloadEditing();
    updateManagerExportButtons();
    updateManagerTestButtons();
    refreshSecuritySessionControls();
}



// Send information to Python.
async function sendRequest(action, data = {}) {
    const response = await fetch("/api/" + action, {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(data)
    });

    // A preview proxy or server error may return plain text/HTML instead of JSON.
    // Report the actual HTTP response rather than exposing JSON.parse's error.
    const body = await response.text();
    let result;
    try {
        result = JSON.parse(body);
    } catch (error) {
        const detail = body.trim().slice(0, 160) || "Empty response";
        throw new Error(
            "Unexpected response from /api/" + action + " (HTTP " + response.status + "). " +
            "The server returned non-JSON content: " + detail +
            " Open http://127.0.0.1:5000/ in an external browser and check the server terminal."
        );
    }

    if (!response.ok) {
        throw new Error(result.error || "Simulation failed");
    }

    return result;
}


function snapshotEvents(result) {
    return Array.isArray(result.events) ? result.events.filter(isObject) : [];
}

function setSnapshotStatus(time, phase) {
    simulationPhase = phase;
    setSimulationStatus("Simulation time: " + time + " | " + phase);
}

// Show simulation progress.
function showResults(result, phase = "In progress") {
    renderDeviceResults(result);
    renderNetworkResults(result);
    renderMemoryManager(result);
    renderFileManager(result);
    renderSecurityManager(result);
    resultsJson = JSON.stringify(result, null, 4);
    updateManagerExportButtons();
    updateManagerTestButtons();

    const completed = result.processes.filter(function (process) {
        return process.state === "TERMINATED";
    }).length;

    const total = result.processes.length;
    const deviceWork = result.device_controls_pending > 0 ||
        Object.values(result.devices || {}).some(d => d.active_operation || d.queue.length);
    const finished = total > 0 && completed === total && !deviceWork && !networkPendingWork(result);
    renderManagerTestResult(result, finished);
    document.getElementById("step-button").disabled = finished;

    renderRunSummary(result, completed);
    setSnapshotStatus(result.current_time, finished ? "Completed" : phase);

    document.getElementById("result-current-time").textContent =
        result.current_time;

    document.getElementById("result-completed").textContent =
        completed + " / " + total;

    // The backend only calculates these averages after completion.
    document.getElementById("result-average-wait").textContent =
        finished ? result.average_waiting_time.toFixed(2) : "—";

    document.getElementById("result-average-turnaround").textContent =
        finished ? result.average_turnaround_time.toFixed(2) : "—";

    // Utilization excludes idle time and context-switch overhead.
    document.getElementById("result-utilization").textContent =
        result.current_time > 0
            ? result.cpu_utilization.toFixed(2) + "%"
            : "—";

    document.getElementById("result-context-switch-overhead").textContent =
        result.context_switch_overhead ?? "�";

    const throughput = result.current_time > 0
        ? completed / result.current_time
        : 0;

    document.getElementById("result-throughput").textContent =
        result.current_time > 0 ? throughput.toFixed(3) : "—";

    renderGanttChart(result);
    renderProcessMetrics(result);

    return finished;
}


// Download a snapshot of the results currently displayed on the dashboard.
function exportResults() {
    if (!resultsJson) return;

    const summaryError = document.getElementById("summary-export-error");
    summaryError.textContent = "";
    try {
        downloadText("simulation-results.json", resultsJson + "\n", "application/json");
    } catch (error) {
        simulationError.textContent = "Export failed: " + error.message;
        summaryError.textContent = simulationError.textContent;
    }
}


// Start the simulation if needed.
async function startSimulation() {
    invalidateWorkloadImports();
    if (!validateNetworkDrafts()) {
        showPage("network", document.querySelector("button[onclick*=\"'network'\"]"));
        document.querySelector('#network .field-error:not(:empty)')?.focus();
        return false;
    }
    if (!validateDeviceDrafts()) {
        showPage("device", document.querySelector("button[onclick*=\"'device'\"]"));
        document.querySelector('#device .field-error:not(:empty)')?.focus();
        return false;
    }
    if (!validateConfiguration()) {
        document.querySelector('input[aria-invalid="true"]').focus();
        return false;
    }

    if (!validateMemoryControls()) {
        const notice = document.getElementById("memory-start-error");
        notice.textContent = "The simulation could not start. Correct the highlighted memory inputs below.";
        notice.hidden = false;
        showPage("memory", document.querySelector("button[onclick*=\"'memory'\"]"));
        notice.focus();
        notice.scrollIntoView({block: "start"});
        return false;
    }
    if (fileRequestValidationActive && !validateFileRequestFields()) {
        showPage("file", document.querySelector("button[onclick*=\"'file'\"]"));
        document.querySelector('#file-request-form [aria-invalid="true"]')?.focus();
        return false;
    }
    if (activeManagerTest && managerTestFinished) {
        // Every completed scenario retry starts with a new engine/file system.
        started = false;
        savedInput = "";
        clearManagerTestVerdict();
    }
    const input = collectSimulationInput();
    const text = JSON.stringify(input);
    lockWorkloadEditing();

    if (!started || savedInput !== text) {
        const result = await sendRequest("start", input);
        started = true;
        savedInput = text;
        showResults(result);
    }

    return true;
}


// Run one step.
async function stepSimulation() {
    if (running || busy) return;

    busy = true;
    refreshSecuritySessionControls();
    updateManagerExportButtons();
    updateManagerTestButtons();
    setSimulationError("");

    try {
        if (await startSimulation()) {
            showResults(await sendRequest("step"));
        }
    } catch (error) {
        setSimulationError(error.message);
    } finally {
        busy = false;
        unlockWorkloadEditing();
        refreshSecuritySessionControls();
        updateManagerExportButtons();
        updateManagerTestButtons();
    }
}


// Run until finished or paused.
async function runSimulation() {
    if (running || busy) return;

    busy = true;
    refreshSecuritySessionControls();
    updateManagerExportButtons();
    updateManagerTestButtons();
    setSimulationError("");

    try {
        if (!await startSimulation()) return;

        running = true;
        document.getElementById("pause-button").disabled = false;

        while (running) {
            const result = await sendRequest("step");
            const finished = showResults(result, running ? "In progress" : "Paused");

            if (finished) break;

            await new Promise(resolve => setTimeout(resolve, 200));
        }
    } catch (error) {
        setSimulationError(error.message);
    } finally {
        running = false;
        busy = false;
        unlockWorkloadEditing();
        refreshSecuritySessionControls();
        updateManagerExportButtons();
        updateManagerTestButtons();
        document.getElementById("pause-button").disabled = true;
    }
}


// Pause the simulation.
function pauseSimulation() {
    invalidateWorkloadImports();
    running = false;
    if (resultsJson) setSnapshotStatus(JSON.parse(resultsJson).current_time, "Paused");
}


// Reset the simulation.
async function resetSimulation() {
    invalidateWorkloadImports();
    if (busy) {
        running = false;
        return;
    }

    busy = true;
    refreshSecuritySessionControls();
    updateManagerExportButtons();
    updateManagerTestButtons();
    setSimulationError("");

    try {
        if (started) {
            showResults(await sendRequest("reset"), "Reset");
            if (activeManagerTest) {
                // Reset still preserves files; the next scenario attempt is fresh.
                started = false;
                savedInput = "";
            }
        } else {
            setSimulationStatus("Simulation not started.");
        }
    } catch (error) {
        setSimulationError(error.message);
    } finally {
        busy = false;
        refreshSecuritySessionControls();
        updateManagerExportButtons();
        updateManagerTestButtons();
    }
}


// Connect buttons.
document.getElementById("run-button").onclick = runSimulation;
document.getElementById("pause-button").onclick = pauseSimulation;
document.getElementById("step-button").onclick = stepSimulation;
document.getElementById("reset-button").onclick = resetSimulation;
for (const button of snapshotDownloadButtons) button.onclick = exportResults;
document.getElementById("security-config").addEventListener("input", function () {
    inputChanged();
    document.getElementById("security-config-error").textContent = "";
});

function collectConfiguration(algorithm) {
    const configuration = {
        context_switch_cost: readWholeNumber(
            "context-switch-cost", "Context-switch cost", 0
        )
    };

    if (algorithm === "RR") {
        configuration.time_quantum = readWholeNumber(
            "time-quantum", "Time quantum", 1
        );
    }

    if (algorithm === "PRIORITY") {
        configuration.aging_interval = readWholeNumber(
            "aging-interval", "Aging interval", 1
        );
    }

    return configuration;
}

function validateConfiguration() {
    const algorithm = algorithmSelect.value;
    let allValid = true;

    const fields = [
        {
            id: "context-switch-cost",
            name: "Context-switch cost",
            minimum: 0,
            relevant: true
        },
        {
            id: "time-quantum",
            name: "Time quantum",
            minimum: 1,
            relevant: algorithm === "RR"
        },
        {
            id: "aging-interval",
            name: "Aging interval",
            minimum: 1,
            relevant: algorithm === "PRIORITY"
        }
    ];

    fields.forEach(function (field) {
        const input = document.getElementById(field.id);
        const error = document.getElementById(field.id + "-error");

        // Clear previous errors, including settings now hidden.
        error.textContent = "";
        input.removeAttribute("aria-invalid");

        if (!field.relevant) {
            return;
        }

        try {
            readWholeNumber(field.id, field.name, field.minimum);
        } catch (validationError) {
            error.textContent = validationError.message;
            input.setAttribute("aria-invalid", "true");
            allValid = false;
        }
    });

    return allValid;
}

const configurationInputIds = [
    "context-switch-cost",
    "time-quantum",
    "aging-interval"
];

configurationInputIds.forEach(function (inputId) {
    document.getElementById(inputId).addEventListener("input", function () {
        if (busy) return;
        inputChanged();
        validateConfiguration();
    });
});

algorithmSelect.addEventListener("change", function () {
    if (busy) return;
    inputChanged();
    validateConfiguration();
});

function renderGanttChart(result) {
    const chart = document.getElementById("gantt-chart");
    const emptyMessage = document.getElementById("gantt-empty");

    chart.replaceChildren();
    emptyMessage.hidden = result.timeline.length > 0;

    if (result.timeline.length === 0) {
        return;
    }

    const colors = [
        "#c4b5fd",
        "#93c5fd",
        "#86efac",
        "#f9a8d4",
        "#a5f3fc",
        "#fcd34d"
    ];

    // Keep each process's color consistent across updates.
    const processColors = new Map();

    result.processes.forEach(function (process, index) {
        processColors.set(process.pid, colors[index % colors.length]);
    });

    // Use one scale for every block to preserve duration proportions.
    // Expand short timelines so their labels have room.
    const shortestDuration = Math.min(
        ...result.timeline.map(function (interval) {
            return interval.end - interval.start;
        })
    );

    const pixelsPerUnit = Math.max(40, 90 / shortestDuration);

    result.timeline.forEach(function (interval) {
        const duration = interval.end - interval.start;
        const block = document.createElement("div");

        block.className = "gantt-block";
        block.style.width = duration * pixelsPerUnit + "px";
        block.setAttribute("role", "listitem");

        let label = interval.pid;

        if (interval.pid === "IDLE") {
            label = "Idle";
            block.style.backgroundColor = "#e5e7eb";
        } else if (interval.pid === "CS") {
            label = "Context switch";
            block.style.backgroundColor = "#fde4b5";
        } else {
            block.style.backgroundColor = processColors.get(interval.pid);
        }

        const description =
            label + ": " + interval.start + "–" + interval.end +
            " (duration " + duration + ")";

        block.title = description;
        block.setAttribute("aria-label", description);

        const name = document.createElement("strong");
        name.textContent = label;

        const times = document.createElement("small");
        times.textContent = interval.start + "–" + interval.end;

        block.appendChild(name);
        block.appendChild(times);
        chart.appendChild(block);
    });
}

function renderProcessMetrics(result) {
    const tableBody = document.getElementById("process-metrics-body");
    tableBody.replaceChildren();

    result.processes.forEach(function (process) {
        const row = document.createElement("tr");

        const pidCell = document.createElement("td");
        pidCell.textContent = process.pid;
        row.appendChild(pidCell);

        const stateCell = document.createElement("td");
        const badge = document.createElement("span");

        badge.className =
            "state-badge state-" + process.state.toLowerCase();
        badge.textContent = process.state;

        stateCell.appendChild(badge);
        row.appendChild(stateCell);

        const completed = process.state === "TERMINATED";

        const values = [
            process.arrival_time,
            process.burst_time,
            process.start_time,
            process.completion_time,
            completed ? process.waiting_time : null,
            completed ? process.turnaround_time : null,
            process.response_time,
            process.dispatch_count,
            process.preemption_count,
            process.blocked_time
        ];

        values.forEach(function (value) {
            const cell = document.createElement("td");

            // Zero is a valid metric; only missing values become dashes.
            cell.textContent = value === null || value === undefined
                ? "—"
                : value;

            row.appendChild(cell);
        });

        tableBody.appendChild(row);
    });
}
// Display the file system tree and file operation history.

function renderFileManager(results) {
    // Use the snapshot's aggregate metric, never an estimate from inputs or DOM.
    document.getElementById("file-storage-used").textContent = results.file_storage_used ?? "\u2014";
    const container = document.getElementById("file-tree-container");
    const directoryStates = new Map(Array.from(container.querySelectorAll("details[data-path]"),
        details => [details.dataset.path, details.open]));
    container.replaceChildren();

    function createTreeNode(node, ancestors = []) {
        const item = document.createElement("div");
        item.className = "file-tree-node";

        if (node.type === "directory") {
            const details = document.createElement("details");
            const path = [...ancestors, node.name];
            details.dataset.path = JSON.stringify(path);
            details.open = directoryStates.get(details.dataset.path) ?? (node.name === "/");

            const summary = document.createElement("summary");
            summary.textContent = "📁 " + node.name + (node.owner == null ? "" : " | Owner: " + node.owner);
            details.appendChild(summary);

            const children = document.createElement("div");
            children.className = "file-tree-children";

            (node.children || []).forEach(function (child) {
                children.appendChild(createTreeNode(child, path));
            });

            details.appendChild(children);
            item.appendChild(details);
        } else {
            item.textContent = "📄 " + node.name +
                " (" + node.size + " bytes)" + (node.owner == null ? "" : " | Owner: " + node.owner);
        }

        return item;
    }

    if (results.file_tree) {
        container.appendChild(createTreeNode(results.file_tree));
    } else {
        container.textContent = "File Manager is not available.";
    }

    const tbody = document.getElementById("file-activity-body");
    tbody.replaceChildren();

    const events = snapshotEvents(results).filter(function (event) {
        return event.manager === "file";
    });
    const latencySummary = document.getElementById("file-latency-summary");
    if (latencySummary) {
        const measured = events.filter(event =>
            Number(event.latency ?? event.duration ?? 0) > 0
        );
        latencySummary.textContent = measured.length
            ? "Simulated operation latency: " + measured.map(event =>
                (event.entity_id ?? "System") + " " +
                (event.action ?? "file operation") + " — " +
                (event.latency ?? event.duration) + " time units"
            ).join("; ")
            : "No modeled file-operation latency recorded yet.";
    }

    if (events.length === 0) {
        const row = document.createElement("tr");
        const cell = document.createElement("td");
        cell.colSpan = 5;
        cell.textContent = "No file operations recorded yet.";
        row.appendChild(cell);
        tbody.appendChild(row);
        return;
    }

    events.forEach(function (event) {
        const row = document.createElement("tr");

        // Show the file command and whether it succeeded.
        const values = [
            event.timestamp ?? "—",
            event.entity_id ?? "—",
            event.action ?? "—",
            event.outcome === "success" ? "Success" : event.outcome === "error" ? "Error" : (event.outcome ?? "Unknown"),
            event.message === "" || event.message === null || event.message === undefined
                ? "No output" : event.message
        ];

        values.forEach(function (value) {
            const cell = document.createElement("td");
            cell.textContent = typeof value === "object"
                ? JSON.stringify(value)
                : String(value);
            row.appendChild(cell);
        });

        tbody.appendChild(row);
    });
}
