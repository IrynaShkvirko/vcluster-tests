"""Allure report extras."""

from collections.abc import Mapping
from pathlib import Path


def write_environment(results_dir: str | Path, values: Mapping[str, str]) -> None:
    """Write the 'Environment' panel of the Allure report (environment.properties)."""
    path = Path(results_dir)
    path.mkdir(parents=True, exist_ok=True)
    lines = (f"{key}={value}" for key, value in values.items())
    (path / "environment.properties").write_text("\n".join(lines) + "\n")
