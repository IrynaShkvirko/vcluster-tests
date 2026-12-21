"""A user with no extra permissions is refused. Writes are only attempted on objects these tests
created themselves, so a broken permission check can't damage anything real."""

import allure
import pytest

from framework.api import platform
from framework.api.client import ApiClient, ApiError
from framework.api.platform import MANAGEMENT
from framework.api.projects import PATH as PROJECTS_PATH
from framework.api.projects import Project, ProjectsApi
from framework.api.users import User
from framework.factories import RUN_LABEL, project_payload

pytestmark = [pytest.mark.api, allure.feature("Permissions")]


@pytest.mark.smoke
def test_new_user_can_log_in(restricted_api: ApiClient, restricted_user: tuple[User, str]) -> None:
    user, _ = restricted_user
    assert platform.whoami(restricted_api)["username"] == user.username


def test_user_without_rights_cannot_create_project(
    restricted_api: ApiClient, restricted_user: tuple[User, str], run_id: str
) -> None:
    user, _ = restricted_user
    with pytest.raises(ApiError) as err:
        restricted_api.post(PROJECTS_PATH, project_payload(labels={RUN_LABEL: run_id}))
    assert err.value.status == 403
    assert user.username in err.value.message


def test_user_without_rights_cannot_update_others_project(
    restricted_api: ApiClient, projects: ProjectsApi, project: Project
) -> None:
    with pytest.raises(ApiError) as err:
        ProjectsApi(restricted_api).update(project.name, displayName="Hijacked")
    assert err.value.status == 403
    assert projects.get(project.name).display_name == project.display_name


def test_user_without_rights_cannot_delete_others_project(
    restricted_api: ApiClient, projects: ProjectsApi, project: Project
) -> None:
    with pytest.raises(ApiError) as err:
        ProjectsApi(restricted_api).delete(project.name)
    assert err.value.status == 403
    assert not projects.get(project.name).deleting


def test_user_sees_only_themselves_in_user_list(
    restricted_api: ApiClient, restricted_user: tuple[User, str]
) -> None:
    user, _ = restricted_user
    listed = restricted_api.get(f"{MANAGEMENT}/users")["items"]
    assert [u["metadata"]["name"] for u in listed] == [user.name]
