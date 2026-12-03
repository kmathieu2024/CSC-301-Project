"""Run the documented manager suites in a separate, bounded pytest process."""

import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Lock


ROOT = Path(__file__).resolve().parents[1]
TIMEOUT_SECONDS = 45
SUITE_LOCK = Lock()
SUITES = {
    "process": (
        "fcfs_baseline", "fcfs_pid_tie", "sjf_baseline", "sjf_pid_tie",
        "srtf_baseline", "srtf_ties", "rr_baseline", "rr_pid_arrivals",
        "priority_baseline", "priority_pid_tie", "priority_aging", "priority_minimum", "blocking",
    ),
    "memory": ("memory_integration",),
    "file": ("file_manager",),
    "security": ("security_manager",),
    "device": ("device_manager", "device_models", "device_scheduler", "device_validation"),
    "network": ("network_manager", "network_models", "network_routing", "network_scheduler", "network_validation"),
}
COUNT_KEYS = ("passed", "failed", "skipped", "xfailed", "xpassed")
DIAGNOSTIC_LIMIT = 4000


def run_manager_suite(manager):
    with TemporaryDirectory(prefix="csc301-suite-") as directory:
        report = Path(directory) / "report.json"
        environment = {key: value for key, value in os.environ.items()
                       if not key.upper().startswith("PYTEST_") and key.upper() != "PYTHONPATH"}
        environment["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
        environment["PYTHONIOENCODING"] = "utf-8"
        try:
            process = subprocess.run(
                [sys.executable, "-m", "src.manager_suites", manager, str(report)],
                cwd=ROOT, env=environment, capture_output=True, encoding="utf-8",
                errors="replace", timeout=TIMEOUT_SECONDS, check=False,
            )
        except subprocess.TimeoutExpired:
            return suite_error("timeout", f"Suite exceeded the {TIMEOUT_SECONDS}-second limit.")
        output = (process.stdout + "\n" + process.stderr).strip()[-DIAGNOSTIC_LIMIT:]
        if not report.is_file():
            if "No module named 'pytest'" in output:
                return suite_error("missing_dependency", "Pytest is required in the simulator’s Python environment.", output)
            return suite_error("runner_error", "Pytest did not produce a suite report.", output)
        result = json.loads(report.read_text(encoding="utf-8"))

    result["exit_code"] = process.returncode
    if result["diagnostic_error"]:
        kind = result["diagnostic_error"]
        message = {
            "missing_dependency": "A module required by the suite could not be imported.",
            "collection_error": "Pytest could not collect the suite.",
            "test_error": "Pytest encountered a setup or teardown error.",
        }[kind]
        result.update(suite_error(kind, message))
    elif process.returncode == 5:
        result.update(suite_error("no_tests", "Pytest collected zero tests."))
    elif process.returncode == 0:
        result.update(status="passed", message="Pytest completed successfully.")
    elif process.returncode == 1 and (result["counts"]["failed"] or result["counts"]["xpassed"]):
        result.update(status="failed", message="Pytest reported failing tests.")
    else:
        result.update(suite_error("runner_error", "Pytest did not complete normally.", output))
    del result["diagnostic_error"]
    return result


def suite_error(code, message, output=""):
    return {"status": "error", "code": code, "message": message, "output": output}


class SuiteReport:
    """Collect results from pytest's own terminal outcome categories."""

    def __init__(self, path):
        self.path = path

    def pytest_sessionfinish(self, session):
        stats = session.config.pluginmanager.get_plugin("terminalreporter").stats
        counts = {key: len(stats.get(key, [])) for key in COUNT_KEYS}
        if stats.get("subtests passed"):
            counts["subtests_passed"] = len(stats["subtests passed"])
        diagnostics = []
        diagnostic_error = None
        for category in ("error", "failed", "xpassed", "xfailed"):
            for report in stats.get(category, []):
                detail = report.longreprtext or getattr(report, "wasxfail", "")
                label = category
                if category == "error":
                    kind = ("missing_dependency" if "ModuleNotFoundError:" in detail else
                            "collection_error" if getattr(report, "when", "collect") == "collect" else "test_error")
                    if diagnostic_error not in ("missing_dependency", "collection_error") or kind == "missing_dependency":
                        diagnostic_error = kind
                if category == "failed" and detail.startswith("[XPASS(strict)]"):
                    counts["failed"] -= 1
                    counts["xpassed"] += 1
                    label = "xpassed_strict"
                diagnostics.append({"test": report.nodeid, "outcome": label,
                                    "detail": detail[-DIAGNOSTIC_LIMIT:]})
        self.path.write_text(json.dumps({
            "counts": counts, "collected": session.testscollected,
            "diagnostics": diagnostics, "diagnostic_error": diagnostic_error,
        }), encoding="utf-8")


if __name__ == "__main__":
    import pytest

    manager, report_path = sys.argv[1:]
    targets = [f"tests/test_{target}.py" for target in SUITES[manager]]
    sys.exit(pytest.main(["-vv", "--color=no", "--tb=short", "-p", "no:cacheprovider", *targets],
                         plugins=[SuiteReport(Path(report_path))]))
