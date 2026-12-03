const suiteForm = document.getElementById("manager-suite-form");
const suiteSelect = document.getElementById("manager-suite-select");
const suiteButton = document.getElementById("manager-suite-run");
const suiteStatus = document.getElementById("manager-suite-status");
const suiteError = document.getElementById("manager-suite-error");
const suiteCounts = document.getElementById("manager-suite-counts");
const suiteDiagnostics = document.getElementById("manager-suite-diagnostics");
const suiteDiagnosticBody = document.getElementById("manager-suite-diagnostic-body");
const suiteOutput = document.getElementById("manager-suite-output");

const suiteOutcomeLabels = {
    passed: "Passed", failed: "Failed", skipped: "Skipped",
    xfailed: "Expected failures", xpassed: "Unexpected passes"
};
const suiteDiagnosticLabels = {
    failed: "Fail", error: "Error", xfailed: "Expected failure",
    xpassed: "Unexpected pass", xpassed_strict: "Unexpected pass (strict)"
};

function clearSuiteResults() {
    suiteError.textContent = "";
    suiteCounts.textContent = "";
    suiteDiagnosticBody.replaceChildren();
    suiteOutput.textContent = "";
    suiteCounts.hidden = suiteDiagnostics.hidden = suiteOutput.hidden = true;
}

suiteSelect.addEventListener("change", () => {
    if (suiteButton.disabled) return;
    clearSuiteResults();
    suiteStatus.textContent = "Ready to run the " + suiteSelect.selectedOptions[0].textContent + " suite.";
});

suiteForm.addEventListener("submit", async event => {
    event.preventDefault();
    if (suiteButton.disabled) return;

    const manager = suiteSelect.value;
    const name = suiteSelect.selectedOptions[0].textContent;
    suiteButton.disabled = suiteSelect.disabled = true;
    clearSuiteResults();
    suiteStatus.textContent = "Running the " + name + " suite…";

    try {
        const response = await fetch("/api/testing/manager-suite", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({manager})
        });
        const result = await response.json();
        if (!response.ok) throw new Error(result.message || "Suite request failed.");
        if (result.manager !== manager) throw new Error("The server returned a report for a different manager.");
        if (result.status === "error") {
            suiteStatus.textContent = name + " suite did not complete.";
            suiteError.textContent = result.message + " Select Run Suite to retry.";
        } else {
            suiteStatus.textContent = name + " suite: " + (result.status === "passed" ? "Pass." : "Fail.");
        }

        if (result.counts) {
            const counts = Object.entries(suiteOutcomeLabels).map(
                ([key, label]) => label + ": " + result.counts[key]);
            if (result.counts.subtests_passed) counts.push("Passed subtests: " + result.counts.subtests_passed);
            suiteCounts.textContent = counts.join(" · ");
            suiteCounts.hidden = false;
        }
        for (const item of result.diagnostics || []) {
            const row = suiteDiagnosticBody.insertRow();
            for (const value of [item.test, suiteDiagnosticLabels[item.outcome], item.detail])
                row.insertCell().textContent = value;
        }
        suiteDiagnostics.hidden = !suiteDiagnosticBody.rows.length;
        suiteOutput.textContent = result.output || "";
        suiteOutput.hidden = !result.output;
    } catch (error) {
        suiteStatus.textContent = name + " suite did not complete.";
        suiteError.textContent = error.message + " Select Run Suite to retry.";
    } finally {
        suiteButton.disabled = suiteSelect.disabled = false;
    }
});
