"""Remove test data left behind by crashed or interrupted runs.

Normal cleanup happens in fixture teardown. This catches what teardown never reached.
CLI: `uv run python -m framework.cleanup [--older-than-minutes N]` (or `make clean`).
"""

import argparse
import logging
from datetime import UTC, datetime, timedelta

from playwright.sync_api import sync_playwright

from framework.api import platform
from framework.api.client import ApiClient
from framework.api.projects import ProjectsApi
from framework.config import load_config
from framework.factories import MANAGED_BY

log = logging.getLogger("vct.cleanup")
SELECTOR = ",".join(f"{key}={value}" for key, value in MANAGED_BY.items())


def is_stale(created_at: str, older_than: timedelta, now: datetime) -> bool:
    created = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
    return now - created >= older_than


def sweep(projects: ProjectsApi, older_than: timedelta, now: datetime | None = None) -> list[str]:
    """Delete test projects older than `older_than`; return their names."""
    now = now or datetime.now(UTC)
    removed = []
    for project in projects.list(SELECTOR):
        if not project.deleting and is_stale(project.created_at, older_than, now):
            projects.delete_if_exists(project.name)
            removed.append(project.name)
    if removed:
        log.info("Removed %d leftover project(s): %s", len(removed), ", ".join(removed))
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
        removed = sweep(
            ProjectsApi(ApiClient(authed, token)), timedelta(minutes=args.older_than_minutes)
        )
        print(f"Removed {len(removed)} project(s).")
        context.dispose()
        authed.dispose()


if __name__ == "__main__":
    main()
