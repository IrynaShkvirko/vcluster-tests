import pytest

from framework.config import ConfigError, load_config

pytestmark = pytest.mark.unit

BASE = {"BASE_URL": "https://localhost:9898/", "ADMIN_PASSWORD": "s3cret"}


def test_defaults_and_trailing_slash() -> None:
    cfg = load_config(BASE)
    assert cfg.base_url == "https://localhost:9898"
    assert cfg.admin_user == "admin"
    assert cfg.verify_tls is False
    assert cfg.platform_version is None


def test_overrides() -> None:
    overrides = {"ADMIN_USER": "qa", "VERIFY_TLS": "True", "PLATFORM_VERSION": "5.0.1"}
    cfg = load_config({**BASE, **overrides})
    assert cfg.admin_user == "qa"
    assert cfg.verify_tls is True
    assert cfg.platform_version == "5.0.1"


def test_missing_required_lists_all_names() -> None:
    with pytest.raises(ConfigError, match="BASE_URL, ADMIN_PASSWORD"):
        load_config({})


def test_password_not_in_repr() -> None:
    assert "s3cret" not in repr(load_config(BASE))
