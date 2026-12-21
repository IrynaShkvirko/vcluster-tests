import json

import pytest

from framework.coverage import report
from framework.coverage.recorder import Call
from framework.coverage.spec import Operation, Snapshot, extract_operations, load_snapshot, to_json

pytestmark = pytest.mark.unit

V1 = "/apis/management.loft.sh/v1"
PREFIX = "/kubernetes/management"


def op(method: str, path: str, action: str = "") -> Operation:
    return {"method": method, "path": V1 + path, "action": action}


OPS = [
    op("GET", "/projects", "list"),
    op("POST", "/projects", "post"),
    op("GET", "/projects/{name}", "get"),
    op("DELETE", "/projects/{name}", "delete"),
    op("GET", "/projects/{name}/members", "get"),
    op("GET", "/namespaces/{namespace}/virtualclusterinstances/{name}", "get"),
    op("POST", "/selves", "post"),
    op("GET", "/users", "list"),
]


def call(method: str, path: str, status: int = 200) -> Call:
    return {"method": method, "path": path, "status": status}


def test_extract_operations_skips_watch_and_non_methods() -> None:
    spec = {
        "paths": {
            V1 + "/projects": {
                "get": {"x-kubernetes-action": "list"},
                "parameters": [],
            },
            V1 + "/watch/projects": {"get": {"x-kubernetes-action": "watchlist"}},
            V1 + "/projects/{name}": {
                "delete": {"x-kubernetes-action": "delete"},
                "get": {"x-kubernetes-action": "get"},
            },
        }
    }
    assert [(o["method"], o["path"].removeprefix(V1)) for o in extract_operations(spec)] == [
        ("GET", "/projects"),
        ("DELETE", "/projects/{name}"),
        ("GET", "/projects/{name}"),
    ]


@pytest.mark.parametrize(
    ("path", "template"),
    [
        (f"{PREFIX}{V1}/projects", "/projects"),
        (f"{PREFIX}{V1}/projects/team-a", "/projects/{name}"),
        (f"{PREFIX}{V1}/projects/team-a/members", "/projects/{name}/members"),
        (
            f"{PREFIX}{V1}/namespaces/p-default/virtualclusterinstances/vc-1",
            "/namespaces/{namespace}/virtualclusterinstances/{name}",
        ),
        ("/auth/password/login", None),
        (f"{PREFIX}{V1}/projects/a/b/c", None),
    ],
)
def test_matcher(path: str, template: str | None) -> None:
    matched = report.Matcher(OPS).match(path)
    assert matched == (V1 + template if template else None)


def test_matcher_prefers_literal_segment_over_parameter() -> None:
    ops = [op("GET", "/projects/{name}"), op("GET", "/projects/export")]
    assert report.Matcher(ops).match(f"{PREFIX}{V1}/projects/export") == V1 + "/projects/export"


def test_build_counts_operations_statuses_and_resources() -> None:
    calls = [
        call("GET", f"{PREFIX}{V1}/projects/a"),
        call("GET", f"{PREFIX}{V1}/projects/b", 404),
        call("POST", f"{PREFIX}{V1}/projects", 201),
        call("PATCH", f"{PREFIX}{V1}/projects/a"),  # method not in the spec for this path
        call("POST", "/auth/password/login", 400),
    ]
    cov = report.build(OPS, calls)

    assert cov.total == len(OPS)
    assert cov.covered == {f"GET {V1}/projects/{{name}}": {200, 404}, f"POST {V1}/projects": {201}}
    assert cov.percent == pytest.approx(25.0)
    assert cov.by_resource["projects"] == [2, 5]
    assert cov.by_resource["users"] == [0, 1]
    assert cov.missing == {
        "projects": [
            f"DELETE {V1}/projects/{{name}}",
            f"GET {V1}/projects",
            f"GET {V1}/projects/{{name}}/members",
        ]
    }
    assert set(cov.outside_spec) == {
        f"PATCH {PREFIX}{V1}/projects/a",
        "POST /auth/password/login",
    }


def test_markdown_lists_headline_and_sections() -> None:
    cov = report.build(OPS, [call("GET", f"{PREFIX}{V1}/projects/a", 404)])
    md = report.to_markdown(cov, "5.0.1", ["watch", "watchlist"])
    assert "**1 of 8 operations (12.5%)**" in md
    assert "| projects | 1/5 |" in md
    assert "| `GET /projects/{name}` | 404 |" in md
    assert "- `DELETE /projects/{name}`" in md


def test_snapshot_json_roundtrip_and_committed_snapshot_is_valid() -> None:
    snap: Snapshot = {
        "platform_version": "1.0",
        "excluded_actions": ["watch"],
        "operations": OPS[:2],
    }
    assert json.loads(to_json(snap)) == snap

    committed = load_snapshot()
    assert committed["operations"]
    assert all(
        o["method"] in {"GET", "POST", "PUT", "PATCH", "DELETE"} for o in committed["operations"]
    )
