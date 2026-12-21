"""CRUD shared by every Platform resource: they are all Kubernetes-style objects."""

from collections.abc import Callable
from typing import Any
from urllib.parse import quote

from framework.api.client import ApiClient, ApiError
from framework.waits import wait_until


class ResourceApi[T]:
    """create / get / list / delete for one resource collection, returning typed models.

    A new resource needs only a model with `from_api` and a subclass that sets the path.
    """

    def __init__(
        self, client: ApiClient, path: str, parse: Callable[[dict[str, Any]], T], kind: str
    ) -> None:
        self._client = client
        self._path = path
        self._parse = parse
        self._kind = kind

    def create(self, payload: dict[str, Any]) -> T:
        return self._parse(self._client.post(self._path, payload))

    def get(self, name: str) -> T:
        return self._parse(self._client.get(f"{self._path}/{name}"))

    def update(self, name: str, **spec: Any) -> T:
        """Set spec fields, e.g. update(name, displayName="x").

        Uses JSON patch, not PUT: the Platform edits objects right after they are
        created, so a PUT of a just-read object often fails with 409 Conflict.
        """
        ops = [{"op": "add", "path": f"/spec/{key}", "value": value} for key, value in spec.items()]
        return self._parse(self._client.patch(f"{self._path}/{name}", ops))

    def list(self, label_selector: str | None = None) -> list[T]:
        query = f"?labelSelector={quote(label_selector)}" if label_selector else ""
        return [self._parse(item) for item in self._client.get(self._path + query)["items"]]

    def delete(self, name: str) -> None:
        """Start deletion. It finishes asynchronously; see wait_deleted."""
        self._client.delete(f"{self._path}/{name}")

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
        wait_until(
            lambda: not self.exists(name),
            timeout=timeout,
            interval=2,
            what=f"{self._kind} {name} deleted",
        )
