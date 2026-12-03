import json
from pathlib import Path

import pytest
from playwright.sync_api import expect

from tests.test_dashboard import upload_json
from tests.test_manager_exports import download, tab
from tests.test_visualization import dashboard_url


FIXTURE = Path(__file__).resolve().parents[1] / "test_data/milestone4/six_manager_integration.json"
PROCESS_EXPORT = "#export-results-button"
SUMMARY_EXPORT = "#summary-export-results-button"
NETWORK_OUTCOMES = ("submitted", "delivered", "dropped", "failed", "cancelled")


def assert_metric(page, manager, label, value):
    card = page.locator("#run-summary-managers section").filter(
        has=page.get_by_role("heading", name=f"{manager} Manager", exact=True)
    )
    expect(card.get_by_text(label, exact=True).locator("xpath=following-sibling::dd[1]")).to_have_text(str(value))


def assert_summary(page, snapshot, phase):
    expect(page.locator("#run-summary-status")).to_have_text(
        f"Simulation time: {snapshot['current_time']} | {phase}"
    )
    expect(page.locator("#run-summary-managers section")).to_have_count(6)
    processes = snapshot["processes"]
    completed = sum(process["state"] == "TERMINATED" for process in processes)
    assert_metric(page, "Process", "Completed processes", f"{completed} / {len(processes)}")
    assert_metric(page, "Process", "Accumulated blocked time (units)",
                  sum(process["blocked_time"] for process in processes))
    for manager, key, labels in [
        ("Memory", "memory_metrics", {"hits": "Page hits", "faults": "Page faults", "evictions": "Evictions"}),
        ("Network", "network_metrics", {key: f"{key.capitalize()} packets" for key in NETWORK_OUTCOMES}),
    ]:
        for metric, label in labels.items():
            assert_metric(page, manager, label, snapshot[key][metric])
    for manager, outcome, label in [
        ("File", "success", "Successful operations"), ("File", "error", "Operation errors"),
        ("Security", "allowed", "Allowed requests"), ("Security", "denied", "Denied requests"),
    ]:
        assert_metric(page, manager, label, sum(
            event["manager"] == manager.lower() and event["outcome"] == outcome
            for event in snapshot["events"]
        ))
    for outcome in ("completed", "failed", "cancelled"):
        assert_metric(page, "Device", f"{outcome.capitalize()} requests", sum(
            device[outcome] for device in snapshot["device_metrics"]["devices"].values()
        ))


def assert_downloads(page, phase):
    tab(page, "Process Manager")
    process_status = page.locator("#simulation-status").inner_text()
    process_export = download(page, PROCESS_EXPORT, "simulation-results.json")
    tab(page, "Results")
    summary_export = download(page, SUMMARY_EXPORT, "simulation-results.json")
    assert process_export == summary_export
    expect(page.locator("#run-summary-status")).to_have_text(process_status)
    snapshot = json.loads(summary_export)
    assert_summary(page, snapshot, phase)
    return snapshot


def run_to_completion(page):
    tab(page, "Process Manager")
    page.locator("#run-button").click()
    expect(page.locator("#simulation-status")).to_contain_text("Completed", timeout=15000)
    page.wait_for_function("!busy")


def assert_chart_matches_table(page):
    chart = page.get_by_role("img", name="FIFO and LRU comparison of hits, faults, and evictions")
    expect(chart).to_be_visible()
    expect(chart.locator(".comparison-bar")).to_have_count(6)
    counts = []
    for metric in ("hits", "faults", "evictions"):
        cells = page.locator("#comparison-body tr").filter(
            has=page.get_by_role("cell", name=metric.capitalize(), exact=True)
        ).get_by_role("cell")
        for index, policy in enumerate(("fifo", "lru"), 1):
            bar = chart.locator(f'[data-metric="{metric}"][data-policy="{policy}"]')
            count = bar.locator("xpath=following-sibling::*[1]")
            value = cells.nth(index).inner_text()
            expect(count).to_have_text(value)
            counts.append(int(value))
    heights = chart.locator(".comparison-bar").evaluate_all(
        "bars => bars.map(bar => Number(bar.getAttribute('height')))"
    )
    assert heights == [count / max(counts) * max(heights) for count in counts]
    return heights


def load_integration_workload(page, dashboard_url):
    page.goto(dashboard_url)
    tab(page, "Process Manager")
    page.locator("#process-file").set_input_files(FIXTURE)
    expect(page.locator("#upload-status")).to_contain_text("Loaded")


