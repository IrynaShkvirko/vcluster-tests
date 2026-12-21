from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from framework.api.projects import Project
from framework.cleanup import SELECTOR, is_stale, sweep

pytestmark = pytest.mark.unit

NOW = datetime(2026, 12, 21, 12, 0, tzinfo=UTC)


def make_project(name: str, created_at: str, deleting: bool = False) -> Project:
    meta: dict[str, Any] = {"name": name, "creationTimestamp": created_at}
    if deleting:
        meta["deletionTimestamp"] = created_at
    return Project.from_api({"metadata": meta, "spec": {}})


class FakeProjects:
    def __init__(self, items: list[Project]) -> None:
        self.items = items
        self.deleted: list[str] = []
        self.selector = ""

    def list(self, label_selector: str | None = None) -> list[Project]:
        self.selector = label_selector or ""
        return self.items

    def delete_if_exists(self, name: str) -> None:
        self.deleted.append(name)


def test_is_stale() -> None:
    assert is_stale("2026-12-21T09:00:00Z", timedelta(hours=2), NOW)
    assert not is_stale("2026-12-21T11:00:00Z", timedelta(hours=2), NOW)


def test_sweep_deletes_only_old_projects_not_already_deleting() -> None:
    fake = FakeProjects(
        [
            make_project("old", "2026-12-21T08:00:00Z"),
            make_project("recent", "2026-12-21T11:30:00Z"),
            make_project("old-deleting", "2026-12-21T08:00:00Z", deleting=True),
        ]
    )
    removed = sweep(fake, timedelta(hours=2), now=NOW)  # type: ignore[arg-type]

    assert removed == fake.deleted == ["old"]
    assert fake.selector == SELECTOR


def test_project_from_api_maps_fields() -> None:
    project = Project.from_api(
        {
            "metadata": {"name": "p1", "labels": {"a": "b"}, "resourceVersion": "7"},
            "spec": {"displayName": "P1", "description": "d", "owner": {"user": "admin"}},
        }
    )
    assert (project.name, project.display_name, project.owner) == ("p1", "P1", "admin")
    assert (project.labels, project.resource_version, project.deleting) == ({"a": "b"}, "7", False)
