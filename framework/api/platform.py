"""Platform-level endpoints: login, version, current user."""

from typing import Any

from framework.api.client import ApiClient

MANAGEMENT = "/kubernetes/management/apis/management.loft.sh/v1"
LOGIN = "/auth/password/login"
VERSION = "/version"


def login(client: ApiClient, username: str, password: str) -> str:
    """Log in with username and password; return the access key (bearer token)."""
    body = client.post(LOGIN, {"username": username, "password": password})
    return str(body["accessKey"])


def version(client: ApiClient) -> str:
    return str(client.get(VERSION)["version"])


def whoami(client: ApiClient) -> dict[str, Any]:
    """The user the client's token belongs to."""
    self_request = {"apiVersion": "management.loft.sh/v1", "kind": "Self"}
    body = client.post(f"{MANAGEMENT}/selves", self_request)
    user: dict[str, Any] = body["status"]["user"]
    return user
