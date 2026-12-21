"""JSON client over Playwright's APIRequestContext: auth header, logging, typed errors, and
schema validation of every successful response."""

import json
import logging
import time
from collections.abc import Callable
from typing import Any

import allure
from playwright.sync_api import APIRequestContext

from framework.api import schema
from framework.coverage import recorder
from framework.redact import redact

log = logging.getLogger("vct.api")


class ApiError(Exception):
    """Raised for any HTTP status >= 400. Tests assert on `.status` and `.message`."""

    def __init__(self, method: str, path: str, status: int, body: Any) -> None:
        self.status = status
        self.body = body
        self.message = body.get("message", "") if isinstance(body, dict) else str(body)
        super().__init__(f"{method} {path} -> {status}: {self.message}")


class ApiClient:
    def __init__(self, context: APIRequestContext, token: str | None = None) -> None:
        self._context = context
        # Headers are never logged, so the token can't leak through this client.
        self._headers = {"Authorization": f"Bearer {token}"} if token is not None else {}

    def request(
        self, method: str, path: str, body: Any = None, content_type: str | None = None
    ) -> Any:
        """Send a request and return the parsed JSON body; raise ApiError on failure."""
        headers = {**self._headers, "Content-Type": content_type} if content_type else self._headers
        # One Allure step per call, with the (redacted) request and response attached.
        with allure.step(f"{method} {path}"):
            if body is not None:
                _attach("request", redact(body))
            log.debug("%s %s request=%s", method, path, redact(body))
            started = time.monotonic()
            response = self._context.fetch(path, method=method, headers=headers, data=body)
            elapsed_ms = (time.monotonic() - started) * 1000

            text = response.text()
            try:
                parsed: Any = json.loads(text) if text else None
            except json.JSONDecodeError:
                parsed = text

            log.info("%s %s -> %d (%.0f ms)", method, path, response.status, elapsed_ms)
            log.debug("%s %s response=%s", method, path, redact(parsed))
            _attach(f"response {response.status}", redact(parsed))
            recorder.record(method, path, response.status)

        # Raised after the step closes: an error a test expects (e.g. 401) shouldn't
        # show up as a failed step inside a passing test.
        if response.status >= 400:
            raise ApiError(method, path, response.status, parsed)
        schema.validate(parsed)
        return parsed

    def get(self, path: str) -> Any:
        return self.request("GET", path)

    def post(self, path: str, body: Any) -> Any:
        return self.request("POST", path, body)

    def put(self, path: str, body: Any) -> Any:
        return self.request("PUT", path, body)

    def patch(self, path: str, operations: list[dict[str, Any]]) -> Any:
        """JSON patch (RFC 6902). The Platform rejects merge-patch with 415."""
        return self.request("PATCH", path, operations, content_type="application/json-patch+json")

    def delete(self, path: str) -> Any:
        return self.request("DELETE", path)


def _attach(name: str, data: Any) -> None:
    if isinstance(data, str):
        allure.attach(data, name, allure.attachment_type.TEXT)
    else:
        allure.attach(json.dumps(data, indent=2, default=str), name, allure.attachment_type.JSON)


# Signature of the `new_client` fixture: new_client(token=None) -> ApiClient
ClientFactory = Callable[..., ApiClient]
