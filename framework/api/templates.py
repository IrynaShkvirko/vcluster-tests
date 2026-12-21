"""Virtual cluster templates: the Helm chart version and values a vcluster is created from."""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from framework.api.client import ApiClient
from framework.api.platform import MANAGEMENT
from framework.api.resource import ResourceApi

PATH = f"{MANAGEMENT}/virtualclustertemplates"


@dataclass(frozen=True)
class VClusterTemplate:
    name: str
    display_name: str
    description: str
    chart_version: str
    values: str
    labels: dict[str, str]
    created_at: str
    deleting: bool
    raw: dict[str, Any] = field(repr=False, compare=False)

    @classmethod
    def from_api(cls, body: dict[str, Any]) -> "VClusterTemplate":
        meta, spec = body["metadata"], body.get("spec", {})
        release = (spec.get("template") or {}).get("helmRelease") or {}
        return cls(
            name=meta["name"],
            display_name=spec.get("displayName", ""),
            description=spec.get("description", ""),
            chart_version=(release.get("chart") or {}).get("version", ""),
            values=release.get("values", ""),
            labels=meta.get("labels") or {},
            created_at=meta.get("creationTimestamp", ""),
            deleting="deletionTimestamp" in meta,
            raw=body,
        )


class VClusterTemplatesApi(ResourceApi[VClusterTemplate]):
    def __init__(self, client: ApiClient) -> None:
        super().__init__(client, PATH, VClusterTemplate.from_api, "vcluster template")


# Signature of the `template_factory` fixture: template_factory(**overrides) -> VClusterTemplate
TemplateFactory = Callable[..., VClusterTemplate]
