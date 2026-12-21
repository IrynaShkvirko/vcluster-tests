import pytest

from vct.utils.redact import MASK, redact

pytestmark = pytest.mark.unit


def test_masks_secret_keys_at_any_depth_and_any_case() -> None:
    data = {
        "username": "admin",
        "password": "p",
        "items": [{"accessKey": "k", "name": "n"}],
        "nested": {"Authorization": "Bearer t"},
    }
    assert redact(data) == {
        "username": "admin",
        "password": MASK,
        "items": [{"accessKey": MASK, "name": "n"}],
        "nested": {"Authorization": MASK},
    }


def test_leaves_input_unchanged_and_passes_scalars_through() -> None:
    data = {"password": "p"}
    redact(data)
    assert data == {"password": "p"}
    assert redact("text") == "text"
    assert redact(None) is None
