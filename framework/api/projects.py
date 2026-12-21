"""Projects: the Platform's unit of tenancy (each one gets a host namespace `p-<name>`)."""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import quote

from framework.api.client import ApiClient, ApiError
from framework.api.platform import MANAGEMENT
from framework.waits import wait_until

PATH = f"{MANAGEMENT}/projects"


@dataclass(frozen=True)
class Project:
    name: str
    display_name: str
    description: str
    owner: str | None
    labels: dict[str, str]
    created_at: str
    resource_version: str
    deleting: bool
    raw: dict[str, Any] = field(repr=False, compare=False)

    @classmethod
    def from_api(cls, body: dict[str, Any]) -> "Project":
        meta, spec = body["metadata"], body.get("spec", {})
        return cls(
            name=meta["name"],
            display_name=spec.get("displayName", ""),
            description=spec.get("description", ""),
            owner=(spec.get("owner") or {}).get("user"),
            labels=meta.get("labels") or {},
            created_at=meta.get("creationTimestamp", ""),
            resource_version=meta.get("resourceVersion", ""),
            deleting="deletionTimestamp" in meta,
            raw=body,
        )


class ProjectsApi:
    def __init__(self, client: ApiClient) -> None:
        self._client = client

    def create(self, payload: dict[str, Any]) -> Project:
        return Project.from_api(self._client.post(PATH, payload))

    def get(self, name: str) -> Project:
        return Project.from_api(self._client.get(f"{PATH}/{name}"))

    def list(self, label_selector: str | None = None) -> list[Project]:
        query = f"?labelSelector={quote(label_selector)}" if label_selector else ""
        return [Project.from_api(item) for item in self._client.get(PATH + query)["items"]]

    def update(self, name: str, **spec: Any) -> Project:
        """Set spec fields, e.g. update(name, displayName="x").

        Uses JSON patch, not PUT: the Platform edits a project right after it is
        created, so a PUT of a just-read object often fails with 409 Conflict.
        """
        ops = [{"op": "add", "path": f"/spec/{key}", "value": value} for key, value in spec.items()]
        return Project.from_api(self._client.patch(f"{PATH}/{name}", ops))

    def replace(self, body: dict[str, Any]) -> Project:
        """PUT a whole object; fails with 409 if its resourceVersion is out of date."""
        return Project.from_api(self._client.put(f"{PATH}/{body['metadata']['name']}", body))

    def delete(self, name: str) -> None:
        """Start deletion. It finishes asynchronously (a few seconds); see wait_deleted."""
        self._client.delete(f"{PATH}/{name}")

    def delete_if_exists(self, name: str) -> None:
        try:
            self.delete(name)
        except ApiError as e:
            if e.status != 404:
                raise

    def exists(self, name: str) -> bool:
        try:
            self.get(name)
        except ApiError as e:
            if e.status == 404:
                return False
            raise
        return True

    def wait_deleted(self, name: str, timeout: float = 60) -> None:
        wait_until(lambda: not self.exists(name), timeout=timeout, what=f"project {name} deleted")


# Signature of the `project_factory` fixture: project_factory(**overrides) -> Project
ProjectFactory = Callable[..., Project]
