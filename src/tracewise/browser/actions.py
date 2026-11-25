"""Deterministic Playwright handlers for the 11 allowlisted ScenarioSteps."""

from __future__ import annotations

import re
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Literal
from urllib.parse import urljoin

from playwright.async_api import expect

from tracewise.browser.locators import describe_locator, resolve_locator
from tracewise.core.errors import TargetPolicyError
from tracewise.core.execution import ActionResult
from tracewise.core.scenario import (
    AssertTextStep,
    AssertUrlStep,
    AssertVisibleStep,
    CheckStep,
    ClickStep,
    FillStep,
    NavigateStep,
    ScenarioStep,
    ScreenshotStep,
    SelectStep,
    UncheckStep,
    WaitForStep,
)
from tracewise.core.target_policy import TargetScope, validate_navigation_request

if TYPE_CHECKING:
    from playwright.async_api import Locator, Page

_SENSITIVE_FIELD_RE = re.compile(r"(password|passwd|secret|token|api[_-]?key)", re.IGNORECASE)


async def _is_sensitive_fill(step: FillStep, locator: Locator) -> bool:
    if step.sensitive:
        return True
    desc = describe_locator(step.target)
    if _SENSITIVE_FIELD_RE.search(desc):
        return True
    try:
        input_type = await locator.get_attribute("type", timeout=1_000)
        if input_type and input_type.lower() == "password":
            return True
    except Exception:
        pass
    return False


async def execute_step(
    page: Page,
    step: ScenarioStep,
    *,
    step_index: int,
    scope: TargetScope,
    base_url: str,
    action_timeout_ms: int = 15_000,
    screenshot_dir: Path | None = None,
    scenario_id: str = "scenario",
) -> ActionResult:
    """Execute one validated ScenarioStep and return a timed ActionResult."""
    started_at = datetime.now(UTC)
    t0 = time.monotonic()
    locator_summary: str | None = None
    value_redacted = False
    screenshot_path: str | None = None
    status: Literal["passed", "failed", "error"] = "passed"
    error_message: str | None = None

    try:
        if isinstance(step, NavigateStep):
            resolved = (
                urljoin(base_url, step.target) if step.target.startswith("/") else step.target
            )
            validated = validate_navigation_request(resolved, scope)
            await page.goto(validated, wait_until="domcontentloaded", timeout=action_timeout_ms)

        elif isinstance(step, ClickStep):
            locator_summary = describe_locator(step.target)
            await resolve_locator(page, step.target).click(timeout=action_timeout_ms)

        elif isinstance(step, FillStep):
            locator_summary = describe_locator(step.target)
            locator = resolve_locator(page, step.target)
            value_redacted = await _is_sensitive_fill(step, locator)
            await locator.fill(step.value, timeout=action_timeout_ms)

        elif isinstance(step, SelectStep):
            locator_summary = describe_locator(step.target)
            await resolve_locator(page, step.target).select_option(
                step.value, timeout=action_timeout_ms
            )

        elif isinstance(step, CheckStep):
            locator_summary = describe_locator(step.target)
            await resolve_locator(page, step.target).check(timeout=action_timeout_ms)

        elif isinstance(step, UncheckStep):
            locator_summary = describe_locator(step.target)
            await resolve_locator(page, step.target).uncheck(timeout=action_timeout_ms)

        elif isinstance(step, WaitForStep):
            locator_summary = describe_locator(step.target)
            timeout = step.timeout_ms or action_timeout_ms
            await resolve_locator(page, step.target).wait_for(state=step.state, timeout=timeout)

        elif isinstance(step, AssertVisibleStep):
            locator_summary = describe_locator(step.target)
            locator = resolve_locator(page, step.target)
            await expect(locator).to_be_visible(timeout=action_timeout_ms)

        elif isinstance(step, AssertTextStep):
            locator_summary = describe_locator(step.target)
            locator = resolve_locator(page, step.target)
            if step.exact:
                await expect(locator).to_have_text(step.expected, timeout=action_timeout_ms)
            else:
                await expect(locator).to_contain_text(step.expected, timeout=action_timeout_ms)

        elif isinstance(step, AssertUrlStep):
            if step.match == "exact":
                await expect(page).to_have_url(step.expected, timeout=action_timeout_ms)
            elif step.match == "prefix":
                pattern = re.compile(rf"^{re.escape(step.expected)}")
                await expect(page).to_have_url(pattern, timeout=action_timeout_ms)
            else:
                pattern = re.compile(re.escape(step.expected))
                await expect(page).to_have_url(pattern, timeout=action_timeout_ms)

        elif isinstance(step, ScreenshotStep) and screenshot_dir is not None:
            screenshot_dir.mkdir(parents=True, exist_ok=True)
            target_file = (screenshot_dir / f"{scenario_id}_{step.name}.png").resolve()
            if not target_file.is_relative_to(screenshot_dir.resolve()):
                raise ValueError("Screenshot path escaped screenshot directory.")
            await page.screenshot(path=str(target_file), full_page=True)
            screenshot_path = str(target_file)

    except AssertionError as exc:
        status = "failed"
        error_message = str(exc)
    except TargetPolicyError as exc:
        status = "error"
        error_message = exc.message
    except Exception as exc:
        status = "error"
        error_message = str(exc)

    ended_at = datetime.now(UTC)
    duration_ms = int((time.monotonic() - t0) * 1000)

    return ActionResult(
        step_index=step_index,
        action=step.action,
        status=status,
        started_at=started_at,
        ended_at=ended_at,
        duration_ms=duration_ms,
        url=page.url,
        locator_summary=locator_summary,
        value_redacted=value_redacted,
        error_message=error_message,
        screenshot_path=screenshot_path,
    )
