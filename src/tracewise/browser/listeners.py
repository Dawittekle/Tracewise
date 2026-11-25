"""Playwright page observation listeners (errors, console, failed requests)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from tracewise.core.errors import TargetPolicyError
from tracewise.core.execution import RawObservationEvent
from tracewise.core.target_policy import TargetScope, extract_origin

if TYPE_CHECKING:
    from playwright.async_api import ConsoleMessage, Error, Page, Request, Response


class ObservationCollector:
    """Collects runtime page errors, console errors, and first-party HTTP failures."""

    def __init__(self, scope: TargetScope) -> None:
        self._scope = scope
        self.events: list[RawObservationEvent] = []
        self.current_step_index: int | None = None

    def attach(self, page: Page) -> None:
        """Attach non-intrusive listeners to a Playwright Page."""
        page.on("pageerror", self._on_pageerror)
        page.on("console", self._on_console)
        page.on("requestfailed", self._on_requestfailed)
        page.on("response", self._on_response)

    def record_policy_block(self, url: str, reason: str) -> None:
        self.events.append(
            RawObservationEvent(
                kind="policy_blocked",
                url=url,
                message=reason,
                step_index=self.current_step_index,
            )
        )

    def _on_pageerror(self, error: Error) -> None:
        self.events.append(
            RawObservationEvent(
                kind="pageerror",
                url=self._scope.base_origin,
                message=str(error),
                step_index=self.current_step_index,
            )
        )

    def _on_console(self, msg: ConsoleMessage) -> None:
        if msg.type != "error":
            return
        self.events.append(
            RawObservationEvent(
                kind="console_error",
                url=self._scope.base_origin,
                message=msg.text,
                step_index=self.current_step_index,
            )
        )

    def _on_requestfailed(self, request: Request) -> None:
        failure = request.failure or "request failed"
        if "ERR_BLOCKED_BY_CLIENT" in failure:
            # Already recorded by route policy guard if blocked by Tracewise.
            return
        self.events.append(
            RawObservationEvent(
                kind="request_failed",
                url=request.url,
                method=request.method,
                message=failure,
                step_index=self.current_step_index,
            )
        )

    def _on_response(self, response: Response) -> None:
        if response.status < 400:
            return
        try:
            origin = extract_origin(response.url)
        except TargetPolicyError:
            return
        if origin not in self._scope.allowed_origins:
            return
        req = response.request
        self.events.append(
            RawObservationEvent(
                kind="http_error",
                url=response.url,
                method=req.method,
                status_code=response.status,
                message=f"HTTP {response.status} on {req.method} {response.url}",
                step_index=self.current_step_index,
            )
        )
