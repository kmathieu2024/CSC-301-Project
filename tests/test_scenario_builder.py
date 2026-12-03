import json
from pathlib import Path

import pytest
from playwright.sync_api import expect

from tests.test_dashboard import upload_json
from tests.test_manager_exports import download, tab
from tests.test_visualization import dashboard_url


def load_scenario(page, scenario, name):
    tab(page, "Scenario Builder")
    button = page.locator(f"#load-{scenario}-scenario")
    button.focus()
    button.press("Enter")
    expect(page.locator("#scenario-load-status")).to_contain_text("Loaded " + name)
    expect(page.locator("#scenario-selection")).to_have_text(name)
    expect(page.locator(".active-page")).to_have_attribute("id", "scenario")


def test_integrated_scenario_edit_run_and_replace(page, dashboard_url):
    page.goto(dashboard_url)
    requests = []
    page.on("request", lambda request: requests.append(request.url.rsplit("/", 1)[-1])
            if "/api/" in request.url else None)
    load_scenario(page, "six-manager", "Six-manager integration")
    assert requests == ["validate"]
    actions = page.locator("#scenario-actions")
    expect(actions.get_by_role("button")).to_have_text([
        "Open Simulation Controls", "View Results", "Open Memory Manager",
        "Open File Manager", "Open Security Manager", "Open Device Manager",
        "Open Network Manager",
    ])
    actions.get_by_role("button", name="Open Memory Manager").press("Enter")
    expect(page.locator("#memory h1")).to_be_focused()
    page.locator("#memory-fault-latency").fill("2")
    tab(page, "Scenario Builder")
    actions.get_by_role("button", name="Open Simulation Controls").click()
    expect(page.get_by_role("button", name="Process Manager", exact=True)).to_have_attribute("aria-current", "page")
    page.locator("#run-button").click()
    expect(page.locator("#simulation-status")).to_contain_text("Completed", timeout=15000)
    page.wait_for_function("!busy")
    snapshot = json.loads(download(page, "#export-results-button", "simulation-results.json"))
    assert snapshot["current_time"] == 7
    assert snapshot["memory_metrics"]["fault_latency"] == 2
    assert {event["manager"] for event in snapshot["events"]} == {
        "process", "memory", "file", "security", "device", "network",
    }
    tab(page, "Scenario Builder")
    actions.get_by_role("button", name="Open Memory Manager").click()
    expect(page.locator("#memory-total-fault-latency")).to_have_text("2")
    tab(page, "Scenario Builder")
    actions.get_by_role("button", name="View Results").click()
    expect(page.locator("#results h1")).to_be_focused()
    expect(page.get_by_role("button", name="Results", exact=True)).to_have_attribute("aria-current", "page")
    if page.locator("#run-summary-status").count():
        expect(page.locator("#run-summary-status")).to_contain_text("Simulation time: 7")
        summary = page.locator("#run-summary-managers")
        expect(summary.locator("section")).to_have_count(6)
        assert json.loads(download(page, "#summary-export-results-button", "simulation-results.json")) == snapshot

    load_scenario(page, "network", "Network failure and rerouting")
    assert page.evaluate("collectSimulationInput().security.enabled") is False
    assert page.evaluate("resultsJson") == ""
    expect(page.locator("#export-results-button")).to_be_disabled()
    if page.locator("#summary-export-results-button").count():
        expect(page.locator("#summary-export-results-button")).to_be_disabled()
    actions.get_by_role("button", name="Open Simulation Controls").click()
    expect(page.locator("#simulation-status")).to_contain_text("Inputs changed")
    page.locator("#step-button").click()
    expect(page.locator("#export-results-button")).to_be_enabled()


