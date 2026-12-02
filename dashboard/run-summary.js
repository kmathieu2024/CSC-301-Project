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
    const outcomes = (manager, outcome) => result.events.filter(
        event => event.manager === manager && event.outcome === outcome
    ).length;
    const devices = Object.values(result.device_metrics?.devices || {});
    const deviceTotal = key => devices.every(device => Number.isFinite(device[key]))
        ? devices.reduce((total, device) => total + device[key], 0) : null;
    const blocked = result.processes.every(process => Number.isFinite(process.blocked_time))
        ? result.processes.reduce((total, process) => total + process.blocked_time, 0) : null;
    const managers = [
        ["process", "Process", [
            ["Completed processes", `${completed} / ${result.processes.length}`],
            ["Accumulated blocked time (units)", blocked]
        ]],
        ["memory", "Memory", result.memory_metrics && [
            ["Page hits", result.memory_metrics.hits],
            ["Page faults", result.memory_metrics.faults],
            ["Evictions", result.memory_metrics.evictions]
        ]],
        ["file", "File", [
            ["Successful operations", outcomes("file", "success")],
            ["Operation errors", outcomes("file", "error")]
        ]],
        ["security", "Security", result.security_enabled && [
            ["Allowed requests", outcomes("security", "allowed")],
            ["Denied requests", outcomes("security", "denied")]
        ]],
        ["device", "Device", devices.length && [
            ["Completed requests", deviceTotal("completed")],
            ["Failed requests", deviceTotal("failed")],
            ["Cancelled requests", deviceTotal("cancelled")]
        ]],
        ["network", "Network", result.network_metrics && [
            ["Delivered packets", result.network_metrics.delivered],
            ["Dropped packets", result.network_metrics.dropped]
        ]]
    ];

    const enabled = managers.filter(([, , metrics]) => metrics);
    const ids = enabled.map(([id]) => id).join(" ");
    // Keep the manager links mounted during Run so keyboard focus can stay on them.
    if (summaryManagers.dataset.managers !== ids || !summaryManagers.childElementCount) {
        summaryManagers.replaceChildren(...enabled.map(createSummaryCard));
        summaryManagers.dataset.managers = ids;
    }
    const values = summaryManagers.querySelectorAll("dd");
    enabled.flatMap(([, , metrics]) => metrics).forEach(([, value], index) => {
        values[index].textContent = value ?? "\u2014";
    });
}

function createSummaryCard([id, name, metrics]) {
    const card = document.createElement("section");
    card.className = "card";
    const heading = document.createElement("h2");
    const link = document.createElement("a");
    link.href = "#" + id;
    link.dataset.manager = id;
    link.textContent = name + " Manager";
    heading.append(link);
    const list = document.createElement("dl");
    list.className = "metric-grid run-summary-metrics";
    for (const [label] of metrics) {
        const metric = document.createElement("div");
        metric.className = "metric";
        const term = document.createElement("dt");
        term.textContent = label;
        metric.append(term, document.createElement("dd"));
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
