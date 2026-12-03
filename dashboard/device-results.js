// Render detached Phase 4A snapshots. All workload text is inserted as textContent.
let lastDeviceSnapshot = null;
const deviceFormat = value => Number.isFinite(value) ? Number(value.toFixed(3)).toString() : "—";
const devicePercent = value => Number.isFinite(value) ? deviceFormat(value) + "%" : "—";

function clearDeviceResults() {
    lastDeviceSnapshot = null;
    renderDeviceResults(null);
}

function deviceTable(id, rows, columns, empty) {
    renderMemoryTable(id, rows, columns, empty);
}

function renderDeviceResults(result) {
    lastDeviceSnapshot = result;
    const devices = Object.entries(result?.devices || {});
    const requests = Object.entries(result?.device_requests || {});
    const metrics = result?.device_metrics;
    const elapsed = metrics?.elapsed_time ?? 0;
    document.getElementById("device-result-status").textContent = !result
        ? "Start a simulation to view device results."
        : devices.length ? `Device snapshot at time ${result.current_time}.` : "No devices configured for this simulation.";
    const summary = document.getElementById("device-summary");
    summary.replaceChildren();
    const terminal = requests.filter(([,r]) => r.finish_time !== null);
    const costs = metrics?.requests || {};
    const totals = Object.values(metrics?.devices || {});
    const total = key => totals.every(m => Number.isFinite(m?.[key]))
        ? totals.reduce((sum, m) => sum + m[key], 0) : null;
    const utilizationTotal = total("utilization");
    const completedTotal = total("completed");
    const values = [
        ["Completed / failed / cancelled", devices.length ? `${total("completed")} / ${total("failed")} / ${total("cancelled")}` : "—"],
        ["Average terminal queue wait (units)", terminal.length ? deviceFormat(terminal.reduce((s,[id]) => s + costs[id].queue_waiting_time, 0) / terminal.length) : "—"],
        ["Average terminal turnaround (units)", terminal.length ? deviceFormat(terminal.reduce((s,[id]) => s + costs[id].turnaround_time, 0) / terminal.length) : "—"],
        ["Aggregate throughput (completed / elapsed unit)", devices.length && elapsed > 0 && Number.isFinite(completedTotal)
            ? deviceFormat(completedTotal / elapsed) : "—"],
        ["Mean utilization across devices", devices.length && elapsed > 0 && Number.isFinite(utilizationTotal)
            ? devicePercent(utilizationTotal / devices.length) : "—"]
    ];
    for (const [label, value] of values) {
        const card = document.createElement("div"); card.className = "metric";
        const heading = document.createElement("h3"), text = document.createElement("p");
        heading.textContent = label; text.textContent = value;
        card.append(heading, text); summary.append(card);
    }
    deviceTable("device-status-body", devices.map(([id, d]) => [id, d.config.device_type, d.config.policy,
        d.state, d.active_request_id, d.queue.length, d.head_position, d.direction]), 8, "No registered devices.");
    // Status text remains legible without relying on color alone.
    for (const row of document.getElementById("device-status-body").rows) {
        if (row.cells.length !== 8) continue;
        const cell = row.cells[3];
        const badge = document.createElement("span"); badge.className = "state-badge device-state-" + cell.textContent.toLowerCase();
        badge.textContent = cell.textContent; cell.replaceChildren(badge);
    }
    deviceTable("device-metrics-body", devices.map(([id]) => {
        const m = metrics?.devices?.[id];
        if (!m) return [id, ...Array(12).fill("—")];
        const finished = requests.filter(([,r]) => r.spec.device_id === id && r.finish_time !== null);
        const turnaround = finished.length ? finished.reduce((sum,[key]) => sum + costs[key].turnaround_time, 0) / finished.length : null;
        return [id, m.completed, m.failed, m.cancelled, finished.length ? deviceFormat(m.average_waiting_time) : "—",
            deviceFormat(turnaround), elapsed > 0 ? devicePercent(m.utilization) : "—",
            elapsed > 0 ? deviceFormat(m.throughput) : "—", deviceFormat(m.busy_time), deviceFormat(m.idle_time),
            deviceFormat(m.unavailable_time), `${m.current_queue_length} / ${m.max_queue_length} / ${elapsed > 0 ? deviceFormat(m.average_queue_length) : "—"}`,
            devices.find(([key]) => key === id)[1].config.device_type === "DISK" ? m.head_movement : "—"];
    }), 13, "No device metrics available.");
    renderDeviceHistory();
    renderDeviceTimeline(result);
    renderDeviceHeadHistory(result);
    deviceTable("device-events-body", (result?.device_events || []).map(e => [e.timestamp, e.device_id,
        e.entity_id, e.request_id, e.event_type, e.outcome, e.message]), 7, "No device events recorded.");
}

