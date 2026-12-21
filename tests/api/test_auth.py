import allure
import pytest

from framework.api import platform
from framework.api.client import ApiClient, ApiError, ClientFactory
from framework.config import Config

pytestmark = [pytest.mark.api, allure.feature("Authentication")]


@pytest.mark.smoke
def test_login_returns_access_key(anon_api: ApiClient, config: Config) -> None:
    token = platform.login(anon_api, config.admin_user, config.admin_password)
    assert token


@pytest.mark.smoke
def test_token_identifies_logged_in_user(api: ApiClient, config: Config) -> None:
    assert platform.whoami(api)["username"] == config.admin_user


@pytest.mark.parametrize(
    "username", ["admin", "no-such-user"], ids=["wrong-password", "unknown-user"]
)
def test_wrong_credentials_rejected_with_same_message(anon_api: ApiClient, username: str) -> None:
    # Same status and message for both cases, so the error doesn't reveal which users exist.
    with pytest.raises(ApiError) as err:
        platform.login(anon_api, username, "wrong-password")
    assert err.value.status == 400
    assert err.value.message == "wrong username or password"


def test_login_without_username_rejected(anon_api: ApiClient) -> None:
    with pytest.raises(ApiError) as err:
        anon_api.post(platform.LOGIN, {})
    assert err.value.status == 400
    assert err.value.message == "username is missing"


@pytest.mark.parametrize(
    "token", [None, "too-short", "x" * 48], ids=["no-token", "malformed", "unknown-key"]
)
def test_request_without_valid_token_rejected(
    platform_ready: None, new_client: ClientFactory, token: str | None
) -> None:
    with pytest.raises(ApiError) as err:
        platform.whoami(new_client(token))
    assert err.value.status == 401


def test_login_on_one_client_does_not_authenticate_another(
    platform_ready: None, new_client: ClientFactory, config: Config
) -> None:
    # Regression: login sets a long-lived `loft_access_key` cookie. If clients shared a
    # request context, every later "anonymous" request would silently be authenticated.
    platform.login(new_client(), config.admin_user, config.admin_password)
    with pytest.raises(ApiError) as err:
        platform.whoami(new_client())
    assert err.value.status == 401
