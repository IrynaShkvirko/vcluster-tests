import re
from typing import Any

import allure
import pytest
from playwright.sync_api import Page, expect

from framework.api import platform
from framework.api.client import ApiError, ClientFactory
from framework.config import Config
from framework.ui.pages.app_shell import AppShell
from framework.ui.pages.clusters_page import ClustersPage
from framework.ui.pages.login_page import LoginPage

pytestmark = [pytest.mark.ui, allure.feature("Login")]


@pytest.fixture
def login_page(anon_page: Page) -> LoginPage:
    return LoginPage(anon_page).open()


@pytest.mark.smoke
@pytest.mark.needs_activation
def test_login_with_valid_credentials(login_page: LoginPage, config: Config) -> None:
    login_page.login(config.admin_user, config.admin_password)

    ClustersPage(login_page.page).expect_loaded()
    expect(login_page.page).to_have_url(re.compile(r"/projects/default/vclusters$"))


def test_sign_in_enabled_only_when_both_fields_filled(login_page: LoginPage) -> None:
    expect(login_page.sign_in).to_be_disabled()
    login_page.username.fill("admin")
    expect(login_page.sign_in).to_be_disabled()
    login_page.password.fill("anything")
    expect(login_page.sign_in).to_be_enabled()


def test_wrong_password_shows_error(login_page: LoginPage, config: Config) -> None:
    login_page.login(config.admin_user, "wrong-password")

    expect(login_page.error).to_contain_text("wrong username or password")
    expect(login_page.page).to_have_url(re.compile(r"/login$"))


def test_anonymous_user_redirected_to_login(anon_page: Page) -> None:
    anon_page.goto("/projects")
    expect(anon_page).to_have_url(re.compile(r"/login$"))


@pytest.mark.needs_activation
def test_logout_ends_session_and_revokes_access_key(
    login_page: LoginPage,
    config: Config,
    current_user: dict[str, Any],
    new_client: ClientFactory,
) -> None:
    page = login_page.page
    login_page.login(config.admin_user, config.admin_password)
    ClustersPage(page).expect_loaded()
    access_key = next(c["value"] for c in page.context.cookies() if c["name"] == "loft_access_key")

    AppShell(page).logout(current_user.get("displayName") or current_user["username"])
    expect(page).to_have_url(re.compile(r"/login$"))

    # Not just a client-side logout: the key is revoked on the server.
    with pytest.raises(ApiError) as err:
        platform.whoami(new_client(access_key))
    assert err.value.status == 401

    page.goto("/projects")
    expect(page).to_have_url(re.compile(r"/login$"))


@pytest.mark.xfail(
    strict=True,  # passes once fixed -> this test fails, prompting removal of the marker
    reason="Known a11y defect: the login form's <label>s are not associated with the inputs",
)
def test_login_fields_have_accessible_labels(login_page: LoginPage) -> None:
    expect(login_page.username).to_be_visible()
    assert login_page.page.get_by_label("Email address or username").count() == 1
    assert login_page.page.get_by_label("Password", exact=False).count() >= 1
