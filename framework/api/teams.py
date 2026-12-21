"""Teams: groups of users that can be given access (e.g. project membership) as one."""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from framework.api.client import ApiClient
from framework.api.platform import MANAGEMENT
from framework.api.resource import ResourceApi

PATH = f"{MANAGEMENT}/teams"


@dataclass(frozen=True)
class Team:
    name: str
    display_name: str
    users: list[str]
    labels: dict[str, str]
    created_at: str
    deleting: bool
    raw: dict[str, Any] = field(repr=False, compare=False)

    @classmethod
    def from_api(cls, body: dict[str, Any]) -> "Team":
        meta, spec = body["metadata"], body.get("spec", {})
        return cls(
            name=meta["name"],
            display_name=spec.get("displayName", ""),
            users=spec.get("users") or [],
            labels=meta.get("labels") or {},
            created_at=meta.get("creationTimestamp", ""),
            deleting="deletionTimestamp" in meta,
            raw=body,
        )


class TeamsApi(ResourceApi[Team]):
    def __init__(self, client: ApiClient) -> None:
        super().__init__(client, PATH, Team.from_api, "team")


# Signature of the `team_factory` fixture: team_factory(**overrides) -> Team
TeamFactory = Callable[..., Team]
