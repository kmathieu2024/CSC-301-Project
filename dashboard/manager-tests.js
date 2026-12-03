let managerTestRunning = false;
const managerTestButtons = document.querySelectorAll("[data-manager-test]");
const managerTestTitle = document.getElementById("test-results-title");
const managerTestStatus = document.getElementById("test-status");
const managerTestError = document.getElementById("test-error");

const fileTestCommands = ["MKDIR /demo", "CREATE /demo/notes.txt",
    'WRITE /demo/notes.txt "Hello OS"', "READ /demo/notes.txt", "READ /missing.txt"];

function managerTestWorkload(manager) {
    const process = {pid: "P1", arrival_time: 0, burst_time: 5, priority: 1};
    if (manager === "memory") process.memory_references = {0: 0, 1: 4, 2: 0, 3: 8, 4: 4};
    else process.file_requests = Object.fromEntries(fileTestCommands.map((command, offset) => [offset, command]));
    return {algorithm: "FCFS", configuration: {context_switch_cost: 0},
        memory: {...memoryDefaults, enabled: manager === "memory", frame_count: 2},
        security: {enabled: false},
        processes: [process]};
}

function updateManagerTestButtons() {
    for (const button of managerTestButtons) button.disabled = busy || running || managerTestRunning;
    for (const button of document.querySelectorAll("[data-scenario-load]"))
        button.disabled = busy || running || managerTestRunning;
}

function clearManagerTestResults() {
    if (managerTestRunning) return;
    managerTestTitle.textContent = "Test results";
    managerTestStatus.textContent = "Choose a test to begin.";
    managerTestError.textContent = "";
    renderManagerTestChecks([]);
}

async function runManagerTest(manager) {
    if (busy || running || managerTestRunning) return;
    managerTestRunning = true;
    updateManagerTestButtons();
    const generation = ++workloadImportGeneration;
    const name = document.getElementById(manager + "-test-title").textContent;
    managerTestTitle.textContent = name + " test results";
    managerTestStatus.textContent = "Loading " + name + "…";
    managerTestError.textContent = "";
    renderManagerTestChecks(managerTestChecks(manager));

    let executing = false;
    try {
        const workload = manager === "integration"
            ? await fetchScenarioWorkload(sixManagerScenarioSource)
            : managerTestWorkload(manager);
        await loadWorkload(workload, generation);
        if (generation !== workloadImportGeneration || busy || running)
            throw new Error("The test was superseded by a workload change or simulation activity.");

        const input = collectSimulationInput();
        executing = true;
        busy = true;
        lockWorkloadEditing();
        refreshSecuritySessionControls();
        updateManagerExportButtons();
        processError.textContent = "";
        uploadStatus.textContent = "";
        managerTestStatus.textContent = "Running " + name + "…";
        await startWorkload(input);
        const result = await sendRequest("run");
        if (!showResults(result)) throw new Error("The simulation did not complete.");
        const checks = managerTestChecks(manager, result);
        renderManagerTestChecks(checks);
        managerTestStatus.textContent = checks.every(item => item.status === "Pass")
            ? "Pass: all scenario checks passed." : "Fail: one or more scenario checks failed.";
    } catch (error) {
        renderManagerTestChecks([]);
        managerTestStatus.textContent = "";
        managerTestError.textContent = (executing ? "Execution error: " : "Load error: ") +
            error.message + " Select Run Test to retry.";
        if (executing) setSimulationError(error.message);
    } finally {
        managerTestRunning = false;
        if (executing) {
            busy = false;
            unlockWorkloadEditing();
            refreshSecuritySessionControls();
            updateManagerExportButtons();
        }
        updateManagerTestButtons();
    }
}

function managerTestChecks(manager, snapshot) {
    const result = snapshot || {};
    const checks = [];
    const check = (label, expected, actual) => checks.push({
        label, expected, actual: snapshot ? actual ?? "Unavailable" : "—",
        status: snapshot ? (actual === expected ? "Pass" : "Fail") : "Pending"
    });
    if (manager === "memory") {
        for (const [metric, expected] of [["references", 5], ["hits", 2], ["faults", 3], ["evictions", 1]])
            check(metric, expected, result.memory_metrics?.[metric] ?? "Unavailable");
    } else if (manager === "file") {
        const events = snapshotEvents(result).filter(event => event.manager === "file");
        check("Operation count", 5, events.length);
        fileTestCommands.forEach((command, index) => {
            const event = events[index];
            const expected = "P1 @ " + index + " | " + command + " | " + (index === 4 ? "error" : "success");
            const actual = event
                ? event.entity_id + " @ " + event.timestamp + " | " + event.action + " | " + event.outcome
                : "Unavailable";
            check("Request " + index, expected, actual);
        });
        check("Successful READ output", "Hello OS", events[3]?.message ?? "Unavailable");
        check("Missing-file error reported", true, events[4]?.outcome === "error" &&
            typeof events[4]?.message === "string" && /not found/i.test(events[4].message));
        const demo = (result.file_tree?.children || []).find(node => node.name === "demo" && node.type === "directory");
        check("/demo/notes.txt exists", true, Boolean(demo?.children?.some(node => node.name === "notes.txt" && node.type === "file")));
    } else {
        const events = snapshotEvents(result);
        const process = result.processes?.find(item => item.pid === "P");
        check("Final simulated time", 6, result.current_time);
        check("Process P blocked time", 5, process?.blocked_time);
        check("Process P final state", "TERMINATED", process?.state);
        check("Memory page faults", 1, result.memory_metrics?.faults);
        check("CREATE /once outcome", "success",
            events.find(event => event.manager === "file" && event.action === "CREATE /once")?.outcome);
        check("Keyboard requests completed", 1, result.device_metrics?.devices?.keyboard?.completed);
        check("Network packets delivered", 1, result.network_metrics?.delivered);
        check("Managers in shared events", "device, file, memory, network, process, security",
            [...new Set(events.map(event => event.manager))].sort().join(", "));
        for (const resource of ["file", "device", "network"])
            check(resource + " authorization", "allowed", events.find(event =>
                event.manager === "security" && event.resource_type === resource)?.outcome);
    }
    return checks;
}

function renderManagerTestChecks(checks) {
    const body = document.getElementById("test-check-body");
    const bar = document.getElementById("test-outcome-bar");
    const countsText = document.getElementById("test-outcome-counts");
    const outcomes = {Pass: 0, Fail: 0, Pending: 0};
    body.replaceChildren();
    bar.replaceChildren();
    for (const item of checks) {
        outcomes[item.status]++;
        const row = body.insertRow();
        for (const value of [item.label, item.expected, item.actual, item.status])
            row.insertCell().textContent = String(value);
        row.lastChild.className = "test-" + item.status.toLowerCase();
    }
    const labels = [];
    for (const [status, count] of Object.entries(outcomes)) {
        labels.push(status + ": " + count);
        if (!count) continue;
        const segment = document.createElement("span");
        segment.className = "test-" + status.toLowerCase();
        segment.style.flexGrow = count;
        bar.append(segment);
    }
    countsText.textContent = checks.length ? labels.join(" · ") : "";
    bar.hidden = countsText.hidden = document.getElementById("test-checks").hidden = !checks.length;
}

for (const button of managerTestButtons)
    button.onclick = () => runManagerTest(button.dataset.managerTest);