@pytest.mark.parametrize("phase", ["Paused", "Reset"])
def test_security_authentication_preserves_phase_time_and_downloads(page, dashboard_url, phase):
    load_integration_workload(page, dashboard_url)
    if phase == "Paused":
        for _ in range(2):
            page.locator("#step-button").click()
            page.wait_for_function("!busy")
        pending = []
        page.route("**/api/step", lambda route: pending.append(route))
        with page.expect_request("**/api/step"):
            page.locator("#run-button").click()
        page.locator("#pause-button").click()
        pending[0].continue_()
    else:
        page.locator("#step-button").click()
        page.wait_for_function("!busy")
        page.locator("#reset-button").click()
    page.wait_for_function("!busy")
    original = assert_downloads(page, phase)
    assert (original["current_time"] > 0) if phase == "Paused" else (original["current_time"] == 0)

    tab(page, "Security Manager")
    page.locator("#security-session-user").select_option("P")
    page.locator("#security-login").click()
    expect(page.locator("#security-current-session")).to_have_text("P")
    page.wait_for_function("!busy")
    logged_in = assert_downloads(page, phase)
    assert logged_in["security_current_session"] == "P"
    assert logged_in["security_login_statistics"]["successful"] == 1
    assert logged_in["audit_log"] != original["audit_log"]
    assert logged_in["current_time"] == original["current_time"]

    tab(page, "Security Manager")
    page.locator("#security-logout").click()
    expect(page.locator("#security-current-session")).to_have_text("None")
    page.wait_for_function("!busy")
    logged_out = assert_downloads(page, phase)
    assert logged_out["security_current_session"] is None
    assert logged_out["security_login_statistics"]["logouts"] == 1
    assert logged_out["current_time"] == original["current_time"]


def test_network_failure_summary_matches_both_downloads(page, dashboard_url):
    page.goto(dashboard_url)
    tab(page, "Scenario Builder")
    page.locator("#load-network-scenario").click()
    expect(page.locator("#scenario-load-status")).to_contain_text(
        "Loaded Network failure and rerouting"
    )
    run_to_completion(page)
    process_export = download(page, PROCESS_EXPORT, "simulation-results.json")
    tab(page, "Results")
    assert download(page, SUMMARY_EXPORT, "simulation-results.json") == process_export
    snapshot = json.loads(process_export)
    counts = snapshot["network_metrics"]
    for key in NETWORK_OUTCOMES:
        assert_metric(page, "Network", f"{key.capitalize()} packets", counts[key])
    assert (counts["submitted"], counts["failed"], counts["dropped"]) == (2, 1, 0)
    assert snapshot["network_packets"]["packet-1"]["path"] == ["ac", "cb"]


def test_malformed_summary_data_and_focus_survive_snapshot_refresh(page, dashboard_url):
    load_integration_workload(page, dashboard_url)
    page.locator("#step-button").click()
    page.wait_for_function("!busy")
    tab(page, "Results")
    snapshot = page.evaluate("JSON.parse(resultsJson)")
    link = page.get_by_role("link", name="Memory Manager", exact=True)
    link.focus()
    original_link = link.element_handle()
    # Reorder the tiles to ensure metric updates use keys.
    page.locator('[data-summary-manager="memory"] dl').evaluate("list => list.prepend(list.lastElementChild)")

    def refresh(**changes):
        modified = {key: value for key, value in snapshot.items()
                    if key not in ("events", "device_metrics")}
        modified.update(changes)
        page.evaluate("showResults", modified)
        expect(link).to_be_focused()
        assert original_link.evaluate("node => node === document.activeElement")

    for changes in [{}, {"events": {}, "device_metrics": {"devices": []}},
                    {"events": [None], "device_metrics": {"devices": {"wrong-device": {}}}}]:
        refresh(**changes)
        assert_metric(page, "File", "Successful operations", "—")
        assert_metric(page, "Security", "Denied requests", "—")
        assert_metric(page, "Device", "Completed requests", "—")
        assert_metric(page, "Memory", "Page faults", snapshot["memory_metrics"]["faults"])

    refresh(events=[], device_metrics={"devices": {"keyboard": {"completed": 0, "failed": "0", "cancelled": 0}}},
            network_metrics={**snapshot["network_metrics"], "submitted": 1, "failed": None})
    assert_metric(page, "File", "Successful operations", 0)
    assert_metric(page, "Security", "Denied requests", 0)
    assert_metric(page, "Device", "Completed requests", 0)
    assert_metric(page, "Device", "Failed requests", "—")
    assert_metric(page, "Network", "Submitted packets", 1)
    assert_metric(page, "Network", "Failed packets", "—")


