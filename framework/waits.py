"""Polling for asynchronous state, instead of fixed sleeps."""

import time
from collections.abc import Callable


def wait_until[T](
    condition: Callable[[], T | None],
    *,
    timeout: float = 60,
    interval: float = 1,
    what: str = "condition",
) -> T:
    """Call `condition` until it returns a truthy value, and return that value.

    Raises TimeoutError after `timeout` seconds. Exceptions from `condition` propagate.
    """
    deadline = time.monotonic() + timeout
    while True:
        result = condition()
        if result:
            return result
        if time.monotonic() >= deadline:
            raise TimeoutError(f"Timed out after {timeout}s waiting for {what}")
        time.sleep(interval)
