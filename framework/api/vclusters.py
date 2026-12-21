"""Virtual clusters (VirtualClusterInstance). They live in the project namespace `p-<project>`."""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from framework.api.client import ApiClient
from framework.api.platform import MANAGEMENT
from framework.api.resource import ResourceApi
from framework.waits import wait_until

READY = "Ready"  # shown as "Running" in the UI
FAILED = "Failed"


@dataclass(frozen=True)
class VCluster:
    name: str
    display_name: str
    template: str
    cluster: str
    owner: str | None
    labels: dict[str, str]
    phase: str
    reason: str
    message: str
    created_at: str
    deleting: bool
    raw: dict[str, Any] = field(repr=False, compare=False)

    @classmethod
    def from_api(cls, body: dict[str, Any]) -> "VCluster":
        meta, spec, status = body["metadata"], body.get("spec", {}), body.get("status") or {}
        return cls(
            name=meta["name"],
            display_name=spec.get("displayName", ""),
            template=(spec.get("templateRef") or {}).get("name", ""),
            cluster=(spec.get("clusterRef") or {}).get("cluster", ""),
            owner=(spec.get("owner") or {}).get("user"),
            labels=meta.get("labels") or {},
            phase=status.get("phase", ""),
            reason=status.get("reason", ""),
            message=status.get("message", ""),
            created_at=meta.get("creationTimestamp", ""),
            deleting="deletionTimestamp" in meta,
            raw=body,
        )


class VClustersApi(ResourceApi[VCluster]):
    def __init__(self, client: ApiClient, project: str = "default") -> None:
        path = f"{MANAGEMENT}/namespaces/p-{project}/virtualclusterinstances"
        super().__init__(client, path, VCluster.from_api, "vcluster")

    def wait_for_phase(self, name: str, phase: str, timeout: float = 180) -> VCluster:
        """Poll until the vcluster reaches `phase`. Fails fast if it fails on the way.

        The Platform accepts any template/cluster name on create (201) and reports
        problems only later, in status.
        """

        def reached() -> VCluster | None:
            vcluster = self.get(name)
            if vcluster.phase == FAILED and phase != FAILED:
                raise AssertionError(
                    f"vcluster {name} failed: {vcluster.reason}: {vcluster.message}"
                )
            return vcluster if vcluster.phase == phase else None

        return wait_until(reached, timeout=timeout, interval=3, what=f"vcluster {name} {phase}")


# Signature of the `vcluster_factory` fixture: vcluster_factory(**overrides) -> VCluster
VClusterFactory = Callable[..., VCluster]
