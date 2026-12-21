import pytest

from framework.waits import wait_until

pytestmark = pytest.mark.unit


def test_returns_first_truthy_result() -> None:
    results = iter([None, 0, "ready"])
    assert wait_until(lambda: next(results), timeout=5, interval=0) == "ready"


def test_times_out_with_description() -> None:
    with pytest.raises(TimeoutError, match="project x deleted"):
        wait_until(lambda: False, timeout=0.05, interval=0.01, what="project x deleted")
