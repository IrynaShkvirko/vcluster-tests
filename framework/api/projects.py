"""Projects: the Platform's unit of tenancy (each one gets a host namespace `p-<name>`)."""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from framework.api.client import ApiClient
from framework.api.platform import MANAGEMENT
from framework.api.resource import ResourceApi

PATH = f"{MANAGEMENT}/projects"
# Read-only member: can see the project and its vclusters, can't change the project.
PROJECT_USER_ROLE = "loft-management-project-user"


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


class ProjectsApi(ResourceApi[Project]):
    def __init__(self, client: ApiClient) -> None:
        super().__init__(client, PATH, Project.from_api, "project")

    def replace(self, body: dict[str, Any]) -> Project:
        """PUT a whole object; fails with 409 if its resourceVersion is out of date."""
        return Project.from_api(self._client.put(f"{PATH}/{body['metadata']['name']}", body))


# Signature of the `project_factory` fixture: project_factory(**overrides) -> Project
ProjectFactory = Callable[..., Project]
