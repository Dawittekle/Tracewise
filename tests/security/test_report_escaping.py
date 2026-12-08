"""Security tests verifying HTML/Markdown escaping against XSS payloads."""

from datetime import UTC, datetime

import pytest

from tracewise.core.execution import RunSummary, WorkerResult
from tracewise.core.finding import Finding
from tracewise.reporting.html_renderer import render_html_report
from tracewise.reporting.markdown_renderer import render_markdown_report
from tracewise.reporting.models import build_report_bundle


@pytest.mark.security
@pytest.mark.unit
def test_html_and_markdown_escape_xss_payloads() -> None:
    now = datetime.now(UTC)
    xss_payload = "<script>alert('xss')</script><img src=x onerror=alert(1)>"
    summary = RunSummary(
        run_id="run-xss",
        base_url="http://127.0.0.1:8000",
        base_origin="http://127.0.0.1:8000",
        started_at=now,
        ended_at=now,
        duration_ms=20,
        status="failed",
        workers_used=1,
        results=[
            WorkerResult(
                scenario_id="SC-XSS",
                scenario_name=xss_payload,
                status="failed",
                started_at=now,
                ended_at=now,
                duration_ms=20,
            )
        ],
        findings=[
            Finding(
                id="FND-001",
                fingerprint="c" * 64,
                title=f"Issue on {xss_payload}",
                category="assertion_failure",
                route="/xss-title",
                scenario_ids=["SC-XSS"],
                status="confirmed",
                severity="high",
                confidence="high",
                description=xss_payload,
                evidence_ids=["ev-1"],
            )
        ],
    )

    bundle = build_report_bundle(summary)
    html_out = render_html_report(bundle)
    assert "<script>alert('xss')</script>" not in html_out
    assert "<img src=x onerror=alert(1)>" not in html_out
    assert "&lt;script&gt;" in html_out
    assert "Content-Security-Policy" in html_out

    md_out = render_markdown_report(bundle)
    assert "<script>" not in md_out
    assert "<img " not in md_out
    assert "&lt;script&gt;" in md_out
