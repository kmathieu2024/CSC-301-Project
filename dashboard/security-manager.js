// Prepare detached input only; the shared backend validates roles and permissions.
function prepareSecurityImport(data) {
    const explicit = Object.hasOwn(data, "security");
    const editor = document.getElementById("security-config");
    const value = explicit ? (data.security === null ? {enabled: false} : data.security)
        : parseInputJson(editor.value);
    if (!value || typeof value !== "object" || Array.isArray(value))
        throw new Error("Security configuration must be a JSON object.");
    return {value, explicit, text: explicit ? JSON.stringify(value, null, 2) : editor.value};
}

function applySecurityImport(candidate) {
    if (candidate.explicit) document.getElementById("security-config").value = candidate.text;
    document.getElementById("security-config-error").textContent = "";
}

// Render Security Manager data returned in each simulation snapshot.
function renderSecurityManager(results) {
    const status = document.getElementById("security-status");
    const usersBody = document.getElementById("security-users-body");
    const rolesBody = document.getElementById("security-roles-body");
    const eventsBody = document.getElementById("security-events-body");
    const auditBody = document.getElementById("security-audit-body");
    const alertBody = document.getElementById("security-alerts-body");
    const loginStatsBody = document.getElementById("security-login-stats-body");

    status.textContent = results.security_enabled
        ? "Security is enabled. Access is deny-by-default."
        : "Security is disabled. File, Device, and Network requests retain legacy behavior.";

    const sessionSelect = document.getElementById("security-session-user");
    const loginButton = document.getElementById("security-login");
    const logoutButton = document.getElementById("security-logout");
    const sessionUser = results.security_current_session || "";
    const selectedUser = sessionSelect.value;
    sessionSelect.replaceChildren();
    const placeholder = document.createElement("option");
    placeholder.value = "";
    placeholder.textContent = results.security_enabled ? "Choose a user" : "Security is disabled";
    sessionSelect.appendChild(placeholder);
    (results.security_users || []).forEach(user => {
        const option = document.createElement("option");
        option.value = user.username;
        option.textContent = user.username + (user.active ? "" : " (disabled)");
        option.disabled = !user.active;
        sessionSelect.appendChild(option);
    });
    sessionSelect.disabled = !results.security_enabled;
    loginButton.disabled = !results.security_enabled;
    logoutButton.disabled = !results.security_enabled || !sessionUser;
    sessionSelect.value = sessionUser || selectedUser;

    const stats = results.security_login_statistics || {};
    document.getElementById("security-login-success-count").textContent = stats.successful || 0;
    document.getElementById("security-login-failed-count").textContent = stats.failed || 0;
    document.getElementById("security-logout-count").textContent = stats.logouts || 0;
    document.getElementById("security-current-session").textContent = sessionUser || "None";

    function renderRows(body, records, columns, emptyMessage) {
        body.replaceChildren();
        if (!records || records.length === 0) {
            const row = document.createElement("tr");
            const cell = document.createElement("td");
            cell.colSpan = columns.length;
            cell.textContent = emptyMessage;
            row.appendChild(cell);
            body.appendChild(row);
            return;
        }
        records.forEach(function (record) {
            const row = document.createElement("tr");
            columns.forEach(function (column) {
                const cell = document.createElement("td");
                const value = column(record);
                cell.textContent = value === null || value === undefined || value === ""
                    ? "—"
                    : typeof value === "object" ? JSON.stringify(value) : String(value);
                row.appendChild(cell);
            });
            body.appendChild(row);
        });
    }

    const perUserStats = Object.entries(stats.by_user || {}).map(([username, counters]) => ({
        username, ...counters
    }));
    renderRows(loginStatsBody, perUserStats, [
        user => user.username,
        user => user.successful,
        user => user.failed,
        user => user.logouts
    ], "No login activity recorded.");

    renderRows(usersBody, results.security_users || [], [
        user => user.username,
        user => (user.roles || []).join(", ") || "No roles (deny by default)",
        user => user.active ? "Active" : "Disabled"
    ], "No users configured.");

    renderRows(rolesBody, results.security_roles || [], [
        role => role.name,
        role => (role.permissions || []).join(", ") || "No permissions"
    ], "No roles configured.");

    renderRows(eventsBody, results.security_events || [], [
        event => event.timestamp,
        event => event.entity_id,
        event => event.action,
        event => event.resource,
        event => event.outcome,
        event => event.message
    ], "No security events recorded.");

    renderRows(alertBody, results.security_alerts || [], [
        event => event.timestamp,
        event => event.entity_id,
        event => event.alert_rule || "authorization_denied",
        event => event.severity,
        event => event.message
    ], "No security alerts recorded.");

    renderRows(auditBody, results.audit_log || [], [
        record => record.timestamp,
        record => record.actor,
        record => record.action,
        record => record.resource ?? record.entity_id,
        record => record.outcome,
        record => record.message
    ], "No audit records available.");
}


async function submitSecuritySessionAction(action) {
    const status = document.getElementById("security-session-status");
    const username = document.getElementById("security-session-user").value;
    if (action === "login" && !username) {
        status.textContent = "Select a user before starting a session.";
        return;
    }
    status.textContent = action === "login" ? "Selecting session…" : "Ending session…";
    try {
        const response = await fetch(`/api/security/${action}`, {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: action === "login" ? JSON.stringify({username}) : "{}"
        });
        const result = await response.json();
        if (result.security_enabled !== undefined) renderSecurityManager(result);
        status.textContent = response.ok
            ? (action === "login" ? `Active session: ${result.security_current_session}` : "You are logged out.")
            : (result.error || "Security session action failed.");
    } catch (error) {
        status.textContent = `Security session action failed: ${error.message}`;
    }
}

document.getElementById("security-login").addEventListener("click", () => {
    submitSecuritySessionAction("login");
});
document.getElementById("security-logout").addEventListener("click", () => {
    submitSecuritySessionAction("logout");
});
