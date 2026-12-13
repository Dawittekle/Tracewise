"""Unit tests for branded offline HTML report rendering, embedded fonts, and CSP."""

from __future__ import annotations

import base64
import re
from datetime import UTC, datetime

import pytest

from tracewise.core.execution import RunSummary, WorkerResult
from tracewise.core.finding import Finding
from tracewise.reporting.html_renderer import render_html_report
from tracewise.reporting.models import build_report_bundle


@pytest.mark.unit
def test_offline_html_report_embeds_fonts_svgs_and_brand_tokens() -> None:
    now = datetime.now(UTC)
    summary = RunSummary(
        run_id="run-brand-html",
        base_url="https://app.example.invalid/dashboard",
        base_origin="https://app.example.invalid",
        started_at=now,
        ended_at=now,
        duration_ms=85,
        status="failed",
        workers_used=1,
        results=[
            WorkerResult(
                scenario_id="SC-001",
                scenario_name="Checkout smoke",
                status="failed",
                started_at=now,
                ended_at=now,
                duration_ms=85,
            )
        ],
        findings=[
            Finding(
                id="FND-001",
                fingerprint="a" * 64,
                title="500 error on /api/checkout",
                category="http_5xx",
                route="/api/checkout",
                scenario_ids=["SC-001"],
                status="confirmed",
                severity="high",
                confidence="high",
                description="HTTP 500 returned.",
                evidence_ids=["ev-1"],
            )
        ],
    )

    html_out = render_html_report(build_report_bundle(summary))

    # Offline CSP and zero external resource requests.
    expected_csp = (
        "default-src 'none'; img-src 'self' data:; "
        "font-src data:; style-src 'unsafe-inline';"
    )
    assert expected_csp in html_out
    assert not re.search(r"<(script|link)\b", html_out, re.IGNORECASE)
    assert not re.search(r'url\(["\']?https?://', html_out, re.IGNORECASE)
    assert not re.search(r'<img[^>]+src=["\']https?://', html_out, re.IGNORECASE)

    # Embedded IBM Plex WOFF2 fonts decode cleanly.
    font_b64_matches = re.findall(r'data:font/woff2;base64,([A-Za-z0-9+/=]+)', html_out)
    assert len(font_b64_matches) == 4
    for encoded in font_b64_matches:
        assert base64.b64decode(encoded)[:4] == b"wOF2"

    # Brand palette, dark/print stylesheets, SVGs, and non-color labels.
    assert "#F5F4EF" in html_out
    assert "#11161B" in html_out
    assert "#B7F36B" in html_out
    assert "@media (prefers-color-scheme: dark)" in html_out
    assert "@media print" in html_out
    assert "<svg " in html_out
    assert "Severity: High" in html_out
    assert "Status: Confirmed" in html_out
    assert "Confidence: High" in html_out
    assert "SIL Open Font License 1.1" in html_out
