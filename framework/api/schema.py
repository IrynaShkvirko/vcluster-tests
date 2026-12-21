"""Response validation against the Platform's OpenAPI schemas.

`schemas.json` is a snapshot of the schemas of every `management.loft.sh/v1` kind (descriptions
removed), taken together with the coverage snapshot: `make refresh-spec`.
"""

import json
import re
from functools import cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

SNAPSHOT = Path(__file__).with_name("schemas.json")
API_VERSION = "management.loft.sh/v1"
_REF = re.compile(r'"#/components/schemas/([^"]+)"')
_LIST_ITEM = re.compile(r"^\$\.items\[\d+\]")

# Product defects the suite tolerates, so they don't fail every test that touches the object.
# Matched against "<path>: <message>", with a list item's path written as for a single object.
# Each has a strict-xfail test using validate(strict=True), which flags when it gets fixed.
KNOWN_DEVIATIONS = {
    re.compile(
        r"^\$\.spec\.allowed(Machines|NetworkEnvironments|NodeProfiles|NodeTypes): "
        r"None is not of type 'array'$"
    ): "Project: unset list fields are null, the spec says array",
}


class SchemaError(AssertionError):
    """A response doesn't match its schema. An AssertionError, so pytest reports a failure."""


def extract(spec: dict[str, Any], platform_version: str) -> dict[str, Any]:
    """The schemas of every management kind and everything they reference."""
    all_schemas = spec["components"]["schemas"]
    kinds = {
        gvk["kind"]: name
        for name, schema in all_schemas.items()
        for gvk in schema.get("x-kubernetes-group-version-kind", [])
        if f"{gvk['group']}/{gvk['version']}" == API_VERSION
    }
    needed: set[str] = set()
    todo = list(kinds.values())
    while todo:
        name = todo.pop()
        if name not in needed:
            needed.add(name)
            todo += _REF.findall(json.dumps(all_schemas[name]))
    return {
        "platform_version": platform_version,
        "kinds": dict(sorted(kinds.items())),
        "schemas": {name: _strip_descriptions(all_schemas[name]) for name in sorted(needed)},
    }


def to_json(snapshot: dict[str, Any]) -> str:
    return json.dumps(snapshot, indent=1, sort_keys=True) + "\n"


def validate(body: Any, *, strict: bool = False) -> None:
    """Check a management object (or list) against its kind's schema; ignore anything else
    (errors are `Status`, `/version` has its own group). `strict` also reports KNOWN_DEVIATIONS."""
    if not isinstance(body, dict) or body.get("apiVersion") != API_VERSION:
        return
    validator = _validator(body.get("kind", ""))
    if validator is None:
        return
    lines = sorted(f"{e.json_path}: {e.message}" for e in validator.iter_errors(body))
    if not strict:
        lines = [line for line in lines if not _is_known(line)]
    if lines:
        lines = [f"  {line}" for line in lines]
        raise SchemaError(f"{body['kind']} doesn't match its schema:\n" + "\n".join(lines))


def _is_known(error: str) -> bool:
    error = _LIST_ITEM.sub("$", error)
    return any(pattern.match(error) for pattern in KNOWN_DEVIATIONS)


@cache
def _snapshot() -> dict[str, Any]:
    snapshot: dict[str, Any] = json.loads(SNAPSHOT.read_text())
    return snapshot


@cache
def _validator(kind: str) -> Draft202012Validator | None:
    snapshot = _snapshot()
    if kind not in snapshot["kinds"]:
        return None
    # One document holding every schema, so the spec's "#/components/schemas/..." refs resolve.
    root = {
        "$ref": f"#/components/schemas/{snapshot['kinds'][kind]}",
        "components": {"schemas": snapshot["schemas"]},
    }
    return Draft202012Validator(root)


def _strip_descriptions(node: Any) -> Any:
    if isinstance(node, dict):
        # Doc strings only: a property *named* "description" maps to a schema object.
        return {
            k: _strip_descriptions(v)
            for k, v in node.items()
            if not (k == "description" and isinstance(v, str))
        }
    if isinstance(node, list):
        return [_strip_descriptions(v) for v in node]
    return node
