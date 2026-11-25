"""Semantic-first Playwright locator resolution."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast

from tracewise.core.errors import ExecutionError
from tracewise.core.scenario import LocatorSpec

if TYPE_CHECKING:
    from playwright.async_api import Locator, Page


def describe_locator(spec: LocatorSpec) -> str:
    """Return a concise, secret-free description of a LocatorSpec."""
    parts: list[str] = []
    if spec.test_id:
        parts.append(f"test_id={spec.test_id!r}")
    if spec.role:
        role_desc = f"role={spec.role!r}"
        if spec.name:
            role_desc += f" name={spec.name!r}"
        parts.append(role_desc)
    if spec.label:
        parts.append(f"label={spec.label!r}")
    if spec.text:
        parts.append(f"text={spec.text!r}")
    if spec.css:
        parts.append(f"css={spec.css!r}")
    return ", ".join(parts) if parts else "empty-locator"


def resolve_locator(page: Page, spec: LocatorSpec) -> Locator:
    """Resolve LocatorSpec in priority order: test_id -> role -> label -> text -> css."""
    if spec.test_id is not None:
        return page.get_by_test_id(spec.test_id)
    if spec.role is not None:
        return page.get_by_role(cast(Any, spec.role), name=spec.name)
    if spec.label is not None:
        return page.get_by_label(spec.label)
    if spec.text is not None:
        return page.get_by_text(spec.text)
    if spec.css is not None:
        return page.locator(spec.css)
    raise ExecutionError("LocatorSpec has no usable selector.")
