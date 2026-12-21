"""Remove test data left behind by crashed or interrupted runs.

Normal cleanup happens in fixture teardown. This catches what teardown never reached.
CLI: `uv run python -m framework.cleanup [--older-than-minutes N]` (or `make clean`).
"""

import argparse
import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from playwright.sync_api import sync_playwright

from framework.api import platform
from framework.api.client import ApiClient
from framework.api.projects import ProjectsApi
from framework.api.resource import ResourceApi
from framework.api.teams import TeamsApi
from framework.api.templates import VClusterTemplatesApi
from framework.api.users import UsersApi
from framework.api.vclusters import VClustersApi
from framework.config import load_config
from framework.factories import MANAGED_BY

log = logging.getLogger("vct.cleanup")
SELECTOR = ",".join(f"{key}={value}" for key, value in MANAGED_BY.items())


def is_stale(created_at: str, older_than: timedelta, now: datetime) -> bool:
    created = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
    return now - created >= older_than


def sweep(
    resources: ResourceApi[Any], older_than: timedelta, now: datetime | None = None
) -> list[str]:
    """Delete test-created objects older than `older_than`; return their names."""
    now = now or datetime.now(UTC)
    removed = []
    for item in resources.list(SELECTOR):
        if not item.deleting and is_stale(item.created_at, older_than, now):
            resources.delete_if_exists(item.name)
            removed.append(item.name)
    if removed:
        log.info("Removed %d leftover object(s): %s", len(removed), ", ".join(removed))
    return removed


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--older-than-minutes", type=float, default=0)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    config = load_config()
    with sync_playwright() as pw:
        context = pw.request.new_context(
            base_url=config.base_url, ignore_https_errors=not config.verify_tls
        )
        token = platform.login(ApiClient(context), config.admin_user, config.admin_password)
        # Fresh context for the authenticated client: login leaves a cookie in the first one.
        authed = pw.request.new_context(
            base_url=config.base_url, ignore_https_errors=not config.verify_tls
        )
        client = ApiClient(authed, token)
        older_than = timedelta(minutes=args.older_than_minutes)
        # Virtual clusters first: they live inside projects.
        removed = (
            sweep(VClustersApi(client), older_than)
            + sweep(ProjectsApi(client), older_than)
            + sweep(UsersApi(client), older_than)
            + sweep(TeamsApi(client), older_than)
            + sweep(VClusterTemplatesApi(client), older_than)
        )
        print(f"Removed {len(removed)} object(s).")
        context.dispose()
        authed.dispose()


if __name__ == "__main__":
    main()
