import allure
import pytest

from framework.api import platform
from framework.api.client import ApiClient, ApiError, ClientFactory
from framework.api.platform import MANAGEMENT
from framework.api.projects import PROJECT_USER_ROLE, Project, ProjectsApi
from framework.api.teams import TeamFactory, TeamsApi
from framework.api.users import User, UserFactory
from framework.factories import RUN_LABEL, team_payload, unique_name
from framework.waits import wait_until

# A fresh, unactivated Platform blocks creating and deleting teams (403 license limits exceeded).
pytestmark = [pytest.mark.api, pytest.mark.needs_activation, allure.feature("Teams")]


def login_as(new_client: ClientFactory, user: tuple[User, str]) -> ApiClient:
    return new_client(platform.login(new_client(), user[0].username, user[1]))


@pytest.mark.smoke
def test_create_team_with_member(
    team_factory: TeamFactory, user_factory: UserFactory, new_client: ClientFactory
) -> None:
    member = user_factory()
    team = team_factory(display_name="Team A", users=[member[0].name])

    assert team.display_name == "Team A"
    assert team.users == [member[0].name]
    # The member sees the team on their own profile.
    teams = platform.whoami(login_as(new_client, member)).get("teams") or []
    assert team.name in [t["name"] for t in teams]


def test_update_team(teams: TeamsApi, team_factory: TeamFactory) -> None:
    team = team_factory()
    teams.update(team.name, displayName="Renamed")
    assert teams.get(team.name).display_name == "Renamed"


def test_delete_team(teams: TeamsApi, team_factory: TeamFactory) -> None:
    team = team_factory()
    teams.delete(team.name)
    teams.wait_deleted(team.name, timeout=10)


def test_create_duplicate_name_conflicts(
    teams: TeamsApi, team_factory: TeamFactory, run_id: str
) -> None:
    team = team_factory()
    with pytest.raises(ApiError) as err:
        teams.create(team_payload(team.name, labels={RUN_LABEL: run_id}))
    assert err.value.status == 409


def test_team_accepts_unknown_user_name(team_factory: TeamFactory) -> None:
    # No reference check: membership is resolved when the user logs in. A typo goes unnoticed.
    ghost = unique_name("no-such-user")
    assert team_factory(users=[ghost]).users == [ghost]


def test_team_membership_grants_read_only_project_access(
    projects: ProjectsApi,
    project: Project,
    team_factory: TeamFactory,
    user_factory: UserFactory,
    new_client: ClientFactory,
) -> None:
    member = user_factory()
    as_member = ProjectsApi(login_as(new_client, member))
    with pytest.raises(ApiError) as err:
        as_member.get(project.name)
    assert err.value.status == 403

    team = team_factory(users=[member[0].name])
    projects.update(
        project.name,
        members=[
            {
                "kind": "Team",
                "group": "storage.loft.sh",
                "name": team.name,
                "clusterRole": PROJECT_USER_ROLE,
            }
        ],
    )

    def can_read() -> bool:
        try:
            as_member.get(project.name)
        except ApiError as e:
            if e.status != 403:
                raise
            return False
        return True

    # Access is granted asynchronously (about a second).
    wait_until(can_read, timeout=15, interval=1, what="project access through the team")
    assert project.name in [p.name for p in as_member.list()]
    with pytest.raises(ApiError) as err:
        as_member.update(project.name, displayName="Changed by a member")
    assert err.value.status == 403


def test_user_without_rights_cannot_see_teams(
    restricted_api: ApiClient, team_factory: TeamFactory
) -> None:
    team = team_factory()
    assert restricted_api.get(f"{MANAGEMENT}/teams")["items"] == []
    with pytest.raises(ApiError) as err:
        TeamsApi(restricted_api).get(team.name)
    assert err.value.status == 403
