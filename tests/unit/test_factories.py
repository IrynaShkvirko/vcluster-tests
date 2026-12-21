import re
from typing import Any

import pytest

from framework.api.client import ApiError
from framework.factories import (
    MANAGED_BY,
    create_tracked,
    new_run_id,
    project_payload,
    unique_name,
)

pytestmark = pytest.mark.unit

DNS_LABEL = re.compile(r"^[a-z0-9]([-a-z0-9]*[a-z0-9])?$")


def test_unique_names_are_dns_safe_and_distinct() -> None:
    names = {unique_name("proj") for _ in range(100)}
    assert len(names) == 100
    assert all(DNS_LABEL.match(n) for n in names)


def test_run_id_is_a_valid_label_value() -> None:
    assert re.match(r"^\d{8}-\d{6}-[0-9a-f]{4}$", new_run_id())


def test_project_payload_defaults() -> None:
    payload = project_payload()
    name = payload["metadata"]["name"]
    assert name.startswith("proj-")
    assert payload["spec"]["displayName"] == name
    assert payload["metadata"]["labels"] == MANAGED_BY


def test_project_payload_overrides_keep_managed_by_label() -> None:
    payload = project_payload("p1", display_name="P", labels={"test-run": "r1"})
    assert payload["metadata"] == {"name": "p1", "labels": {**MANAGED_BY, "test-run": "r1"}}
    assert payload["spec"]["displayName"] == "P"


def _payload(name: str) -> dict[str, Any]:
    return {"metadata": {"name": name}}


def test_create_tracked_records_created_object() -> None:
    created: list[str] = []
    assert create_tracked(lambda p: "ok", _payload("a"), created) == "ok"
    assert created == ["a"]


def test_create_tracked_keeps_name_when_client_fails_after_create() -> None:
    # e.g. the server created it, then the response failed schema validation
    def create(payload: dict[str, Any]) -> None:
        raise AssertionError("schema mismatch")

    created: list[str] = []
    with pytest.raises(AssertionError):
        create_tracked(create, _payload("a"), created)
    assert created == ["a"]


def test_create_tracked_forgets_name_when_server_refuses() -> None:
    # e.g. 409: the name belongs to an existing object that cleanup must not delete
    def create(payload: dict[str, Any]) -> None:
        raise ApiError("POST", "/x", 409, {"message": "already exists"})

    created: list[str] = ["earlier"]
    with pytest.raises(ApiError):
        create_tracked(create, _payload("a"), created)
    assert created == ["earlier"]