function renderDeviceHistory() {
    const result = lastDeviceSnapshot;
    const filter = document.getElementById("device-history-filter").value.toLowerCase();
    const metrics = result?.device_metrics?.requests || {};
    deviceTable("device-history-body", Object.entries(result?.device_requests || {}).filter(([id,r]) =>
        `${id} ${r.pid} ${r.spec.device_id}`.toLowerCase().includes(filter)).map(([id,r]) => {
        const m = metrics[id];
        return [id, r.pid, r.spec.device_id, r.spec.operation, r.submitted_at, r.start_time,
            m?.service_start_time, r.finish_time, deviceFormat(m?.queue_waiting_time), deviceFormat(m?.seek_time),
            `${deviceFormat(m?.service_time)} / ${r.resolved_service_time}`, r.state, m?.reason];
    }), 13, filter ? "No matching device requests." : "No device requests submitted yet.");
}

function renderDeviceTimeline(result) {
    const container = document.getElementById("device-timeline"); container.replaceChildren();
    const intervals = [];
    for (const [id, r] of Object.entries(result?.device_requests || {})) {
        const end = r.start_time ?? r.finish_time ?? result.current_time;
        if (end > r.submitted_at) intervals.push({device: r.spec.device_id, label: `${id} Queue waiting`,
            start: r.submitted_at, end, kind: "wait"});
    }
    const kinds = {REQUEST_SEEK: ["seek", "Disk seek"], SERVICE: ["service", "Request service"], SCAN_ENDPOINT: ["endpoint", "SCAN endpoint"]};
    for (const operation of result?.device_timeline || []) {
        const [kind, label] = kinds[operation.kind];
        intervals.push({device: operation.device_id, label: `${operation.request_id ?? "Device"} ${label} (${operation.status})`,
            start: operation.started_at, end: operation.end, kind});
    }
    for (const event of result?.device_events || []) {
        if (["device_failed", "device_cancelled", "device_failure", "device_idle"].includes(event.event_type))
            intervals.push({device: event.device_id, label: `${event.request_id ?? "Device"} ${event.event_type}: ${event.message}`,
                start: event.timestamp, end: event.timestamp,
                kind: event.event_type === "device_idle" ? "recovery" : "failure"});
    }
    intervals.sort((a,b) => a.start-b.start);
    const scale = result?.current_time || 1;
    for (const interval of intervals) {
        const row = document.createElement("div"); row.className = "device-timeline-row";
        const label = document.createElement("div");
        label.textContent = `${interval.device} · ${interval.label} | ${interval.start}–${interval.end}`;
        const track = document.createElement("div"); track.className = "device-track";
        const bar = document.createElement("div"); bar.className = "device-bar device-" + interval.kind;
        bar.style.marginLeft = 100 * interval.start / scale + "%";
        bar.style.width = 100 * (interval.end-interval.start) / scale + "%";
        bar.title = label.textContent;
        track.append(bar); row.append(label, track); container.append(row);
    }
    if (!intervals.length) container.textContent = "No device activity recorded.";
}

document.getElementById("device-history-filter").oninput = renderDeviceHistory;


