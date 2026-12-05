"""Unit tests for deterministic detectors and environment-error separation."""

from datetime import UTC, datetime

import pytest

from tracewise.analysis.detectors import analyze_run
from tracewise.core.execution import ActionResult, RawObservationEvent, RunSummary, WorkerResult
from tracewise.evidence.store import collect_run_evidence


def _build_summary(results: list[WorkerResult]) -> RunSummary:
    now = datetime.now(UTC)
    summary = RunSummary(
        run_id="run-test",
        base_url="http://127.0.0.1:8000",
        base_origin="http://127.0.0.1:8000",
        started_at=now,
        ended_at=now,
        duration_ms=50,
        status="failed",
        workers_used=1,
        results=results,
    )
    artifacts, records = collect_run_evidence(summary)
    return summary.model_copy(update={"evidence_artifacts": artifacts, "evidence_records": records})


@pytest.mark.unit
def test_detectors_emit_confirmed_findings_for_assertions_pageerror_and_5xx() -> None:
    now = datetime.now(UTC)
    worker = WorkerResult(
        scenario_id="SC-1",
        scenario_name="Broken",
        status="failed",
        started_at=now,
        ended_at=now,
        duration_ms=30,
        action_results=[
            ActionResult(
                step_index=1,
                action="assert_text",
                status="failed",
                started_at=now,
                ended_at=now,
                duration_ms=10,
                url="http://127.0.0.1:8000/broken",
                error_message="Expected 'OK'",
            )
        ],
        observations=[
            RawObservationEvent(
                kind="pageerror",
                url="http://127.0.0.1:8000/broken",
                message="Error: Demo unhandled pageerror",
                step_index=1,
            ),
            RawObservationEvent(
                kind="http_error",
                url="http://127.0.0.1:8000/api/broken",
                method="GET",
                status_code=500,
                message="HTTP 500 on GET /api/broken",
                step_index=1,
            ),
        ],
    )

    findings = analyze_run(_build_summary([worker]))
    by_cat = {f.category: f for f in findings}
    assert set(by_cat) == {"assertion_failure", "pageerror", "http_5xx"}
    for f in findings:
        assert f.status == "confirmed"
        assert f.severity == "high"
        assert len(f.evidence_ids) >= 1


@pytest.mark.unit
def test_environment_error_not_classified_as_app_bug() -> None:
    now = datetime.now(UTC)
    worker = WorkerResult(
        scenario_id="SC-1",
        scenario_name="Down",
        status="error",
        started_at=now,
        ended_at=now,
        duration_ms=5,
        environment_error=True,
        error_message="net::ERR_CONNECTION_REFUSED",
        action_results=[
            ActionResult(
                step_index=1,
                action="navigate",
                status="error",
                started_at=now,
                ended_at=now,
                duration_ms=5,
                url="http://127.0.0.1:8000/",
                error_message="net::ERR_CONNECTION_REFUSED",
            )
        ],
    )

    findings = analyze_run(_build_summary([worker]))
    assert len(findings) == 1
    assert findings[0].category == "environment_error"
    assert findings[0].severity == "informational"
    assert findings[0].status == "suspected"
