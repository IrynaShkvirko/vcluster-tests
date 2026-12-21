"""The operations of the Platform's management API, from its OpenAPI spec.

`operations.json` is a snapshot, so coverage numbers don't move unless the spec is refreshed:
`uv run python -m framework.coverage.spec` (or `make refresh-spec`). The refresh also writes the
response schemas (`framework/api/schema.py`) from the same spec.
"""

import json
from pathlib import Path
from typing import Any, TypedDict

from playwright.sync_api import sync_playwright

from framework.api import platform, schema
from framework.api.client import ApiClient
from framework.config import load_config

SNAPSHOT = Path(__file__).with_name("operations.json")
API_PREFIX = "/kubernetes/management"  # where the Platform serves the spec's paths
SPEC_PATH = f"{API_PREFIX}/openapi/v3/apis/management.loft.sh/v1"
METHODS = ("get", "post", "put", "patch", "delete")
# Kubernetes keeps deprecated /watch/ paths that duplicate list/get with ?watch=true.
EXCLUDED_ACTIONS = ("watch", "watchlist")


class Operation(TypedDict):
    method: str
    path: str
    action: str


class Snapshot(TypedDict):
    platform_version: str
    excluded_actions: list[str]
    operations: list[Operation]


def extract_operations(spec: dict[str, Any]) -> list[Operation]:
    ops: list[Operation] = []
    for path, item in spec["paths"].items():
        for method in METHODS:
            if method not in item:
                continue
            action = item[method].get("x-kubernetes-action") or ""
            if action not in EXCLUDED_ACTIONS:
                ops.append({"method": method.upper(), "path": path, "action": action})
    return sorted(ops, key=lambda op: (op["path"], op["method"]))


def load_snapshot(path: Path = SNAPSHOT) -> Snapshot:
    snapshot: Snapshot = json.loads(path.read_text())
    return snapshot


def to_json(snapshot: Snapshot) -> str:
    """One operation per line, so a refresh shows up as a readable diff."""
    ops = ",\n".join(f"  {json.dumps(op)}" for op in snapshot["operations"])
    return (
        "{\n"
        f' "platform_version": {json.dumps(snapshot["platform_version"])},\n'
        f' "excluded_actions": {json.dumps(snapshot["excluded_actions"])},\n'
        f' "operations": [\n{ops}\n ]\n'
        "}\n"
    )


def refresh() -> None:
    config = load_config()
    with sync_playwright() as pw:

        def client(token: str | None = None) -> ApiClient:
            ctx = pw.request.new_context(
                base_url=config.base_url, ignore_https_errors=not config.verify_tls
            )
            return ApiClient(ctx, token)

        token = platform.login(client(), config.admin_user, config.admin_password)
        authed = client(token)
        spec = authed.get(SPEC_PATH)
        version = platform.version(authed)
        snapshot: Snapshot = {
            "platform_version": version,
            "excluded_actions": list(EXCLUDED_ACTIONS),
            "operations": extract_operations(spec),
        }
    SNAPSHOT.write_text(to_json(snapshot))
    schemas = schema.extract(spec, version)
    schema.SNAPSHOT.write_text(schema.to_json(schemas))
    print(
        f"Saved {len(snapshot['operations'])} operations and the schemas of "
        f"{len(schemas['kinds'])} kinds ({version})"
    )


if __name__ == "__main__":
    refresh()
