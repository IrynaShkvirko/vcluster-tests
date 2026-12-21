import logging
import os
import platform as py_platform
import secrets
from collections.abc import Iterator
from datetime import timedelta
from typing import Any

import allure
import pytest
from playwright.sync_api import APIRequestContext, Playwright
from playwright.sync_api import Error as PlaywrightError

from framework.api import platform
from framework.api.client import ApiClient, ClientFactory
from framework.api.projects import Project, ProjectFactory, ProjectsApi
from framework.api.teams import Team, TeamFactory, TeamsApi
from framework.api.templates import TemplateFactory, VClusterTemplate, VClusterTemplatesApi
from framework.api.users import User, UserFactory, UsersApi
from framework.api.vclusters import VCluster, VClusterFactory, VClustersApi
from framework.cleanup import sweep
from framework.config import Config, load_config
from framework.factories import (
    RUN_LABEL,
    new_run_id,
    project_payload,
    team_payload,
    user_payload,
    vcluster_payload,
    vcluster_template_payload,
)
from framework.reporting import write_environment

pytest_plugins = ["framework.coverage.plugin"]

log = logging.getLogger("vct.setup")

RUN_ID_ENV = "VCT_RUN_ID"
# Tests that create real vclusters run on one xdist worker, one at a time, so a parallel run
# doesn't start many control planes at once on the shared host cluster.
SLOW_GROUP = "vclusters"


def pytest_configure(config: pytest.Config) -> None:
    # Set before xdist starts its workers, which inherit the environment:
    # all workers of one run share one run id.
    os.environ.setdefault(RUN_ID_ENV, new_run_id())


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        if item.get_closest_marker("slow"):
            item.add_marker(pytest.mark.xdist_group(SLOW_GROUP))


@pytest.fixture(autouse=True)
def _tag_retried_in_allure(request: pytest.FixtureRequest) -> None:
    """With --reruns (CI only), tag a retried attempt so flaky tests stand out in Allure.

    allure-pytest has no flaky flag; the earlier failed attempt shows under "Retries".
    """
    if getattr(request.node, "execution_count", 1) > 1:
        allure.dynamic.tag("retried")


@pytest.fixture(scope="session")
def config() -> Config:
    return load_config()


@pytest.fixture(scope="session")
def new_client(playwright: Playwright, config: Config) -> Iterator[ClientFactory]:
    """Factory: `new_client(token=None)` returns a client with its OWN request context.

    Contexts are never shared because they keep cookies: login sets a `loft_access_key`
    cookie, which would silently authenticate every later "anonymous" request.
    """
    contexts: list[APIRequestContext] = []

    def make(token: str | None = None) -> ApiClient:
        context = playwright.request.new_context(
            base_url=config.base_url, ignore_https_errors=not config.verify_tls
        )
        contexts.append(context)
        return ApiClient(context, token)

    yield make
    for context in contexts:
        context.dispose()


@pytest.fixture(scope="session")
def platform_ready(
    request: pytest.FixtureRequest, new_client: ClientFactory, config: Config
) -> None:
    """Stop the whole run early, with one clear message, if the Platform is unusable."""
    try:
        found = platform.version(new_client())
    except PlaywrightError as e:
        pytest.exit(f"Platform not reachable at {config.base_url}: {e}", returncode=3)
    if config.platform_version and found != config.platform_version:
        pytest.exit(
            f"Platform is {found}, expected {config.platform_version} (PLATFORM_VERSION)",
            returncode=3,
        )
    log.info("Platform %s at %s", found, config.base_url)

    results_dir = request.config.getoption("allure_report_dir", None)
    if results_dir:
        write_environment(
            results_dir,
            {
                "Platform.Version": found,
                "Platform.URL": config.base_url,
                "Python": py_platform.python_version(),
            },
        )


@pytest.fixture
def anon_api(platform_ready: None, new_client: ClientFactory) -> ApiClient:
    """Fresh client without a token or cookies, one per test."""
    return new_client()


@pytest.fixture(scope="session")
def api(platform_ready: None, new_client: ClientFactory, config: Config) -> ApiClient:
    """Client logged in as the admin user, shared by the whole session."""
    token = platform.login(new_client(), config.admin_user, config.admin_password)
    return new_client(token)


# --- Test data -------------------------------------------------------------------------

# Leftovers older than this are assumed to come from crashed runs, not a run in progress.
STALE_AFTER = timedelta(hours=2)


@pytest.fixture(scope="session")
def run_id() -> str:
    run = os.environ[RUN_ID_ENV]
    log.info("Test run %s (label %s=%s)", run, RUN_LABEL, run)
    return run


@pytest.fixture(scope="session")
def projects(api: ApiClient) -> ProjectsApi:
    return ProjectsApi(api)


@pytest.fixture(scope="session")
def vclusters(api: ApiClient) -> VClustersApi:
    """Virtual clusters of the `default` project."""
    return VClustersApi(api)


@pytest.fixture(scope="session")
def users(api: ApiClient) -> UsersApi:
    return UsersApi(api)


