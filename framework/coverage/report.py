"""Match recorded calls to spec operations and summarize coverage."""

import re
from collections import defaultdict
from dataclasses import dataclass, field

from framework.coverage.recorder import Call
from framework.coverage.spec import API_PREFIX, Operation

API_ROOT = "/apis/management.loft.sh/v1/"


@dataclass
class Coverage:
    total: int
    # "METHOD /path/{template}" -> status codes seen
    covered: dict[str, set[int]] = field(default_factory=dict)
    # resource -> [covered, total]
    by_resource: dict[str, list[int]] = field(default_factory=dict)
    # resource -> operations not covered, only for resources the tests touched
    missing: dict[str, list[str]] = field(default_factory=dict)
    # calls that match no operation (e.g. /auth/password/login, /version) -> statuses
    outside_spec: dict[str, set[int]] = field(default_factory=dict)

    @property
    def percent(self) -> float:
        return 100 * len(self.covered) / self.total if self.total else 0.0


def resource_of(template: str) -> str:
    """Collection name, e.g. '.../namespaces/{namespace}/virtualclusterinstances/{name}'
    -> 'virtualclusterinstances'."""
    rest = template.removeprefix(API_ROOT).removeprefix("namespaces/{namespace}/")
    return rest.split("/", 1)[0] or "(discovery)"


class Matcher:
    """Finds the spec template a concrete path belongs to.

    Templates with fewer parameters are tried first, so a literal segment wins over `{name}`.
    """

    def __init__(self, operations: list[Operation]) -> None:
        templates = {op["path"] for op in operations}
        self._patterns = sorted(
            ((self._compile(t), t) for t in templates), key=lambda pt: pt[1].count("{")
        )

    @staticmethod
    def _compile(template: str) -> re.Pattern[str]:
        parts = re.split(r"(\{[^}]+\})", template)
        regex = "".join("[^/]+" if p.startswith("{") else re.escape(p) for p in parts)
        return re.compile(regex + "$")

    def match(self, path: str) -> str | None:
        path = path.removeprefix(API_PREFIX)
        return next((t for pattern, t in self._patterns if pattern.match(path)), None)


def build(operations: list[Operation], calls: list[Call]) -> Coverage:
    known = {f"{op['method']} {op['path']}" for op in operations}
    matcher = Matcher(operations)
    coverage = Coverage(total=len(known))

    for call in calls:
        template = matcher.match(call["path"])
        key = f"{call['method']} {template}"
        if template and key in known:
            coverage.covered.setdefault(key, set()).add(call["status"])
        else:
            coverage.outside_spec.setdefault(f"{call['method']} {call['path']}", set()).add(
                call["status"]
            )

    counts: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for key in known:
        resource = resource_of(key.split(" ", 1)[1])
        counts[resource][1] += 1
        counts[resource][0] += key in coverage.covered
    coverage.by_resource = dict(sorted(counts.items()))
    for key in sorted(known - coverage.covered.keys()):
        resource = resource_of(key.split(" ", 1)[1])
        if counts[resource][0]:
            coverage.missing.setdefault(resource, []).append(key)
    return coverage


def to_markdown(coverage: Coverage, spec_version: str, excluded: list[str]) -> str:
    def short(key: str) -> str:
        return key.replace(API_ROOT, "/")

    def statuses(codes: set[int]) -> str:
        return ", ".join(str(c) for c in sorted(codes))

    touched = {r: c for r, c in coverage.by_resource.items() if c[0]}
    lines = [
        "# API coverage: management.loft.sh/v1",
        "",
        f"**{len(coverage.covered)} of {coverage.total} operations ({coverage.percent:.1f}%)** "
        f"called at least once. Spec snapshot: Platform {spec_version}; "
        f"{', '.join(excluded)} operations excluded (deprecated duplicates of get/list).",
        "",
        f"## Resources under test ({len(touched)} of {len(coverage.by_resource)})",
        "",
        "| Resource | Covered |",
        "|---|---|",
        *(f"| {r} | {c[0]}/{c[1]} |" for r, c in touched.items()),
        "",
        "## Covered operations",
        "",
        "| Operation | Statuses seen |",
        "|---|---|",
        *(f"| `{short(k)}` | {statuses(v)} |" for k, v in sorted(coverage.covered.items())),
        "",
        "## Not covered, in resources under test",
        "",
        *(f"- `{short(k)}`" for keys in coverage.missing.values() for k in keys),
        "",
        "## Calls outside the management API",
        "",
        *(f"- `{k}`: {statuses(v)}" for k, v in sorted(coverage.outside_spec.items())),
        "",
    ]
    return "\n".join(lines)
