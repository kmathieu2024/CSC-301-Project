import pytest
from playwright.sync_api import expect

from tests.test_manager_exports import download, tab
from tests.test_scenario_builder import load_scenario
from tests.test_visualization import dashboard_url


ENDPOINT = "**/api/testing/manager-suite"


def run_suite(page, manager):
    tab(page, "Testing Center")
    page.locator("#manager-suite-select").select_option(manager)
    page.locator("#manager-suite-run").click()


@pytest.mark.parametrize("manager", ["process", "memory", "file", "security", "device", "network"])
def test_each_suite_displays_real_pytest_report(page, dashboard_url, manager):
    page.goto(dashboard_url)
    with page.expect_response(ENDPOINT) as response:
        run_suite(page, manager)
    report = response.value.json()
    assert report["manager"] == manager
    assert report["collected"] > 0
    assert report["status"] in ("passed", "failed")
    expect(page.locator("#manager-suite-status")).to_have_text(
        f"{manager.capitalize()} suite: {'Pass' if report['exit_code'] == 0 else 'Fail'}."
    )
    labels = [
        f"{label}: {report['counts'][key]}" for key, label in [
            ("passed", "Passed"), ("failed", "Failed"), ("skipped", "Skipped"),
            ("xfailed", "Expected failures"), ("xpassed", "Unexpected passes"),
        ]
    ]
    if report["counts"].get("subtests_passed"):
        labels.append(f"Passed subtests: {report['counts']['subtests_passed']}")
    expect(page.locator("#manager-suite-counts")).to_have_text(" · ".join(labels))
    failing_checks = [item for item in report["diagnostics"] if item["outcome"] == "failed"]
    if failing_checks:
        diagnostics = page.locator("#manager-suite-diagnostic-body")
        expect(diagnostics).to_contain_text(failing_checks[0]["test"])
        assert failing_checks[0]["detail"] in diagnostics.inner_text()
    expect(page.locator(".active-page")).to_have_attribute("id", "testing")
    assert page.evaluate("resultsJson") == ""


def test_suite_preserves_modified_scenario_draft_and_both_exports(page, dashboard_url):
    page.goto(dashboard_url)
    load_scenario(page, "six-manager", "Six-manager integration")
    tab(page, "Memory Manager")
    page.locator("#memory-fault-latency").fill("2")
    tab(page, "Process Manager")
    page.locator("#step-button").click()
    page.wait_for_function("!busy")
    page.locator("#process-id").fill("unsubmitted draft")
    snapshot = download(page, "#export-results-button", "simulation-results.json")
    before = page.evaluate("({input: collectSimulationInput(), savedInput, started, resultsJson})")
    status = page.locator("#simulation-status").inner_text()

    run_suite(page, "file")
    expect(page.locator("#manager-suite-status")).to_have_text("File suite: Pass.")
    assert page.evaluate("({input: collectSimulationInput(), savedInput, started, resultsJson})") == before
    expect(page.locator("#process-id")).to_have_value("unsubmitted draft")
    expect(page.locator("#scenario-selection")).to_have_text("Six-manager integration (Modified)")
    tab(page, "Results")
    expect(page.locator("#run-summary-status")).to_have_text(status)
    assert download(page, "#summary-export-results-button", "simulation-results.json") == snapshot
    tab(page, "Process Manager")
    assert download(page, "#export-results-button", "simulation-results.json") == snapshot


def test_failed_assertion_busy_and_runner_errors_are_distinct_and_retryable(page, dashboard_url):
    page.goto(dashboard_url)
    pending = []
    page.route(ENDPOINT, lambda route: pending.append(route))
    with page.expect_request(ENDPOINT):
        run_suite(page, "memory")
    expect(page.locator("#manager-suite-status")).to_have_text("Running the Memory suite…")
    expect(page.locator("#manager-suite-run")).to_be_disabled()
    expect(page.locator("#manager-suite-select")).to_be_disabled()
    page.locator("#manager-suite-form").evaluate("form => form.requestSubmit()")
    assert len(pending) == 1
    pending[0].fulfill(status=409, json={"message": "A manager suite is already running."})
    expect(page.locator("#manager-suite-error")).to_contain_text("already running")
    expect(page.locator("#manager-suite-counts")).to_be_hidden()

    with page.expect_request(ENDPOINT):
        run_suite(page, "file")
    pending[1].fulfill(json={"manager": "file", "status": "error", "code": "timeout",
                             "message": "Suite exceeded the 45-second limit."})
    expect(page.locator("#manager-suite-status")).to_have_text("File suite did not complete.")
    expect(page.locator("#manager-suite-error")).to_contain_text("45-second limit")
    expect(page.locator("#manager-suite-counts")).to_be_hidden()

    with page.expect_request(ENDPOINT):
        run_suite(page, "memory")
    pending[2].fulfill(json={
        "manager": "memory", "status": "failed", "exit_code": 1,
        "counts": {"passed": 1, "failed": 1, "skipped": 0, "xfailed": 0, "xpassed": 0},
        "diagnostics": [{"test": "test_counts", "outcome": "failed", "detail": "assert 3 == 4"}],
    })
    expect(page.locator("#manager-suite-status")).to_have_text("Memory suite: Fail.")
    expect(page.locator("#manager-suite-error")).to_be_empty()
    expect(page.locator("#manager-suite-diagnostic-body td")).to_have_text(["test_counts", "Fail", "assert 3 == 4"])
    page.unroute(ENDPOINT)
    run_suite(page, "memory")
    expect(page.locator("#manager-suite-status")).to_have_text("Memory suite: Pass.")
    expect(page.locator("#manager-suite-diagnostics")).to_be_hidden()
