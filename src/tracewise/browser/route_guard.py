"""Shared Playwright context.route guard enforcing TargetScope on requests and 30x redirects."""

from __future__ import annotations

from collections.abc import Callable
from urllib.parse import urljoin

from playwright.async_api import BrowserContext, Request, Route

from tracewise.core.errors import TargetPolicyError
from tracewise.core.target_policy import (
    TargetScope,
    validate_navigation_request,
    validate_redirect,
)

_REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})


async def install_policy_route_guard(
    context: BrowserContext,
    scope: TargetScope,
    *,
    on_blocked: Callable[[str, str, bool], None],
) -> None:
    """Install a Playwright route interceptor validating requests and 30x redirects.

    Calls ``on_blocked(url, reason, is_redirect)`` whenever TargetScope rejects a URL.
    """

    async def _handle_route(route: Route, request: Request) -> None:
        try:
            validate_navigation_request(request.url, scope)
        except TargetPolicyError as exc:
            on_blocked(request.url, exc.message, request.redirected_from is not None)
            await route.abort("blockedbyclient")
            return

        if request.is_navigation_request() and request.method in {"GET", "HEAD"}:
            try:
                api_resp = await route.fetch(max_redirects=0)
            except Exception:
                # Preserve native Playwright connection/DNS errors (e.g. ERR_CONNECTION_REFUSED).
                await route.continue_()
                return

            if api_resp.status in _REDIRECT_STATUSES:
                location = api_resp.headers.get("location")
                if location:
                    next_url = urljoin(request.url, location)
                    try:
                        validate_redirect(request.url, next_url, scope)
                    except TargetPolicyError as exc:
                        on_blocked(next_url, exc.message, True)
                        await route.abort("blockedbyclient")
                        return

            # Let Chromium complete the request natively so remote IP/PNA context is preserved.
            await route.continue_()
            return

        await route.continue_()

    await context.route("**/*", _handle_route)
