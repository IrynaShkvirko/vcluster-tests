"""Platform users."""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from framework.api.client import ApiClient, ApiError
from framework.api.platform import MANAGEMENT
from framework.api.resource import ResourceApi
from framework.waits import wait_until

PATH = f"{MANAGEMENT}/users"


@dataclass(frozen=True)
class User:
    name: str
    username: str
    display_name: str
    labels: dict[str, str]
    created_at: str
    deleting: bool
    raw: dict[str, Any] = field(repr=False, compare=False)

    @classmethod
    def from_api(cls, body: dict[str, Any]) -> "User":
        meta, spec = body["metadata"], body.get("spec", {})
        return cls(
            name=meta["name"],
            username=spec.get("username", ""),
            display_name=spec.get("displayName", ""),
            labels=meta.get("labels") or {},
            created_at=meta.get("creationTimestamp", ""),
            deleting="deletionTimestamp" in meta,
            raw=body,
        )


class UsersApi(ResourceApi[User]):
    def __init__(self, client: ApiClient) -> None:
        super().__init__(client, PATH, User.from_api, "user")

    def set_password(self, name: str, password: str, timeout: float = 15) -> None:
        """Set a user's password (as admin), so tests can log in as that user.

        Retries on 409: like projects, the Platform edits a user right after it is created.
        """
        profile = {
            "apiVersion": "management.loft.sh/v1",
            "kind": "UserProfile",
            "password": password,
        }

        def attempt() -> bool:
            try:
                self._client.post(f"{PATH}/{name}/profile", profile)
            except ApiError as e:
                if e.status == 409:
                    return False
                raise
            return True

        wait_until(attempt, timeout=timeout, interval=0.5, what=f"password set for user {name}")


# Signature of the `user_factory` fixture: user_factory(**overrides) -> (User, password)
UserFactory = Callable[..., tuple[User, str]]
