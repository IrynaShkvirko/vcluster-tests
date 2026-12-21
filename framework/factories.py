"""Test data builders: valid defaults, override only what a test cares about."""

import uuid
from datetime import UTC, datetime
from typing import Any

# Every object the tests create carries these labels, so leftovers can be found and removed.
MANAGED_BY = {"managed-by": "vcluster-tests"}
RUN_LABEL = "test-run"


def new_run_id() -> str:
    """Sortable and unique per test session, e.g. 20261221-131225-3fa1."""
    return f"{datetime.now(UTC):%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:4]}"


def unique_name(prefix: str) -> str:
    """A DNS-safe name that won't collide across tests or parallel runs."""
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


def project_payload(
    name: str | None = None,
    *,
    display_name: str | None = None,
    description: str = "Created by vcluster-tests",
    labels: dict[str, str] | None = None,
) -> dict[str, Any]:
    name = name or unique_name("proj")
    return {
        "apiVersion": "management.loft.sh/v1",
        "kind": "Project",
        "metadata": {"name": name, "labels": {**MANAGED_BY, **(labels or {})}},
        "spec": {"displayName": display_name or name, "description": description},
    }
