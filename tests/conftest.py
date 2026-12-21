"""Browser fixtures for tests/ui and tests/e2e.

Builds on pytest-playwright's `browser` and `new_context` fixtures, so every context here
gets its tracing/screenshot handling (see pyproject addopts)."""

from collections.abc import Generator
from pathlib import Path
from typing import Any

import allure
import pytest
from playwright.sync_api import Browser, BrowserContext, Page, Route, expect

from framework.api import platform
from framework.api.client import ApiClient
from framework.config import Config
from framework.ui.pages.clusters_page import ClustersPage
from framework.ui.pages.login_page import LoginPage

# The app needs a few seconds to render after login; Playwright's default is 5s.
expect.set_options(timeout=15_000)


@pytest.fixture(scope="session")
def base_url(config: Config) -> str:
    return config.base_url


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args: dict[str, Any], config: Config) -> dict[str, Any]:
    return {
        **browser_context_args,
        "ignore_https_errors": not config.verify_tls,
        "viewport": {"width": 1440, "height": 900},
    }


def block_third_party(context: BrowserContext, base_url: str) -> None:
    """Abort requests to other hosts (the UI loads analytics and widgets):
    tests shouldn't send data to third parties or depend on them."""

    def handle(route: Route) -> None:
        if route.request.url.startswith(base_url):
            route.continue_()
        else:
            route.abort()

    context.route("**/*", handle)


@pytest.fixture(scope="session")
def ui_storage_state(
    browser: Browser,
    browser_context_args: dict[str, Any],
    config: Config,
    tmp_path_factory: pytest.TempPathFactory,
) -> str:
    """Log in through the UI once per session (per worker under xdist) and save the state.

    Tests that log out must NOT use it: logout revokes the access key on the server,
    which would log out every test sharing this state. They use `anon_page` instead.
    """
    context = browser.new_context(**browser_context_args)
    block_third_party(context, config.base_url)
    page = context.new_page()
    LoginPage(page).open().login(config.admin_user, config.admin_password)
    ClustersPage(page).expect_loaded()
    path = tmp_path_factory.mktemp("auth") / "state.json"
    context.storage_state(path=path)
    context.close()
    return str(path)


@pytest.fixture
def context(new_context: Any, ui_storage_state: str, config: Config) -> BrowserContext:
    """Logged-in browser context (overrides pytest-playwright's `context`, so `page` is too)."""
    ctx: BrowserContext = new_context(storage_state=ui_storage_state)
    block_third_party(ctx, config.base_url)
    return ctx


@pytest.fixture
def anon_page(new_context: Any, config: Config) -> Page:
    """Page in a fresh context with no session."""
    ctx: BrowserContext = new_context()
    block_third_party(ctx, config.base_url)
    return ctx.new_page()


@pytest.fixture(scope="session")
def current_user(api: ApiClient) -> dict[str, Any]:
    return platform.whoami(api)


@pytest.hookimpl(hookwrapper=True, tryfirst=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo[None]) -> Generator[None]:
    """Attach pytest-playwright's failure artifacts to the Allure report.

    Runs after pytest-playwright's own hook, which lists the kept artifacts in the
    teardown report's user_properties. Traces are NOT attached: they record typed
    passwords and tokens, and the Allure report may be published. They stay in
    test-results/ (git-ignored); the report says how to open them.
    """
    outcome = yield
    report = outcome.get_result()
    if report.when != "teardown":
        return
    for name, value in report.user_properties:
        path = Path(item.config.invocation_params.dir, str(value))
        if name == "playwright_screenshot":
            allure.attach.file(str(path), "screenshot", allure.attachment_type.PNG)
        elif name == "playwright_video":
            allure.attach.file(str(path), "video", allure.attachment_type.WEBM)
        elif name == "playwright_trace":
            allure.attach(
                f"uv run playwright show-trace {path}", "trace", allure.attachment_type.TEXT
            )
