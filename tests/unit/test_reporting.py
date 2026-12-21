from pathlib import Path

import pytest

from framework.reporting import write_environment

pytestmark = pytest.mark.unit


def test_write_environment_creates_properties_file(tmp_path: Path) -> None:
    results = tmp_path / "allure-results"
    write_environment(results, {"Platform.Version": "5.0.1", "Python": "3.12"})
    text = (results / "environment.properties").read_text()
    assert text == "Platform.Version=5.0.1\nPython=3.12\n"