@pytest.mark.parametrize("scenario,name,fixture", [
    ("memory", "Memory replacement", None),
    ("file", "File operations", None),
    ("network-jitter", "Network delivery jitter", "milestone4/network_jitter.json"),
    ("network-drop", "Network queue overflow", "milestone4/network_drop.json"),
    ("parallel", "Multicore comparison", "milestone4/parallel_comparison_demo.json"),
    ("memory-io", "Memory and device I/O", "memory_io_workload.json"),
])
def test_library_entry_uses_existing_workload(page, dashboard_url, scenario, name, fixture):
    page.goto(dashboard_url)
    with page.expect_request("**/api/validate") as validation:
        load_scenario(page, scenario, name)
    expected = (json.loads((Path("test_data") / fixture).read_text(encoding="utf-8"))
                if fixture else page.evaluate("managerTestWorkload", scenario))
    candidate = validation.value.post_data_json
    assert len(candidate["processes"]) == len(expected["processes"])
    for actual, original in zip(candidate["processes"], expected["processes"]):
        assert {key: actual[key] for key in original} == original
    assert not page.evaluate("started")
    assert page.evaluate("activeManagerTest") is None


@pytest.mark.parametrize("endpoint,error", [
    ("network-demo.json", "HTTP 503"), ("api/validate", "Workload validation failed"),
])
def test_failed_scenario_load_preserves_snapshot_and_drafts(page, dashboard_url, endpoint, error):
    page.goto(dashboard_url)
    load_scenario(page, "memory", "Memory replacement")
    tab(page, "Process Manager")
    page.locator("#step-button").click()
    page.wait_for_function("!busy")
    page.locator("#process-id").fill("unsaved-draft")
    snapshot = download(page, "#export-results-button", "simulation-results.json")
    workload = page.evaluate("collectSimulationInput()")
    page.route("**/" + endpoint, lambda route: route.fulfill(
        status=503, json={"error": "Workload validation failed"}
    ))
    tab(page, "Scenario Builder")
    page.locator("#load-network-scenario").click()
    expect(page.locator("#scenario-load-error")).to_contain_text(error)
    expect(page.locator("#scenario-load-error")).to_contain_text("retry")
    expect(page.locator("#scenario-selection")).to_have_text("Memory replacement")
    assert page.evaluate("collectSimulationInput()") == workload
    tab(page, "Process Manager")
    expect(page.locator("#process-id")).to_have_value("unsaved-draft")
    assert download(page, "#export-results-button", "simulation-results.json") == snapshot


@pytest.mark.parametrize("status", [200, 503])
def test_accepted_upload_owns_feedback_after_delayed_scenario_response(page, dashboard_url, status):
    page.goto(dashboard_url)
    tab(page, "Scenario Builder")
    pending = []
    page.route("**/network-demo.json", lambda route: pending.append(route))
    page.evaluate("""() => {
        const load = loadBuiltInScenario;
        loadBuiltInScenario = async scenario => {
            await load(scenario);
            window.scenarioLoadFinished = true;
        };
    }""")
    with page.expect_request("**/network-demo.json"):
        page.locator("#load-network-scenario").click()
    expect(page.locator("#scenario-load-status")).to_contain_text("Loading")

    tab(page, "Process Manager")
    upload_json(page, {"algorithm": "FCFS", "processes": [
        {"pid": "CUSTOM", "arrival_time": 0, "burst_time": 3},
    ]})
    expect(page.locator("#upload-status")).to_contain_text("Loaded 1 processes")
    accepted = page.evaluate("collectSimulationInput()")
    assert [process["pid"] for process in accepted["processes"]] == ["CUSTOM"]

    fixture = Path("test_data/milestone4/network_failure.json").read_text(encoding="utf-8")
    pending[0].fulfill(status=status, content_type="application/json", body=fixture)
    page.wait_for_function("window.scenarioLoadFinished === true")
    assert page.evaluate("collectSimulationInput()") == accepted
    expect(page.locator("#upload-status")).to_contain_text("Loaded 1 processes")
    tab(page, "Scenario Builder")
    expect(page.locator("#scenario-selection")).to_have_text("No built-in scenario loaded.")
    expect(page.locator("#scenario-actions")).to_be_hidden()
    expect(page.locator("#scenario-load-status")).to_be_empty()
    expect(page.locator("#scenario-load-error")).to_be_empty()
