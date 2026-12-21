"""pytest plugin: writes api-coverage/api-coverage.md (+ .json) after every run that calls the API.

Ready for pytest-xdist: each worker saves its calls to a file; the main process merges them.
"""

import json
from pathlib import Path

import pytest

from framework.coverage import recorder, report
from framework.coverage.recorder import Call
from framework.coverage.spec import load_snapshot

OUTPUT_DIR = Path("api-coverage")
_RESULT = pytest.StashKey[report.Coverage]()


def _is_xdist_worker(config: pytest.Config) -> bool:
    return hasattr(config, "workerinput")


def pytest_configure(config: pytest.Config) -> None:
    if not _is_xdist_worker(config):
        for stale in OUTPUT_DIR.glob(".calls-*.json"):
            stale.unlink()


def pytest_sessionfinish(session: pytest.Session) -> None:
    config = session.config
    if _is_xdist_worker(config):
        worker = config.workerinput["workerid"]  # type: ignore[attr-defined]
        OUTPUT_DIR.mkdir(exist_ok=True)
        (OUTPUT_DIR / f".calls-{worker}.json").write_text(json.dumps(recorder.calls))
        return

    calls: list[Call] = list(recorder.calls)
    for dump in sorted(OUTPUT_DIR.glob(".calls-*.json")):
        calls += json.loads(dump.read_text())
        dump.unlink()
    if not calls:
        return  # e.g. unit tests only

    snapshot = load_snapshot()
    coverage = report.build(snapshot["operations"], calls)
    config.stash[_RESULT] = coverage

    OUTPUT_DIR.mkdir(exist_ok=True)
    (OUTPUT_DIR / "api-coverage.md").write_text(
        report.to_markdown(coverage, snapshot["platform_version"], snapshot["excluded_actions"])
    )
    summary = {
        "covered": len(coverage.covered),
        "total": coverage.total,
        "percent": round(coverage.percent, 1),
        "by_resource": coverage.by_resource,
        "covered_operations": {k: sorted(v) for k, v in sorted(coverage.covered.items())},
    }
    (OUTPUT_DIR / "api-coverage.json").write_text(json.dumps(summary, indent=2) + "\n")

    # Show the headline number in the Allure report's Environment panel.
    allure_dir = config.getoption("allure_report_dir", None)
    env_file = Path(allure_dir, "environment.properties") if allure_dir else None
    if env_file and env_file.exists():
        with env_file.open("a") as f:
            f.write(
                f"API.Coverage={coverage.percent:.1f}% "
                f"({len(coverage.covered)}/{coverage.total} operations)\n"
            )


def pytest_terminal_summary(terminalreporter: pytest.TerminalReporter) -> None:
    coverage = terminalreporter.config.stash.get(_RESULT, None)
    if coverage:
        terminalreporter.write_line(
            f"API coverage: {len(coverage.covered)}/{coverage.total} operations "
            f"({coverage.percent:.1f}%) -> {OUTPUT_DIR / 'api-coverage.md'}"
        )
