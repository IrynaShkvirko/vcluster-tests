import re

import pytest

from framework.factories import MANAGED_BY, new_run_id, project_payload, unique_name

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
