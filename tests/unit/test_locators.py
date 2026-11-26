"""Unit tests for locator resolution priority, execution models, and core purity."""

import ast
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from tracewise.browser.locators import describe_locator, resolve_locator
from tracewise.core.execution import ActionResult, RawObservationEvent, WorkerResult
from tracewise.core.scenario import LocatorSpec


@pytest.mark.unit
def test_describe_locator_and_priority_order() -> None:
    page = MagicMock()

    resolve_locator(page, LocatorSpec(test_id="btn-1", css=".btn"))
    page.get_by_test_id.assert_called_once_with("btn-1")

    page.reset_mock()
    resolve_locator(page, LocatorSpec(role="button", name="Save", text="Save"))
    page.get_by_role.assert_called_once_with("button", name="Save")

    page.reset_mock()
    resolve_locator(page, LocatorSpec(label="Email", css="#email"))
    page.get_by_label.assert_called_once_with("Email")

    page.reset_mock()
    resolve_locator(page, LocatorSpec(text="Home"))
    page.get_by_text.assert_called_once_with("Home")

    page.reset_mock()
    resolve_locator(page, LocatorSpec(css="main > h1"))
    page.locator.assert_called_once_with("main > h1")

    assert "role='button' name='Save'" in describe_locator(LocatorSpec(role="button", name="Save"))


@pytest.mark.unit
def test_execution_models_and_no_playwright_import() -> None:
    now = datetime.now(UTC)
    action = ActionResult(
        step_index=1,
        action="fill",
        status="passed",
        started_at=now,
        ended_at=now,
        duration_ms=12,
        value_redacted=True,
    )
    obs = RawObservationEvent(kind="http_error", url="http://localhost/api/broken", message="500")
    worker = WorkerResult(
        scenario_id="SC-1",
        scenario_name="Test",
        status="passed",
        started_at=now,
        ended_at=now,
        duration_ms=15,
        action_results=[action],
        observations=[obs],
    )
    reloaded = WorkerResult.model_validate_json(worker.model_dump_json())
    assert reloaded.action_results[0].value_redacted is True
    assert reloaded.observations[0].kind == "http_error"

    src = Path("src/tracewise/core/execution.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    imports = {
        node.module.split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module
    }
    assert "playwright" not in imports
