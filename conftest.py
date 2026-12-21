import pytest

from framework.config import Config, load_config


@pytest.fixture(scope="session")
def config() -> Config:
    return load_config()
