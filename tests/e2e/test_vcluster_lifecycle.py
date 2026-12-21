import re

import allure
import pytest
from playwright.sync_api import Page, expect

from framework.api.vclusters import READY, VClusterFactory, VClustersApi
from framework.factories import DEFAULT_VCLUSTER_TEMPLATE, unique_name
from framework.ui.pages.cluster_details_page import ClusterDetailsPage
from framework.ui.pages.clusters_page import UI_STATUS_READY, ClustersPage
from framework.ui.pages.create_cluster_page import VCLUSTER_TEMPLATE_TITLE, CreateClusterPage

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.slow,
    pytest.mark.needs_activation,
    allure.feature("Virtual cluster lifecycle"),
]


def test_created_via_api_shown_and_deleted_via_ui(
    page: Page, vclusters: VClustersApi, vcluster_factory: VClusterFactory
) -> None:
    with allure.step("Arrange through the API: create a vcluster and wait until Ready"):
        vcluster = vcluster_factory(display_name=unique_name("E2E API"))
        vclusters.wait_for_phase(vcluster.name, READY, timeout=180)

    with allure.step("The UI lists it as Running"):
        clusters = ClustersPage(page).open()
        expect(clusters.status(vcluster.display_name)).to_have_text(UI_STATUS_READY)

    with allure.step("Delete it through the UI"):
        details = ClusterDetailsPage(page, vcluster.name).open()
        expect(details.heading).to_have_text(vcluster.display_name)
        details.delete()

    with allure.step("The API confirms it is gone, and the UI no longer lists it"):
        vclusters.wait_deleted(vcluster.name, timeout=120)
        clusters.open()
        expect(clusters.row(vcluster.display_name)).to_have_count(0)


def test_created_via_ui_visible_via_api(
    page: Page, vclusters: VClustersApi, request: pytest.FixtureRequest
) -> None:
    name = unique_name("e2e-ui")
    display_name = f"E2E UI {name}"
    # Created by the UI, so not labelled for the leftover sweep: delete it explicitly.
    request.addfinalizer(lambda: vclusters.delete_if_exists(name))

    with allure.step("Create a cluster through the UI form"):
        ClustersPage(page).open().create_button.click()
        CreateClusterPage(page).select_template(VCLUSTER_TEMPLATE_TITLE).create(display_name, name)
        expect(page).to_have_url(re.compile(rf"/projects/default/vclusters/{name}\b"))

    with allure.step("The API has it, with what was entered in the form"):
        vcluster = vclusters.get(name)
        assert vcluster.display_name == display_name
        assert vcluster.template == DEFAULT_VCLUSTER_TEMPLATE
        assert vcluster.owner == "admin"
