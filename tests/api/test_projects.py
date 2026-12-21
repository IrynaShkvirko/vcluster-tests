import allure
import pytest

from framework.api import schema
from framework.api.client import ApiError
from framework.api.projects import Project, ProjectFactory, ProjectsApi
from framework.factories import RUN_LABEL, project_payload, unique_name

pytestmark = [pytest.mark.api, allure.feature("Projects")]


@pytest.mark.smoke
def test_create_project(project_factory: ProjectFactory, run_id: str) -> None:
    name = unique_name("proj")
    project = project_factory(name=name, display_name="Team A", description="Team A sandbox")

    assert project.name == name
    assert project.display_name == "Team A"
    assert project.description == "Team A sandbox"
    assert project.owner == "admin"
    assert project.labels[RUN_LABEL] == run_id


def test_get_project(projects: ProjectsApi, project: Project) -> None:
    fetched = projects.get(project.name)
    assert (fetched.name, fetched.display_name) == (project.name, project.display_name)


def test_list_projects_by_label(projects: ProjectsApi, project_factory: ProjectFactory) -> None:
    group = unique_name("grp")
    expected = {project_factory(labels={"group": group}).name for _ in range(2)}
    project_factory()  # same run, different group: must not be listed

    listed = {p.name for p in projects.list(f"group={group}")}
    assert listed == expected


def test_update_project(projects: ProjectsApi, project: Project) -> None:
    projects.update(project.name, displayName="Renamed", description="Updated")

    fetched = projects.get(project.name)
    assert (fetched.display_name, fetched.description) == ("Renamed", "Updated")


def test_replace_with_stale_version_conflicts(projects: ProjectsApi, project: Project) -> None:
    stale = projects.get(project.name).raw
    projects.update(project.name, displayName="Changed by someone else")

    stale["spec"]["displayName"] = "My change"
    with pytest.raises(ApiError) as err:
        projects.replace(stale)
    assert err.value.status == 409


def test_delete_project(projects: ProjectsApi, project_factory: ProjectFactory) -> None:
    project = project_factory()
    projects.delete(project.name)

    # Only the end state is guaranteed. Usually the project lingers as "deleting" for a few
    # seconds (cleanup finalizer), but if DELETE arrives before the controller added that
    # finalizer it is gone at once: asserting the in-between state was flaky under load.
    projects.wait_deleted(project.name, timeout=60)


def test_create_duplicate_name_conflicts(
    projects: ProjectsApi, project: Project, run_id: str
) -> None:
    with pytest.raises(ApiError) as err:
        projects.create(project_payload(project.name, labels={RUN_LABEL: run_id}))
    assert err.value.status == 409
    assert err.value.body["reason"] == "AlreadyExists"


@pytest.mark.parametrize(
    "name",
    ["Upper_Case!", "a" * 70, ""],
    ids=["invalid-characters", "too-long", "empty"],
)
def test_create_with_invalid_name_rejected(projects: ProjectsApi, name: str) -> None:
    payload = project_payload()
    payload["metadata"]["name"] = name
    with pytest.raises(ApiError) as err:
        projects.create(payload)
    assert err.value.status == 422


@pytest.mark.parametrize("action", ["get", "delete"])
def test_missing_project_not_found(projects: ProjectsApi, action: str) -> None:
    with pytest.raises(ApiError) as err:
        getattr(projects, action)(unique_name("missing"))
    assert err.value.status == 404


@pytest.mark.xfail(
    strict=True,
    reason="Known defect: unset list fields (spec.allowed*) are null, the spec says array",
)
def test_project_matches_schema_exactly(projects: ProjectsApi, project: Project) -> None:
    # Every response is already validated; this one also checks the tolerated deviations.
    schema.validate(projects.get(project.name).raw, strict=True)
