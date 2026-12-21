import re

import allure
import pytest
from playwright.sync_api import Page, expect

from framework.ui.pages.app_shell import AppShell
from framework.ui.pages.clusters_page import ClustersPage

pytestmark = [pytest.mark.ui, pytest.mark.needs_activation, allure.feature("Navigation")]


@pytest.mark.smoke
def test_logged_in_user_lands_on_clusters(page: Page) -> None:
    page.goto("/")
    ClustersPage(page).expect_loaded()


@pytest.mark.parametrize(
    ("link", "path"),
    [
        ("Namespaces", "/projects/default/spaces"),
        ("Secrets", "/projects/default/secrets"),
        ("Users & Roles", "/users"),
        ("Clusters", "/projects/default/vclusters"),
    ],
)
def test_sidebar_link_opens_page(page: Page, link: str, path: str) -> None:
    page.goto("/projects")
    shell = AppShell(page)
    ClustersPage(page).expect_loaded()

    shell.go_to(link)

    expect(page).to_have_url(re.compile(re.escape(path) + "$"))
    expect(shell.heading).to_have_text(link)
