// Comparison has its own request state and never changes simulation inputs/results.
const comparisonForm = document.getElementById("memory-comparison-form");
const comparisonResults = document.getElementById("comparison-results");
const comparisonStatus = document.getElementById("comparison-status");
const comparisonError = document.getElementById("comparison-error");
const comparisonChart = document.getElementById("comparison-chart");
const comparisonCounts = [["hits", "Hits"], ["faults", "Faults"], ["evictions", "Evictions"]];
const comparisonPolicies = ["fifo", "lru"];
let comparingMemory = false;

function clearMemoryComparison() {
    comparisonResults.hidden = true;
    document.getElementById("comparison-body").replaceChildren();
    comparisonChart.replaceChildren();
    comparisonStatus.textContent = "";
    comparisonError.textContent = "";
}

function renderComparisonChart(result) {
    const make = (tag, attributes, text) => {
        const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
        for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
        if (text !== undefined) node.textContent = text;
        return node;
    };
    const text = (x, y, label, attributes = {}) => make("text",
        {x, y, "text-anchor": "middle", ...attributes}, label);
    const max = Math.max(1, ...comparisonCounts.flatMap(([key]) =>
        comparisonPolicies.map(policy => result[policy][key])));
    const baseline = 190;
    const height = 130;
    const tickStep = Math.ceil(max / 4);
    comparisonChart.append(text(220, 19, "FIFO vs. LRU page replacement", {class: "comparison-chart-title"}),
        text(29, 38, "Count"));
    for (const tick of new Set([0, tickStep, 2 * tickStep, 3 * tickStep, max])) {
        if (tick > max) continue;
        const y = baseline - tick / max * height;
        comparisonChart.append(
            make("line", {x1: 56, x2: 429, y1: y, y2: y, class: "comparison-gridline"}),
            text(48, y + 4, tick, {"text-anchor": "end"})
        );
    }
    for (const [index, [key, label]] of comparisonCounts.entries()) {
        const center = 116 + index * 124;
        for (const [policyIndex, policy] of comparisonPolicies.entries()) {
            const x = center + (policyIndex === 0 ? -24 : 24);
            const count = result[policy][key];
            const barHeight = count / max * height;
            const y = baseline - barHeight;
            comparisonChart.append(
                make("rect", {x: x - 17, y, width: 34, height: barHeight,
                    class: `comparison-bar ${policy}`, "data-metric": key, "data-policy": policy}),
                text(x, y - 5, count, {class: "comparison-bar-count"}),
                text(x, 209, policy.toUpperCase())
            );
        }
        comparisonChart.append(text(center, 231, label, {class: "comparison-chart-title"}));
    }
}

comparisonForm.addEventListener("input", event => {
    clearMemoryComparison();
    event.target.removeAttribute("aria-invalid");
    document.getElementById(event.target.id + "-error").textContent = "";
});

comparisonForm.addEventListener("submit", async event => {
    event.preventDefault();
    if (comparingMemory) return;
    clearMemoryComparison();
    let valid = true;
    const field = (name, message) => {
        const input = document.getElementById("comparison-" + name);
        const value = input.value.trim();
        const error = message(value);
        input.setAttribute("aria-invalid", String(Boolean(error)));
        document.getElementById(input.id + "-error").textContent = error;
        if (error) valid = false;
        return value;
    };
    const trace = field("addresses", value => {
        if (!/^\d+(?:(?:\s*,\s*|\s+)\d+)*$/.test(value) ||
            value.split(/[\s,]+/).some(address => !Number.isSafeInteger(Number(address))))
            return "Enter nonnegative whole byte addresses separated by commas or whitespace.";
        return "";
    });
    const positiveInteger = value => /^\d+$/.test(value) && Number.isSafeInteger(Number(value)) && Number(value) > 0
        ? "" : "Enter a positive whole number.";
    const frames = field("frame-count", positiveInteger);
    const pageSize = field("page-size", positiveInteger);
    if (!valid) return;

    comparingMemory = true;
    const controls = Array.from(comparisonForm.querySelectorAll("input, button"));
    controls.forEach(control => control.disabled = true);
    comparisonStatus.textContent = "Comparing FIFO and LRU…";
    try {
        const result = await sendRequest("memory/compare", {
            addresses: trace.split(/[\s,]+/).map(Number),
            frame_count: Number(frames), page_size: Number(pageSize)
        });
        const body = document.getElementById("comparison-body");
        for (const [key, label] of [["references", "References"], ...comparisonCounts,
            ["fault_rate", "Fault rate"]]) {
            const row = body.insertRow();
            row.insertCell().textContent = label;
            for (const policy of comparisonPolicies)
                row.insertCell().textContent = key === "fault_rate"
                    ? (result[policy][key] * 100).toFixed(1) + "%" : result[policy][key];
        }
        renderComparisonChart(result);
        comparisonResults.hidden = false;
        comparisonStatus.textContent = "Comparison complete. Fault rate is shown as a percentage.";
    } catch (error) {
        clearMemoryComparison();
        comparisonError.textContent = "Comparison failed: " + error.message;
    } finally {
        comparingMemory = false;
        controls.forEach(control => control.disabled = false);
    }
});
