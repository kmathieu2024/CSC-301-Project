import json

import pytest
from playwright.sync_api import expect

from tests.test_dashboard import enter_process, upload_json
from tests.test_manager_exports import download, tab
from tests.test_visualization import dashboard_url


def run_test(page, manager):
    tab(page, "Testing Center")
    page.locator(f"#{manager}-test-run").press("Enter")


def assert_outcomes(page, passed, failed=0, pending=0):
    expect(page.locator(".active-page")).to_have_attribute("id", "testing")
    expect(page.locator("#test-outcome-counts")).to_have_text(
        f"Pass: {passed} · Fail: {failed} · Pending: {pending}"
    )
    for status, count in [("pass", passed), ("fail", failed), ("pending", pending)]:
        expect(page.locator(f"#test-check-body td.test-{status}")).to_have_count(count)
        segment = page.locator(f"#test-outcome-bar .test-{status}")
        expect(segment).to_have_count(int(count > 0))
        if count:
            assert segment.evaluate("element => Number(element.style.flexGrow)") == count


@pytest.mark.parametrize("manager,count,time", [("memory", 4, 5), ("file", 9, 5), ("integration", 11, 6)])
def test_testing_center_runs_fixture_and_exports_completed_snapshot(page, dashboard_url, manager, count, time):
    page.goto(dashboard_url)
    assert page.locator("#load-memory-test, #load-file-test").count() == 0
    requests = []
    page.on("request", lambda request: requests.append(request.url.rsplit("/", 1)[-1])
            if "/api/" in request.url else None)
    run_test(page, manager)
    expect(page.locator("#test-status")).to_contain_text("Pass:")
    assert requests == ["validate", "start", "run"]
    assert_outcomes(page, count)
    rows = page.locator("#test-check-body tr").evaluate_all(
        "rows => rows.map(row => Array.from(row.cells, cell => cell.textContent))"
    )
    assert all(expected == actual for _, expected, actual, _ in rows)
    if manager == "file":
        assert ["Missing-file error reported", "true", "true", "Pass"] in rows
    if manager == "integration":
        assert ["Process P blocked time", "5", "5", "Pass"] in rows
        assert ["Network packets delivered", "1", "1", "Pass"] in rows

    tab(page, "Process Manager")
    process_export = download(page, "#export-results-button", "simulation-results.json")
    tab(page, "Results")
    expect(page.locator("#run-summary-status")).to_have_text(f"Simulation time: {time} | Completed")
    assert download(page, "#summary-export-results-button", "simulation-results.json") == process_export
    assert json.loads(process_export)["current_time"] == time


def test_file_retries_use_fresh_filesystem(page, dashboard_url):
    page.goto(dashboard_url)
    attempts = []
    for _ in range(2):
        with page.expect_response("**/api/start") as start:
            run_test(page, "file")
        assert not start.value.json()["file_tree"]["children"]
        expect(page.locator("#test-status")).to_contain_text("Pass:")
        assert_outcomes(page, 9)
        attempts.append(page.locator("#test-check-body").inner_text())
    assert attempts[0] == attempts[1]


def test_mismatched_snapshot_is_failed_assertion_and_can_retry(page, dashboard_url):
    page.goto(dashboard_url)

    def mismatch(route):
        response = route.fetch()
        snapshot = response.json()
        snapshot["memory_metrics"]["evictions"] = 0
        route.fulfill(response=response, json=snapshot)

    page.route("**/api/run", mismatch)
    run_test(page, "memory")
    expect(page.locator("#test-status")).to_contain_text("Fail:")
    expect(page.locator("#test-error")).to_be_empty()
    assert_outcomes(page, 3, failed=1)
    row = page.get_by_role("row").filter(has_text="evictions")
    expect(row.get_by_role("cell")).to_have_text(["evictions", "1", "0", "Fail"])
    page.unroute("**/api/run")
    run_test(page, "memory")
    expect(page.locator("#test-status")).to_contain_text("Pass:")
    assert_outcomes(page, 4)


@pytest.mark.parametrize("action,label", [("validate", "Load error"), ("run", "Execution error")])
def test_request_errors_clear_counts_and_allow_retry(page, dashboard_url, action, label):
    page.goto(dashboard_url)
    run_test(page, "memory")
    expect(page.locator("#test-status")).to_contain_text("Pass:")
    page.route("**/api/" + action, lambda route: route.fulfill(
        status=503, json={"error": "Test service unavailable"}
    ))
    run_test(page, "file")
    expect(page.locator("#test-error")).to_contain_text(label + ": Test service unavailable")
    expect(page.locator("#test-status")).to_be_empty()
    expect(page.locator("#test-outcome-counts")).to_be_hidden()
    expect(page.locator("#test-outcome-bar")).to_be_hidden()
    expect(page.locator("#test-check-body tr")).to_have_count(0)
    page.unroute("**/api/" + action)
    run_test(page, "file")
    expect(page.locator("#test-status")).to_contain_text("Pass:")
    expect(page.locator("#test-error")).to_be_empty()
    assert_outcomes(page, 9)


