"""Test data builders: valid defaults, override only what a test cares about."""

import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from framework.api.client import ApiError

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


# Defaults of a fresh Platform install: the built-in template and the host cluster it runs on.
DEFAULT_VCLUSTER_TEMPLATE = "vcluster-pro-template"
DEFAULT_CONTROL_PLANE_CLUSTER = "loft-cluster"


def vcluster_payload(
    name: str | None = None,
    *,
    display_name: str | None = None,
    template: str = DEFAULT_VCLUSTER_TEMPLATE,
    cluster: str = DEFAULT_CONTROL_PLANE_CLUSTER,
    owner: str = "admin",
    labels: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Same shape the UI sends when creating a cluster from a template."""
    name = name or unique_name("vc")
    return {
        "apiVersion": "management.loft.sh/v1",
        "kind": "VirtualClusterInstance",
        "metadata": {"name": name, "labels": {**MANAGED_BY, **(labels or {})}},
        "spec": {
            "displayName": display_name or name,
            "owner": {"user": owner},
            "templateRef": {"name": template},
            "clusterRef": {"cluster": cluster},
        },
    }


def user_payload(
    name: str | None = None,
    *,
    display_name: str | None = None,
    labels: dict[str, str] | None = None,
) -> dict[str, Any]:
    """A user with no permissions beyond what the Platform gives every user."""
    name = name or unique_name("user")
    return {
        "apiVersion": "management.loft.sh/v1",
        "kind": "User",
        "metadata": {"name": name, "labels": {**MANAGED_BY, **(labels or {})}},
        "spec": {"username": name, "subject": name, "displayName": display_name or name},
    }


def team_payload(
    name: str | None = None,
    *,
    display_name: str | None = None,
    users: list[str] | None = None,
    labels: dict[str, str] | None = None,
) -> dict[str, Any]:
    name = name or unique_name("team")
    return {
        "apiVersion": "management.loft.sh/v1",
        "kind": "Team",
        "metadata": {"name": name, "labels": {**MANAGED_BY, **(labels or {})}},
        "spec": {"displayName": display_name or name, "users": users or []},
    }


# vcluster chart version of the built-in template on Platform 5.0.1; the API requires one.
DEFAULT_VCLUSTER_CHART_VERSION = "0.38.1"


def vcluster_template_payload(
    name: str | None = None,
    *,
    display_name: str | None = None,
    chart_version: str = DEFAULT_VCLUSTER_CHART_VERSION,
    values: str = "sync:\n  toHost:\n    ingresses:\n      enabled: true\n",
    access: list[dict[str, Any]] | None = None,
    labels: dict[str, str] | None = None,
) -> dict[str, Any]:
    """A template; `access` rules (e.g. [{"verbs": ["get"], "users": [name]}]) share it."""
    name = name or unique_name("tpl")
    spec: dict[str, Any] = {
        "displayName": display_name or name,
        "template": {"helmRelease": {"chart": {"version": chart_version}, "values": values}},
    }
    if access is not None:
        spec["access"] = access
    return {
        "apiVersion": "management.loft.sh/v1",
        "kind": "VirtualClusterTemplate",
        "metadata": {"name": name, "labels": {**MANAGED_BY, **(labels or {})}},
        "spec": spec,
    }


def create_tracked[T](
    create: Callable[[dict[str, Any]], T], payload: dict[str, Any], created: list[str]
) -> T:
    """Record the name before the request: if the server creates the object but the client then
    raises (e.g. a schema mismatch in the response), it is still deleted after the test. If the
    server refuses (ApiError), forget it: nothing was created, and on a 409 the existing object
    isn't ours to delete."""
    name = payload["metadata"]["name"]
    created.append(name)
    try:
        return create(payload)
    except ApiError:
        created.remove(name)
        raise