function renderDeviceHeadHistory(result) {
    const select = document.getElementById("device-head-disk");
    const previous = select.value;
    const disks = Object.keys(result?.device_head_history || {}).sort();
    select.replaceChildren();
    for (const id of disks) select.add(new Option(id, id));
    if (disks.includes(previous)) select.value = previous;
    select.disabled = !disks.length;
    const container = document.getElementById("device-head-plot");
    container.replaceChildren();
    const status = document.getElementById("device-head-status");
    const points = result?.device_head_history?.[select.value] || [];
    deviceTable("device-head-body", points.map(point => [point.sequence, point.timestamp,
        point.cylinder, point.event, point.source_cylinder, point.target_cylinder,
        point.movement, point.request_id]), 8, "No committed disk-head history.");
    if (!points.length) {
        status.textContent = result ? "No disks configured for this simulation." : "Start a simulation to view committed disk-head history.";
        return;
    }
    const disk = result.devices[select.value].config.disk;
    const last = points.at(-1);
    const total = result.device_metrics?.devices?.[select.value]?.head_movement;
    status.textContent = `${select.value}: current committed cylinder ${last.cylinder}; total committed movement ${deviceFormat(total)} cylinders; snapshot time ${result.current_time}.`;
    const ns = "http://www.w3.org/2000/svg";
    const element = (tag, attributes = {}, text = null) => {
        const node = document.createElementNS(ns, tag);
        for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
        if (text !== null) node.textContent = text;
        return node;
    };
    const svg = element("svg", {viewBox: "0 0 760 300", role: "img",
        "aria-labelledby": "device-head-svg-title device-head-svg-description"});
    svg.append(element("title", {id: "device-head-svg-title"}, `${select.value} committed disk-head position over simulation time`));
    svg.append(element("desc", {id: "device-head-svg-description"},
        `Horizontal axis: simulation time. Vertical axis: cylinder ${disk.min_cylinder} through ${disk.max_cylinder}. ${points.length} committed points; current cylinder ${last.cylinder}. Full values are in the following history table.`));
    const start = points[0].timestamp, end = result.current_time;
    // Divide only by a positive elapsed range. At zero time all commits share x.
    const x = time => end > start ? 76 + (time - start) / (end - start) * 650 : 76;
    const y = cylinder => 240 - (cylinder - disk.min_cylinder) /
        (disk.max_cylinder - disk.min_cylinder) * 210;
    svg.append(element("path", {d: "M76 30 V240 H726", fill: "none", stroke: "#374151"}));
    for (const cylinder of [disk.min_cylinder, disk.max_cylinder])
        svg.append(element("text", {x: 68, y: y(cylinder) + 5, "text-anchor": "end"}, String(cylinder)));
    svg.append(element("text", {x: 76, y: 261, "text-anchor": "start"}, String(start)));
    if (end > start) svg.append(element("text", {x: 726, y: 261, "text-anchor": "end"}, String(end)));
    svg.append(element("text", {x: 400, y: 290, "text-anchor": "middle"}, "Simulation time (units)"));
    svg.append(element("text", {x: 20, y: 135, transform: "rotate(-90 20 135)", "text-anchor": "middle"}, "Cylinder position"));
    let path = `M${x(start)} ${y(points[0].cylinder)}`;
    for (const point of points.slice(1)) path += ` H${x(point.timestamp)} V${y(point.cylinder)}`;
    path += ` H${x(end)}`;
    svg.append(element("path", {d: path, fill: "none", stroke: "#1d4ed8",
        "stroke-width": 2, class: "device-head-step"}));
    for (const point of points) {
        const px = x(point.timestamp), py = y(point.cylinder);
        const endpoint = point.event === "SCAN_ENDPOINT_COMPLETED";
        const marker = endpoint
            ? element("polygon", {points: `${px},${py-6} ${px+6},${py} ${px},${py+6} ${px-6},${py}`, fill: "#6d28d9"})
            : element("circle", {cx: px, cy: py, r: point.event === "INITIAL" ? 5 : 4, fill: "#1d4ed8"});
        marker.setAttribute("data-sequence", point.sequence);
        marker.setAttribute("data-event", point.event);
        marker.append(element("title", {}, `Sequence ${point.sequence}: time ${point.timestamp}, cylinder ${point.cylinder}, ${point.event}, movement ${point.movement}`));
        svg.append(marker);
    }
    container.append(svg);
}

document.getElementById("device-head-disk").onchange = () => renderDeviceHeadHistory(lastDeviceSnapshot);
