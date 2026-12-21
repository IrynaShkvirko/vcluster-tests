import logging
import platform as py_platform
from collections.abc import Iterator

import pytest
from playwright.sync_api import APIRequestContext, Playwright
from playwright.sync_api import Error as PlaywrightError

from framework.api import platform
from framework.api.client import ApiClient, ClientFactory
from framework.config import Config, load_config
from framework.reporting import write_environment

log = logging.getLogger("vct.setup")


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
