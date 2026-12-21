"""Mask secrets in data before it is logged or attached to a report."""

from typing import Any

SECRET_KEYS = frozenset({"password", "accesskey", "token", "authorization", "secret"})
MASK = "***"


def redact(data: Any) -> Any:
    """Return a copy of `data` with the values of secret keys masked, at any depth."""
    if isinstance(data, dict):
        return {k: MASK if str(k).lower() in SECRET_KEYS else redact(v) for k, v in data.items()}
    if isinstance(data, list):
        return [redact(item) for item in data]
    return data