@pytest.fixture(scope="session")
def teams(api: ApiClient) -> TeamsApi:
    return TeamsApi(api)


@pytest.fixture(scope="session")
def vcluster_templates(api: ApiClient) -> VClusterTemplatesApi:
    return VClusterTemplatesApi(api)


@pytest.fixture(scope="session")
def stale_data_swept(
    projects: ProjectsApi,
    vclusters: VClustersApi,
    users: UsersApi,
    teams: TeamsApi,
    vcluster_templates: VClusterTemplatesApi,
) -> None:
    sweep(vclusters, older_than=STALE_AFTER)  # before projects: they live inside them
    sweep(projects, older_than=STALE_AFTER)
    sweep(users, older_than=STALE_AFTER)
    sweep(teams, older_than=STALE_AFTER)
    sweep(vcluster_templates, older_than=STALE_AFTER)


@pytest.fixture
def project_factory(
    projects: ProjectsApi, run_id: str, stale_data_swept: None
) -> Iterator[ProjectFactory]:
    """`project_factory(**overrides)` creates a labelled project; all are deleted after the test.

    Deletion is started, not awaited (it takes ~5s): names are unique, so nothing waits on it.
    Every factory records a name before the create request: if the server creates the object but
    the client then raises (e.g. a schema mismatch in the response), it is still cleaned up.
    """
    created: list[str] = []

    def create(**overrides: Any) -> Project:
        labels = {RUN_LABEL: run_id, **overrides.pop("labels", {})}
        payload = project_payload(labels=labels, **overrides)
        created.append(payload["metadata"]["name"])
        return projects.create(payload)

    yield create
    for name in created:
        projects.delete_if_exists(name)


@pytest.fixture
def project(project_factory: ProjectFactory) -> Project:
    return project_factory()


@pytest.fixture
def vcluster_factory(
    vclusters: VClustersApi, run_id: str, config: Config, stale_data_swept: None
) -> Iterator[VClusterFactory]:
    """`vcluster_factory(**overrides)` creates a labelled vcluster; all are deleted after the test.

    Creation returns immediately; use vclusters.wait_for_phase() to wait until it's Ready.
    """
    created: list[str] = []

    def create(**overrides: Any) -> VCluster:
        labels = {RUN_LABEL: run_id, **overrides.pop("labels", {})}
        overrides.setdefault("owner", config.admin_user)
        payload = vcluster_payload(labels=labels, **overrides)
        created.append(payload["metadata"]["name"])
        return vclusters.create(payload)

    yield create
    for name in created:
        vclusters.delete_if_exists(name)


@pytest.fixture
def user_factory(users: UsersApi, run_id: str, stale_data_swept: None) -> Iterator[UserFactory]:
    """`user_factory(**overrides)` creates a user with a random password: returns (user, password).

    The users get no permissions beyond the Platform's defaults; all are deleted after the test.
    """
    created: list[str] = []

    def create(**overrides: Any) -> tuple[User, str]:
        labels = {RUN_LABEL: run_id, **overrides.pop("labels", {})}
        payload = user_payload(labels=labels, **overrides)
        created.append(payload["metadata"]["name"])
        user = users.create(payload)
        password = secrets.token_urlsafe(18)
        users.set_password(user.name, password)
        return user, password

    yield create
    for name in created:
        users.delete_if_exists(name)


@pytest.fixture
def restricted_user(user_factory: UserFactory) -> tuple[User, str]:
    return user_factory()


@pytest.fixture
def restricted_api(new_client: ClientFactory, restricted_user: tuple[User, str]) -> ApiClient:
    """Client logged in as a fresh user with no extra permissions."""
    user, password = restricted_user
    return new_client(platform.login(new_client(), user.username, password))


@pytest.fixture
def team_factory(teams: TeamsApi, run_id: str, stale_data_swept: None) -> Iterator[TeamFactory]:
    """`team_factory(**overrides)` creates a labelled team; all are deleted after the test."""
    created: list[str] = []

    def create(**overrides: Any) -> Team:
        labels = {RUN_LABEL: run_id, **overrides.pop("labels", {})}
        payload = team_payload(labels=labels, **overrides)
        created.append(payload["metadata"]["name"])
        return teams.create(payload)

    yield create
    for name in created:
        teams.delete_if_exists(name)


@pytest.fixture
def template_factory(
    vcluster_templates: VClusterTemplatesApi, run_id: str, stale_data_swept: None
) -> Iterator[TemplateFactory]:
    """`template_factory(**overrides)` creates a labelled vcluster template; all are deleted
    after the test."""
    created: list[str] = []

    def create(**overrides: Any) -> VClusterTemplate:
        labels = {RUN_LABEL: run_id, **overrides.pop("labels", {})}
        payload = vcluster_template_payload(labels=labels, **overrides)
        created.append(payload["metadata"]["name"])
        return vcluster_templates.create(payload)

    yield create
    for name in created:
        vcluster_templates.delete_if_exists(name)
