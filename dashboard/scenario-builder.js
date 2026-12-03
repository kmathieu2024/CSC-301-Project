const scenarioLibrary = document.getElementById("scenario-library");
const scenarioActions = document.getElementById("scenario-actions");
const scenarioManagerActions = document.getElementById("scenario-manager-actions");
const scenarioSelection = document.getElementById("scenario-selection");
const scenarioLoadStatus = document.getElementById("scenario-load-status");
const scenarioLoadError = document.getElementById("scenario-load-error");
let latestScenarioLoad = null;
let loadedScenario = null;
let scenarioBaseline = null;
const sixManagerScenarioSource = "six-manager-demo.json";

const builtInScenarios = [
    {id: "six-manager", name: "Six-manager integration",
        description: "Follow a process through a memory fault, file creation, device I/O and packet delivery under a Security policy.",
        source: sixManagerScenarioSource, managers: ["memory", "file", "security", "device", "network"]},
    {id: "device", name: "Device scheduling and failure",
        description: "Compare device scheduling across three devices with 12 requests and a scheduled failure.",
        source: "device-demo.json", managers: ["device"]},
    {id: "network", name: "Network failure and rerouting",
        description: "Watch a packet take an alternate route when a link fails.",
        source: "network-demo.json", managers: ["network"]},
    {id: "memory", name: "Memory replacement",
        description: "Trace page hits, faults and evictions with two FIFO frames.",
        workload: () => managerTestWorkload("memory"), managers: ["memory"]},
    {id: "file", name: "File operations",
        description: "Create a directory and file, write and read its contents, then try reading a missing file.",
        workload: () => managerTestWorkload("file"), managers: ["file"]},
    {id: "network-jitter", name: "Network delivery jitter",
        description: "Send packets with different queue delays and inspect how delivery latency varies.",
        source: "network-jitter-demo.json", managers: ["network"]},
    {id: "network-drop", name: "Network queue overflow",
        description: "Send two packets through a link with no waiting slots and inspect the drop.",
        source: "network-drop-demo.json", managers: ["network"]},
    {id: "parallel", name: "Multicore comparison",
        description: "Load an FCFS workload to compare makespan and speedup across core counts in Parallel Computing.",
        source: "parallel-demo.json", managers: ["parallel"]},
    {id: "memory-io", name: "Memory and device I/O",
        description: "Combine LRU page replacement with SCAN disk scheduling in a priority-scheduled workload.",
        source: "memory-io-demo.json", managers: ["memory", "device"]}
];

function showLoadedScenario(scenario) {
    scenarioBaseline = scenario ? scenarioWorkloadSignature() : null;
    loadedScenario = scenario;
    if (!scenario) {
        // An accepted workload has replaced any pending scenario feedback.
        latestScenarioLoad = null;
        scenarioLoadStatus.textContent = "";
        scenarioLoadError.textContent = "";
    }
    scenarioSelection.textContent = scenario?.name || "No built-in scenario loaded.";
    scenarioActions.hidden = !scenario;
    const workspaces = (scenario?.managers || []).map(id => {
        const button = document.createElement("button");
        button.type = "button";
        button.dataset.workspace = id;
        button.textContent = "Open " + scenarioWorkspaceButton(id).textContent.trim();
        return button;
    });
    scenarioManagerActions.replaceChildren(...workspaces);
}

function scenarioWorkloadSignature() {
    // Removing the last process is accepted by the editor, although Run requires one.
    if (!processes.length) return null;
    // Object field order is irrelevant, but process and request array order can matter.
    return JSON.stringify(collectSimulationInput(), (_key, value) =>
        isObject(value) ? Object.fromEntries(Object.keys(value).sort().map(key => [key, value[key]])) : value);
}

function updateScenarioModification() {
    if (!loadedScenario) return;
    let current;
    try {
        current = scenarioWorkloadSignature();
    } catch {
        // Invalid editor values have not produced an accepted workload.
        return;
    }
    scenarioSelection.textContent = loadedScenario.name + (current === scenarioBaseline ? "" : " (Modified)");
}

function scenarioWorkspaceButton(id) {
    return document.querySelector(`.sidebar .nav[onclick^="showPage('${id}',"]`);
}

scenarioActions.addEventListener("click", event => {
    const button = event.target.closest("button[data-workspace]");
    if (!button) return;
    const id = button.dataset.workspace;
    showPage(id, scenarioWorkspaceButton(id));
    const heading = document.querySelector(`#${id} h1`);
    heading.tabIndex = -1;
    heading.focus();
});

async function loadBuiltInScenario(scenario) {
    if (busy || running) return;
    const generation = ++workloadImportGeneration;
    latestScenarioLoad = generation;
    scenarioLoadStatus.textContent = "Loading " + scenario.name + "…";
    scenarioLoadError.textContent = "";
    try {
        let data;
        if (scenario.source) data = await fetchScenarioWorkload(scenario.source);
        else data = scenario.workload();
        // Library entries are complete workloads. Missing fixture settings use
        // the default context-switch cost and disabled Security policy.
        if (isObject(data)) {
            if (!Object.hasOwn(data, "security")) data.security = null;
            if (data.configuration === undefined || isObject(data.configuration))
                data.configuration = {context_switch_cost: 0, ...data.configuration};
        }
        await loadWorkload(data, generation);
        if (generation !== workloadImportGeneration) return;
        showLoadedScenario(scenario);
        uploadStatus.textContent = "";
        processError.textContent = "";
        scenarioLoadStatus.textContent = "Loaded " + scenario.name + ". Run or Step in Process Manager.";
        if (scenarioSelection.closest(".active-page")) scenarioSelection.focus();
    } catch (error) {
        if (generation !== latestScenarioLoad) return;
        scenarioLoadStatus.textContent = "";
        scenarioLoadError.textContent = `Could not load ${scenario.name}. ${error.message} Select Load Scenario to retry.`;
    }
}

async function fetchScenarioWorkload(source) {
    const response = await fetch(source);
    if (!response.ok) throw new Error(`The workload file could not be fetched (HTTP ${response.status}).`);
    return parseInputJson(await response.text());
}

for (const scenario of builtInScenarios) {
    const card = document.createElement("section");
    card.className = "card";
    const heading = document.createElement("h2");
    heading.textContent = scenario.name;
    heading.id = `scenario-${scenario.id}-title`;
    card.setAttribute("aria-labelledby", heading.id);
    const description = document.createElement("p");
    description.textContent = scenario.description;
    const button = document.createElement("button");
    button.type = "button";
    button.className = "primary";
    button.id = `load-${scenario.id}-scenario`;
    button.dataset.scenarioLoad = "";
    button.textContent = "Load Scenario";
    button.setAttribute("aria-label", "Load Scenario: " + scenario.name);
    button.onclick = () => loadBuiltInScenario(scenario);
    card.append(heading, description, button);
    scenarioLibrary.append(card);
}
