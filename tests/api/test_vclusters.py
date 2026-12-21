import allure
import pytest

from framework.api.client import ApiError
from framework.api.vclusters import FAILED, READY, VClusterFactory, VClustersApi
from framework.factories import (
    DEFAULT_CONTROL_PLANE_CLUSTER,
    DEFAULT_VCLUSTER_TEMPLATE,
    RUN_LABEL,
    unique_name,
    vcluster_payload,
)

pytestmark = [pytest.mark.api, pytest.mark.needs_activation, allure.feature("Virtual clusters")]

# A vcluster whose template doesn't exist fails right away and never starts pods,
# which keeps tests that only need *a* vcluster object fast and cheap.
NEVER_STARTS = {"template": "no-such-template"}


@pytest.mark.slow
def test_vcluster_lifecycle(
    vclusters: VClustersApi, vcluster_factory: VClusterFactory, run_id: str
) -> None:
    created = vcluster_factory(display_name="Lifecycle")

    ready = vclusters.wait_for_phase(created.name, READY, timeout=180)
    assert ready.display_name == "Lifecycle"
    assert ready.template == DEFAULT_VCLUSTER_TEMPLATE
    assert ready.cluster == DEFAULT_CONTROL_PLANE_CLUSTER
    assert ready.owner == "admin"

    assert created.name in {v.name for v in vclusters.list(f"{RUN_LABEL}={run_id}")}

    vclusters.delete(created.name)
    vclusters.wait_deleted(created.name, timeout=120)


def test_unknown_template_accepted_then_fails(
    vclusters: VClustersApi, vcluster_factory: VClusterFactory
) -> None:
    # Not validated on create (201): the error only shows up in status.
    created = vcluster_factory(**NEVER_STARTS)

    failed = vclusters.wait_for_phase(created.name, FAILED, timeout=60)
    assert failed.reason == "TemplateNotFound"
    assert "no-such-template" in failed.message


def test_create_duplicate_name_conflicts(
    vclusters: VClustersApi, vcluster_factory: VClusterFactory
) -> None:
    existing = vcluster_factory(**NEVER_STARTS)
    with pytest.raises(ApiError) as err:
        vclusters.create(vcluster_payload(existing.name, **NEVER_STARTS))
    assert err.value.status == 409


MAX_NAME_LENGTH = 48


def test_create_with_invalid_characters_rejected(vclusters: VClustersApi) -> None:
    with pytest.raises(ApiError) as err:
        vclusters.create(vcluster_payload("Upper_Case!", **NEVER_STARTS))
    assert err.value.status == 422


def test_name_of_max_length_accepted(vcluster_factory: VClusterFactory) -> None:
    name = unique_name("max").ljust(MAX_NAME_LENGTH, "x")
    assert vcluster_factory(name=name, **NEVER_STARTS).name == name


@pytest.mark.xfail(
    strict=True,
    reason="Known defect: a name over 48 characters returns 500 instead of 422",
)
def test_name_over_max_length_rejected_as_invalid(vclusters: VClustersApi) -> None:
    name = unique_name("long").ljust(MAX_NAME_LENGTH + 1, "x")
    with pytest.raises(ApiError) as err:
        vclusters.create(vcluster_payload(name, **NEVER_STARTS))
    assert err.value.status == 422, err.value.message


def test_get_missing_vcluster_not_found(vclusters: VClustersApi) -> None:
    with pytest.raises(ApiError) as err:
        vclusters.get(unique_name("missing"))
    assert err.value.status == 404
