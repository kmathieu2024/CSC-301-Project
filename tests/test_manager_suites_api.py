from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys
from threading import Event

import pytest

import app as simulator
from src import manager_suites as suites


URL = "/api/testing/manager-suite"


@pytest.mark.parametrize("body,code", [
    ({"manager": "unknown"}, "unknown_manager"),
    ({"manager": ["memory"]}, "unknown_manager"),
    ({"manager": "memory", "flags": ["-k", ""]}, "invalid_request"),
    ({"manager": "memory", "path": "tests"}, "invalid_request"),
    ({"manager": "memory", "command": "pytest"}, "invalid_request"),
    ({"manager": "memory", "env": {}}, "invalid_request"),
])
def test_suite_api_rejects_unknown_ids_and_extra_fields(monkeypatch, body, code):
    monkeypatch.setattr(simulator, "run_manager_suite", lambda _: pytest.fail("Unexpected suite launch"))
    response = simulator.app.test_client().post(URL, json=body)
    assert response.status_code == 400
    assert response.json["code"] == code


def test_suite_api_serializes_runs_and_releases_lock(monkeypatch):
    entered, release = Event(), Event()

    def hold(manager):
        entered.set()
        assert release.wait(5)
        return {"status": "passed", "manager_seen": manager}

    monkeypatch.setattr(simulator, "run_manager_suite", hold)
    with ThreadPoolExecutor(max_workers=1) as pool:
        first = pool.submit(simulator.app.test_client().post, URL, json={"manager": "memory"})
        try:
            assert entered.wait(5)
            response = simulator.app.test_client().post(URL, json={"manager": "file"})
            assert response.status_code == 409
            assert response.json["code"] == "busy"
        finally:
            release.set()
        assert first.result(timeout=5).json["manager_seen"] == "memory"
    assert simulator.app.test_client().post(URL, json={"manager": "file"}).json["status"] == "passed"


@pytest.mark.parametrize("outcome,code", [
    ("timeout", "timeout"), ("missing_pytest", "missing_dependency"),
    ("missing_dependency", "missing_dependency"), ("collection_error", "collection_error"),
    ("no_tests", "no_tests"),
])
def test_runner_error_classification_and_fixed_invocation(monkeypatch, outcome, code):
    monkeypatch.setenv("PYTEST_ADDOPTS", "--collect-only")

    def launch(arguments, **options):
        assert arguments[:4] == [sys.executable, "-m", "src.manager_suites", "memory"]
        assert len(arguments) == 5
        assert options["cwd"] == suites.ROOT
        assert options["timeout"] == suites.TIMEOUT_SECONDS
        assert options["env"]["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] == "1"
        assert "PYTEST_ADDOPTS" not in options["env"]
        assert not options.get("shell")
        if outcome == "timeout":
            raise subprocess.TimeoutExpired(arguments, options["timeout"])
        if outcome == "missing_pytest":
            return subprocess.CompletedProcess(arguments, 1, "", "No module named 'pytest'")
        Path(arguments[-1]).write_text(json.dumps({
            "diagnostic_error": None if outcome == "no_tests" else outcome,
            "counts": dict.fromkeys(suites.COUNT_KEYS, 0), "collected": 0, "diagnostics": [],
        }), encoding="utf-8")
        return subprocess.CompletedProcess(arguments, 5 if outcome == "no_tests" else 2, "", "")

    monkeypatch.setattr(suites.subprocess, "run", launch)
    response = simulator.app.test_client().post(URL, json={"manager": "memory"})
    assert response.status_code == 200
    assert response.json["status"] == "error"
    assert response.json["code"] == code


def test_report_records_pytest_comparisons_skips_and_xpasses(tmp_path):
    fixture = tmp_path / "test_outcomes.py"
    fixture.write_text("""
import pytest

def test_failure():
    actual, expected = 3, 4
    assert actual == expected

@pytest.mark.skip(reason="example")
def test_skip():
    pass

@pytest.mark.xfail(reason="example")
def test_expected_failure():
    assert False

@pytest.mark.xfail(reason="example")
def test_unexpected_pass():
    pass

@pytest.mark.xfail(reason="example", strict=True)
def test_strict_unexpected_pass():
    pass
""", encoding="utf-8")
    report = tmp_path / "report.json"
    script = (
        "import sys, pytest; from pathlib import Path; from src.manager_suites import SuiteReport; "
        "sys.exit(pytest.main(['-q', '--tb=short', '-p', 'no:cacheprovider', "
        "'--rootdir', str(Path(sys.argv[1]).parent), sys.argv[1]], "
        "plugins=[SuiteReport(Path(sys.argv[2]))]))"
    )
    child = subprocess.run([sys.executable, "-c", script, str(fixture), str(report)],
                           capture_output=True, text=True, timeout=15,
                           env={**suites.os.environ, "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"})
    assert child.returncode == 1, child.stdout + child.stderr
    result = json.loads(report.read_text(encoding="utf-8"))
    assert result["counts"] == {"passed": 0, "failed": 1, "skipped": 1, "xfailed": 1, "xpassed": 2}
    assert any("assert 3 == 4" in item["detail"] for item in result["diagnostics"])
    assert any(item["outcome"] == "xpassed_strict" for item in result["diagnostics"])