def test_six_manager_summary_and_comparison_share_the_displayed_snapshot(page, dashboard_url):
    page.goto(dashboard_url)
    tab(page, "Results")
    expect(page.locator("#run-summary-status")).to_have_text("Simulation not started.")
    expect(page.locator(SUMMARY_EXPORT)).to_be_disabled()
    expect(page.locator(PROCESS_EXPORT)).to_be_disabled()
    tab(page, "Process Manager")
    page.locator("#process-file").set_input_files(FIXTURE)
    expect(page.locator("#upload-status")).to_contain_text("Loaded")
    page.locator("#step-button").click()
    page.wait_for_function("!busy")
    partial = assert_downloads(page, "In progress")
    assert any(process["state"] != "TERMINATED" for process in partial["processes"])

    page.get_by_role("link", name="Network Manager", exact=True).click()
    expect(page.locator(".active-page")).to_have_attribute("id", "network")
    expect(page.get_by_role("button", name="Network Manager", exact=True)).to_have_attribute("aria-current", "page")
    tab(page, "Results")
    page.get_by_role("link", name="Compare FIFO and LRU in Memory Manager").click()
    expect(page.locator("#memory-comparison")).to_be_focused()
    page.locator("#compare-memory").click()
    first = assert_chart_matches_table(page)
    page.locator("#comparison-addresses").fill("0, 0, 0, 0, 0")
    expect(page.locator("#comparison-chart")).to_be_hidden()
    expect(page.locator("#comparison-chart .comparison-bar")).to_have_count(0)
    page.locator("#compare-memory").click()
    assert assert_chart_matches_table(page) != first
    assert assert_downloads(page, "In progress") == partial

    run_to_completion(page)
    completed = assert_downloads(page, "Completed")
    assert completed["current_time"] == 6
    tab(page, "Process Manager")
    page.locator("#reset-button").click()
    page.wait_for_function("!busy")
    reset = assert_downloads(page, "Reset")
    assert reset["current_time"] == 0
    assert reset["audit_log"]
    assert not reset["events"]

    tab(page, "Process Manager")
    upload_json(page, {"algorithm": "FCFS", "memory": {"enabled": False}, "security": {"enabled": False},
                       "processes": [{"pid": "New", "arrival_time": 0, "burst_time": 1}]})
    expect(page.locator("#upload-status")).to_contain_text("Loaded")
    tab(page, "Results")
    expect(page.locator("#run-summary-status")).to_contain_text("Inputs changed")
    expect(page.locator("#run-summary-managers section")).to_have_count(0)
    expect(page.locator(SUMMARY_EXPORT)).to_be_disabled()
    expect(page.locator(PROCESS_EXPORT)).to_be_disabled()
    run_to_completion(page)
    tab(page, "Results")
    expect(page.locator("#run-summary-managers h2")).to_have_text(["Process Manager", "File Manager"])


def test_summary_security_denials_reset_even_when_audit_survives(page, dashboard_url):
    page.goto(dashboard_url)
    tab(page, "Process Manager")
    workload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    workload["security"]["roles"][0]["permissions"].remove("network:send")
    upload_json(page, workload)
    expect(page.locator("#upload-status")).to_contain_text("Loaded")
    run_to_completion(page)
    result = assert_downloads(page, "Completed")
    assert any(entry["outcome"] == "denied" for entry in result["audit_log"])
    assert_metric(page, "Security", "Denied requests", 1)
    tab(page, "Process Manager")
    page.locator("#reset-button").click()
    page.wait_for_function("!busy")
    reset = assert_downloads(page, "Reset")
    assert reset["audit_log"] == result["audit_log"]
    assert_metric(page, "Security", "Denied requests", 0)


def test_summary_mirrors_step_error_and_clears_it_on_retry(page, dashboard_url):
    page.goto(dashboard_url)
    tab(page, "Process Manager")
    page.locator("#process-file").set_input_files(FIXTURE)
    expect(page.locator("#upload-status")).to_contain_text("Loaded")
    page.locator("#step-button").click()
    page.wait_for_function("!busy")
    partial = assert_downloads(page, "In progress")

    tab(page, "Process Manager")
    page.route("**/api/step", lambda route: route.fulfill(
        status=503, json={"error": "Simulation temporarily unavailable"}
    ))
    page.locator("#step-button").click()
    expect(page.locator("#simulation-error")).to_have_text("Simulation temporarily unavailable")
    assert assert_downloads(page, "In progress") == partial
    expect(page.locator("#run-summary-error")).to_have_text("Simulation temporarily unavailable")

    page.unroute("**/api/step")
    tab(page, "Process Manager")
    page.locator("#step-button").click()
    page.wait_for_function("!busy")
    expect(page.locator("#simulation-error")).to_be_empty()
    assert assert_downloads(page, "In progress") != partial
    expect(page.locator("#run-summary-error")).to_be_empty()