def test_pending_counts_and_busy_controls_prevent_competing_test(page, dashboard_url):
    page.goto(dashboard_url)
    tab(page, "Testing Center")
    expect(page.locator("#test-outcome-bar")).to_be_hidden()
    expect(page.locator("#test-outcome-counts")).to_be_hidden()
    pending = []
    page.route("**/api/run", lambda route: pending.append(route))
    with page.expect_request("**/api/run"):
        run_test(page, "file")
    assert_outcomes(page, 0, pending=9)
    expect(page.locator("#test-results-title")).to_have_text("File test results")
    for manager in ["memory", "file", "integration"]:
        expect(page.locator(f"#{manager}-test-run")).to_be_disabled()
    page.evaluate("runManagerTest('memory')")
    assert len(pending) == 1
    pending[0].continue_()
    expect(page.locator("#test-status")).to_contain_text("Pass:")
    assert_outcomes(page, 9)
    expect(page.locator("#memory-test-run")).to_be_enabled()


def test_newer_editor_draft_supersedes_pending_fixture_load(page, dashboard_url):
    page.goto(dashboard_url)
    pending = []
    page.route("**/six-manager-demo.json", lambda route: pending.append(route))
    with page.expect_request("**/six-manager-demo.json"):
        run_test(page, "integration")
    assert_outcomes(page, 0, pending=11)
    tab(page, "Process Manager")
    page.locator("#process-id").fill("New draft")
    pending[0].continue_()
    tab(page, "Testing Center")
    expect(page.locator("#test-error")).to_contain_text("superseded")
    expect(page.locator("#test-outcome-counts")).to_be_hidden()
    expect(page.locator("#process-id")).to_have_value("New draft")
    expect(page.locator("#export-results-button")).to_be_disabled()


@pytest.mark.parametrize("manager", ["memory", "file"])
def test_fixture_clears_invalid_file_add_draft(page, dashboard_url, manager):
    page.goto(dashboard_url)
    tab(page, "Process Manager")
    enter_process(page, burst="5")
    tab(page, "File Manager")
    page.locator("#file-request-offset").fill("0")
    page.locator("#file-request-command").fill(" ")
    page.locator("#file-request-save").click()
    expect(page.locator("#file-request-command-error")).not_to_be_empty()
    run_test(page, manager)
    expect(page.locator("#test-status")).to_contain_text("Pass:")
    expect(page.locator("#file-request-command-error")).to_be_empty()
    expect(page.locator("#file-request-command")).to_have_value("")
    expect(page.locator("#file-request-offset")).to_have_value("")


def test_rejected_edit_preserves_verdict_and_accepted_upload_clears_it(page, dashboard_url):
    page.goto(dashboard_url)
    run_test(page, "file")
    expect(page.locator("#test-status")).to_contain_text("Pass:")
    tab(page, "File Manager")
    page.locator("#file-request-offset").fill("5")
    page.locator("#file-request-command").fill(" ")
    page.locator("#file-request-save").click()
    expect(page.locator("#file-request-offset-error")).not_to_be_empty()
    before = page.evaluate("resultsJson")
    tab(page, "Process Manager")
    upload_json(page, {"algorithm": "FCFS", "processes": []})
    expect(page.locator("#process-error")).to_contain_text("Upload failed")
    expect(page.locator("#file-request-offset")).to_have_value("5")
    expect(page.locator("#file-request-command")).to_have_value(" ")
    assert page.evaluate("resultsJson") == before
    expect(page.locator("#test-status")).to_contain_text("Pass:")
    upload_json(page, {"algorithm": "FCFS", "processes": [{"pid": "P1", "arrival_time": 0, "burst_time": 1}]})
    expect(page.locator("#upload-status")).to_contain_text("Loaded")
    expect(page.locator("#file-request-command-error")).to_be_empty()
    expect(page.locator("#file-request-offset")).to_have_value("")
    expect(page.locator("#test-status")).to_have_text("Choose a test to begin.")
    expect(page.locator("#test-outcome-counts")).to_be_hidden()
