"""Bounded, read-only Playwright application crawler."""

from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable
from typing import Literal
from urllib.parse import urljoin, urlparse

from playwright.async_api import Response, async_playwright

from tracewise.browser.route_guard import install_policy_route_guard
from tracewise.core.application_model import (
    ApplicationModel,
    DiscoveryStats,
    DiscoveryWarning,
    ObservedEndpoint,
    RouteRecord,
)
from tracewise.core.errors import DiscoveryError, TargetPolicyError
from tracewise.core.target_policy import (
    TargetScope,
    extract_origin,
    normalize_url,
    validate_navigation_request,
)
from tracewise.credentials.subprocess_env import build_sanitized_subprocess_env
from tracewise.discovery.inspector import inspect_page


async def discover_application(
    *,
    base_url: str,
    allowed_origins: list[str] | None = None,
    environment: Literal["local", "staging", "custom"] = "local",
    allow_private_networks: bool = False,
    allow_remote_confirmed: bool = False,
    max_routes: int = 30,
    max_depth: int = 4,
    max_navigations: int = 50,
    request_timeout_ms: int = 15_000,
    headless: bool = True,
    on_progress: Callable[[str], None] | None = None,
) -> ApplicationModel:
    """Discover reachable same-origin routes in strict read-only mode."""
    start_ms = time.monotonic()
    scope = TargetScope.from_base_url(
        base_url,
        allowed_origins=allowed_origins,
        environment=environment,
        allow_private_networks=allow_private_networks,
        allow_remote_confirmed=allow_remote_confirmed,
    )
    entry_url = normalize_url(base_url)

    visited: set[str] = set()
    queued: set[str] = {entry_url}
    queue: deque[tuple[str, int]] = deque([(entry_url, 0)])

    routes: list[RouteRecord] = []
    warnings: list[DiscoveryWarning] = []
    endpoint_statuses: dict[tuple[str, str], set[int]] = {}

    navigations_attempted = 0
    routes_skipped = 0
    max_depth_reached = 0

    try:
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(
                headless=headless,
                env=dict[str, str | float | bool](build_sanitized_subprocess_env()),
            )
            try:
                context = await browser.new_context(storage_state=None)
                try:

                    def _on_blocked(blocked_url: str, reason: str, is_redirect: bool) -> None:
                        category: Literal[
                            "origin_blocked",
                            "redirect_blocked",
                            "scheme_rejected",
                        ] = "redirect_blocked" if is_redirect else "origin_blocked"
                        if "Unsupported URL scheme" in reason:
                            category = "scheme_rejected"
                        warnings.append(
                            DiscoveryWarning(
                                url=blocked_url,
                                reason=reason,
                                category=category,
                            )
                        )

                    await install_policy_route_guard(context, scope, on_blocked=_on_blocked)
                    page = await context.new_page()

                    def _on_response(response: Response) -> None:
                        req = response.request
                        if req.resource_type not in {"xhr", "fetch"}:
                            return
                        try:
                            origin = extract_origin(response.url)
                        except TargetPolicyError:
                            return
                        if origin not in scope.allowed_origins:
                            return
                        path = urlparse(response.url).path or "/"
                        endpoint_statuses.setdefault((req.method.upper(), path), set()).add(
                            response.status
                        )

                    page.on("response", _on_response)

                    while queue:
                        if len(routes) >= max_routes:
                            routes_skipped += len(queue)
                            warnings.append(
                                DiscoveryWarning(
                                    url=queue[0][0],
                                    reason=f"Reached max_routes limit ({max_routes}).",
                                    category="limit_reached",
                                )
                            )
                            break
                        if navigations_attempted >= max_navigations:
                            routes_skipped += len(queue)
                            warnings.append(
                                DiscoveryWarning(
                                    url=queue[0][0],
                                    reason=f"Reached max_navigations limit ({max_navigations}).",
                                    category="limit_reached",
                                )
                            )
                            break

                        current_url, depth = queue.popleft()
                        if current_url in visited:
                            continue
                        visited.add(current_url)
                        max_depth_reached = max(max_depth_reached, depth)
                        navigations_attempted += 1

                        parsed_cur = urlparse(current_url)
                        cur_path = parsed_cur.path or "/"
                        if on_progress is not None:
                            on_progress(
                                f"Discovering routes ({len(visited)}/{max_routes}): {cur_path}…"
                            )

                        try:
                            response = await page.goto(
                                current_url,
                                wait_until="domcontentloaded",
                                timeout=request_timeout_ms,
                            )
                        except Exception as exc:
                            routes.append(
                                RouteRecord(
                                    path=cur_path,
                                    url=current_url,
                                    depth=depth,
                                    reachable=False,
                                    error=str(exc),
                                )
                            )
                            warnings.append(
                                DiscoveryWarning(
                                    url=current_url,
                                    reason=f"Navigation failed: {exc}",
                                    category="navigation_error",
                                )
                            )
                            continue

                        # Allow brief passive async fetches (e.g., on-load API calls) to settle.
                        await page.wait_for_timeout(150)

                        status_code = response.status if response is not None else None
                        title, headings, raw_links, elements, forms = await inspect_page(page)

                        discovered_links: list[str] = []
                        for raw_href in raw_links:
                            joined = urljoin(current_url, raw_href)
                            try:
                                norm_link = validate_navigation_request(joined, scope)
                            except TargetPolicyError as exc:
                                warnings.append(
                                    DiscoveryWarning(
                                        url=joined,
                                        reason=exc.message,
                                        category=(
                                            "scheme_rejected"
                                            if "Unsupported URL scheme" in exc.message
                                            else "origin_blocked"
                                        ),
                                    )
                                )
                                continue

                            if norm_link not in discovered_links:
                                discovered_links.append(norm_link)

                            if norm_link not in visited and norm_link not in queued:
                                if depth + 1 <= max_depth:
                                    queued.add(norm_link)
                                    queue.append((norm_link, depth + 1))
                                else:
                                    routes_skipped += 1

                        routes.append(
                            RouteRecord(
                                path=cur_path,
                                url=current_url,
                                depth=depth,
                                status_code=status_code,
                                title=title,
                                headings=headings,
                                links=discovered_links,
                                elements=elements,
                                forms=forms,
                                reachable=True,
                            )
                        )
                finally:
                    await context.close()
            finally:
                await browser.close()
    except TargetPolicyError:
        raise
    except Exception as exc:
        raise DiscoveryError(
            f"Browser discovery failed: {exc}",
            hint="Run `tracewise doctor` to verify Playwright and Chromium installation.",
        ) from exc

    observed_endpoints = [
        ObservedEndpoint(method=method, path=path, status_codes=sorted(codes))
        for (method, path), codes in sorted(endpoint_statuses.items())
    ]

    elapsed_ms = int((time.monotonic() - start_ms) * 1000)
    return ApplicationModel(
        base_url=entry_url,
        base_origin=scope.base_origin,
        routes=routes,
        observed_endpoints=observed_endpoints,
        warnings=warnings,
        stats=DiscoveryStats(
            routes_visited=len(routes),
            routes_skipped=routes_skipped,
            navigations_attempted=navigations_attempted,
            max_depth_reached=max_depth_reached,
            duration_ms=elapsed_ms,
        ),
    )
