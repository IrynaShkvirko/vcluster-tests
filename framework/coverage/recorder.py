"""Collects every API call made in this process; ApiClient.request() feeds it."""

from typing import TypedDict


class Call(TypedDict):
    method: str
    path: str  # without the query string
    status: int


calls: list[Call] = []


def record(method: str, path: str, status: int) -> None:
    calls.append({"method": method, "path": path.split("?", 1)[0], "status": status})
