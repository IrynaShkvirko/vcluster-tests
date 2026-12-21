"""Test-run settings, read from environment variables (and a local .env file)."""

import os
from collections.abc import Mapping
from dataclasses import dataclass, field

from dotenv import load_dotenv

REQUIRED = ("BASE_URL", "ADMIN_PASSWORD")


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Config:
    base_url: str
    admin_user: str
    admin_password: str = field(repr=False)  # never printed in logs or tracebacks
    verify_tls: bool
    platform_version: str | None = None  # if set, the run stops unless the Platform matches


def load_config(environ: Mapping[str, str] | None = None) -> Config:
    """Build Config from `environ`, or from os.environ after loading .env."""
    if environ is None:
        load_dotenv()  # real env vars win over .env, so CI secrets take precedence
        environ = os.environ

    missing = [name for name in REQUIRED if not environ.get(name)]
    if missing:
        raise ConfigError(f"Missing required settings: {', '.join(missing)}. See .env.example.")

    return Config(
        base_url=environ["BASE_URL"].rstrip("/"),
        admin_user=environ.get("ADMIN_USER", "admin"),
        admin_password=environ["ADMIN_PASSWORD"],
        verify_tls=environ.get("VERIFY_TLS", "false").lower() in ("1", "true", "yes"),
        platform_version=environ.get("PLATFORM_VERSION") or None,
    )
