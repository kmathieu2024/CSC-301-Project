const snapshotDownloadButtons = ["export-results-button", "summary-export-results-button"]
    .map(id => document.getElementById(id));
const summaryManagers = document.getElementById("run-summary-managers");

function setSimulationStatus(text) {
    simulationStatus.textContent = text;
    document.getElementById("run-summary-status").textContent = text;
}

function setSimulationError(message) {
    simulationError.textContent = message;
    document.getElementById("run-summary-error").textContent = message;
}

function renderRunSummary(result, completed) {
    for (const button of snapshotDownloadButtons) button.disabled = !result;
    document.getElementById("summary-export-error").textContent = "";
    if (!result) {
        summaryManagers.replaceChildren();
        return;
    }

    // The unified stream contains this run's security decisions. Audit history
    // survives reset and would count decisions from earlier runs.
    const events = Array.isArray(result.events) ? result.events : null;
    const outcomes = (manager, outcome) => {
        if (!events || events.some(event => !isObject(event) || typeof event.manager !== "string" ||
            (event.manager === manager && typeof event.outcome !== "string"))) return null;
        return events.filter(event => event.manager === manager && event.outcome === outcome).length;
    };
    const deviceIds = Object.keys(result.devices || {});
    const deviceMetrics = result.device_metrics?.devices;
    const deviceTotal = key => {
        if (!isObject(deviceMetrics) || deviceIds.length !== Object.keys(deviceMetrics).length ||
            !deviceIds.every(id => Object.hasOwn(deviceMetrics, id) &&
                isObject(deviceMetrics[id]) && Number.isFinite(deviceMetrics[id][key]))) return null;
        const total = deviceIds.reduce((sum, id) => sum + deviceMetrics[id][key], 0);
        return Number.isFinite(total) ? total : null;
    };
    const blocked = result.processes.every(process => Number.isFinite(process.blocked_time))
        ? result.processes.reduce((total, process) => total + process.blocked_time, 0) : null;
    const managers = [
        ["process", "Process", [
            ["completed", "Completed processes", `${completed} / ${result.processes.length}`],
            ["blocked", "Accumulated blocked time (units)", blocked]
        ]],
        ["memory", "Memory", result.memory_metrics && [
            ["hits", "Page hits", result.memory_metrics.hits],
            ["faults", "Page faults", result.memory_metrics.faults],
            ["evictions", "Evictions", result.memory_metrics.evictions]
        ]],
        ["file", "File", [
            ["success", "Successful operations", outcomes("file", "success")],
            ["error", "Operation errors", outcomes("file", "error")]
        ]],
        ["security", "Security", result.security_enabled && [
            ["allowed", "Allowed requests", outcomes("security", "allowed")],
            ["denied", "Denied requests", outcomes("security", "denied")]
        ]],
        ["device", "Device", deviceIds.length && [
            ["completed", "Completed requests", deviceTotal("completed")],
            ["failed", "Failed requests", deviceTotal("failed")],
            ["cancelled", "Cancelled requests", deviceTotal("cancelled")]
        ]],
        ["network", "Network", result.network_metrics &&
            ["submitted", "delivered", "dropped", "failed", "cancelled"].map(key => [
                key, key[0].toUpperCase() + key.slice(1) + " packets",
                Number.isFinite(result.network_metrics[key]) ? result.network_metrics[key] : null
            ])]
    ];

    const enabled = managers.filter(([, , metrics]) => metrics);
    const ids = enabled.map(([id]) => id).join(" ");
    // Keep the manager links mounted during Run so keyboard focus can stay on them.
    if (summaryManagers.dataset.managers !== ids || !summaryManagers.childElementCount) {
        summaryManagers.replaceChildren(...enabled.map(createSummaryCard));
        summaryManagers.dataset.managers = ids;
    }
    for (const [id, , metrics] of enabled) {
        const card = summaryManagers.querySelector(`[data-summary-manager="${id}"]`);
        for (const [key, , value] of metrics)
            card.querySelector(`dd[data-metric="${key}"]`).textContent = value ?? "\u2014";
    }
}

function createSummaryCard([id, name, metrics]) {
    const card = document.createElement("section");
    card.className = "card";
    card.dataset.summaryManager = id;
    const heading = document.createElement("h2");
    const link = document.createElement("a");
    link.href = "#" + id;
    link.dataset.manager = id;
    link.textContent = name + " Manager";
    heading.append(link);
    const list = document.createElement("dl");
    list.className = "metric-grid run-summary-metrics";
    for (const [key, label] of metrics) {
        const metric = document.createElement("div");
        metric.className = "metric";
        const term = document.createElement("dt");
        term.textContent = label;
        const value = document.createElement("dd");
        value.dataset.metric = key;
        metric.append(term, value);
        list.append(metric);
    }
    card.append(heading, list);
    return card;
}

document.getElementById("results").addEventListener("click", event => {
    const link = event.target.closest("a[data-manager]");
    if (!link) return;
    event.preventDefault();
    const manager = link.dataset.manager;
    const button = document.querySelector(`.sidebar .nav[onclick^="showPage('${manager}',"]`);
    showPage(manager, button);
    const target = document.querySelector(link.hash);
    const focusTarget = target.id === manager ? target.querySelector("h1") : target;
    focusTarget.tabIndex = -1;
    focusTarget.focus();
    target.scrollIntoView({block: "start"});
});
