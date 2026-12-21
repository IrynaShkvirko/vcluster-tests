import allure
import pytest

from framework.api.client import ApiClient, ApiError
from framework.api.templates import TemplateFactory, VClusterTemplatesApi
from framework.api.users import User
from framework.factories import (
    DEFAULT_VCLUSTER_CHART_VERSION,
    MANAGED_BY,
    RUN_LABEL,
    vcluster_template_payload,
)

pytestmark = [pytest.mark.api, allure.feature("vCluster templates")]


@pytest.mark.smoke
def test_create_template(
    vcluster_templates: VClusterTemplatesApi, template_factory: TemplateFactory, run_id: str
) -> None:
    template = template_factory(display_name="Ingress sync", values="sync: {}\n")

    assert template.display_name == "Ingress sync"
    assert template.chart_version == DEFAULT_VCLUSTER_CHART_VERSION
    assert template.values == "sync: {}\n"
    assert template.raw["spec"]["owner"] == {"user": "admin"}
    selector = f"{RUN_LABEL}={run_id}"
    assert template.name in [t.name for t in vcluster_templates.list(selector)]


def test_update_template(
    vcluster_templates: VClusterTemplatesApi, template_factory: TemplateFactory
) -> None:
    template = template_factory()
    vcluster_templates.update(template.name, description="Updated")
    assert vcluster_templates.get(template.name).description == "Updated"


def test_delete_template_is_immediate(
    vcluster_templates: VClusterTemplatesApi, template_factory: TemplateFactory
) -> None:
    template = template_factory()
    vcluster_templates.delete(template.name)
    assert not vcluster_templates.exists(template.name)


def test_template_without_chart_version_rejected(
    vcluster_templates: VClusterTemplatesApi, run_id: str
) -> None:
    payload = vcluster_template_payload(labels={RUN_LABEL: run_id})
    del payload["spec"]["template"]["helmRelease"]["chart"]
    with pytest.raises(ApiError) as err:
        vcluster_templates.create(payload)
    assert err.value.status == 422
    assert "chart version is required" in err.value.message


def test_invalid_name_rejected(vcluster_templates: VClusterTemplatesApi) -> None:
    with pytest.raises(ApiError) as err:
        vcluster_templates.create(vcluster_template_payload("Not_Valid"))
    assert err.value.status == 422
    assert "RFC 1123" in err.value.message


def test_create_duplicate_name_conflicts(
    vcluster_templates: VClusterTemplatesApi, template_factory: TemplateFactory
) -> None:
    template = template_factory()
    with pytest.raises(ApiError) as err:
        vcluster_templates.create(vcluster_template_payload(template.name, labels=MANAGED_BY))
    assert err.value.status == 409


def test_access_rule_shares_template_with_one_user(
    template_factory: TemplateFactory,
    restricted_api: ApiClient,
    restricted_user: tuple[User, str],
) -> None:
    as_user = VClusterTemplatesApi(restricted_api)
    private = template_factory()
    shared = template_factory(access=[{"verbs": ["get"], "users": [restricted_user[0].name]}])

    visible = [t.name for t in as_user.list()]
    assert shared.name in visible
    assert private.name not in visible
    assert as_user.get(shared.name).name == shared.name
    with pytest.raises(ApiError) as err:
        as_user.get(private.name)
    assert err.value.status == 403


def test_user_without_rights_cannot_change_templates(
    template_factory: TemplateFactory, restricted_api: ApiClient
) -> None:
    as_user = VClusterTemplatesApi(restricted_api)
    template = template_factory()
    with pytest.raises(ApiError) as create_err:
        as_user.create(vcluster_template_payload())
    with pytest.raises(ApiError) as delete_err:
        as_user.delete(template.name)
    assert (create_err.value.status, delete_err.value.status) == (403, 403)
