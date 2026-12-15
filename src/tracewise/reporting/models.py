"""Offline report models and rendering helpers."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from tracewise.core.ai import LLMUsageRecord
from tracewise.core.execution import RunSummary
from tracewise.core.performance import LoadRunMetrics
from tracewise.evidence.redactor import redact_text, redact_url

ReportFormat = Literal["html", "json", "markdown"]

PRIVACY_NOTICE = (
    "Screenshots and Playwright traces may capture visible page content or synthetic test data. "
    "Review artifacts before sharing externally."
)


class ReportBundle(BaseModel):
    """Sanitized, versioned data bundle passed to all report renderers."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1] = 1
    generated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    run: RunSummary
    performance_runs: list[LoadRunMetrics] = Field(default_factory=list)
    ai_usage: list[LLMUsageRecord] = Field(default_factory=list)
    has_visual_artifacts: bool = False
    privacy_notice: str = PRIVACY_NOTICE


def build_report_bundle(
    summary: RunSummary,
    *,
    performance_runs: list[LoadRunMetrics] | None = None,
    ai_usage: list[LLMUsageRecord] | None = None,
) -> ReportBundle:
    """Apply defense-in-depth redaction and build a ReportBundle."""
    redacted_findings = [
        f.model_copy(
            update={
                "title": redact_text(f.title),
                "description": redact_text(f.description),
                "route": redact_url(f.route),
                "reproduction_steps": [redact_text(s) for s in f.reproduction_steps],
            }
        )
        for f in summary.findings
    ]
    redacted_records = [
        r.model_copy(
            update={
                "url": redact_url(r.url) if r.url else None,
                "detail": redact_text(r.detail),
            }
        )
        for r in summary.evidence_records
    ]
    redacted_results = [
        w.model_copy(
            update={
                "error_message": redact_text(w.error_message) if w.error_message else None,
                "action_results": [
                    a.model_copy(
                        update={
                            "url": redact_url(a.url) if a.url else None,
                            "error_message": redact_text(a.error_message)
                            if a.error_message
                            else None,
                        }
                    )
                    for a in w.action_results
                ],
                "observations": [
                    o.model_copy(
                        update={
                            "url": redact_url(o.url),
                            "message": redact_text(o.message),
                        }
                    )
                    for o in w.observations
                ],
            }
        )
        for w in summary.results
    ]
    safe_run = summary.model_copy(
        update={
            "base_url": redact_url(summary.base_url),
            "results": redacted_results,
            "findings": redacted_findings,
            "evidence_records": redacted_records,
        }
    )
    has_visual = any(art.may_contain_visible_pii for art in summary.evidence_artifacts)
    return ReportBundle(
        run=safe_run,
        performance_runs=list(performance_runs or []),
        ai_usage=list(ai_usage or []),
        has_visual_artifacts=has_visual,
    )


def write_reports(
    summary: RunSummary,
    output_dir: Path,
    formats: list[ReportFormat],
    *,
    performance_runs: list[LoadRunMetrics] | None = None,
    ai_usage: list[LLMUsageRecord] | None = None,
) -> dict[str, Path]:
    """Render and write requested offline report formats to output_dir."""
    from tracewise.reporting.html_renderer import render_html_report
    from tracewise.reporting.json_renderer import render_findings_json, render_json_report
    from tracewise.reporting.markdown_renderer import render_markdown_report

    output_dir.mkdir(parents=True, exist_ok=True)
    bundle = build_report_bundle(
        summary,
        performance_runs=performance_runs,
        ai_usage=ai_usage,
    )
    written: dict[str, Path] = {}

    if "json" in formats:
        report_json = output_dir / "report.json"
        findings_json = output_dir / "findings.json"
        report_json.write_text(render_json_report(bundle), encoding="utf-8")
        findings_json.write_text(render_findings_json(bundle), encoding="utf-8")
        written["json"] = report_json
        written["findings_json"] = findings_json

    if "markdown" in formats:
        report_md = output_dir / "report.md"
        report_md.write_text(render_markdown_report(bundle), encoding="utf-8")
        written["markdown"] = report_md

    if "html" in formats:
        report_html = output_dir / "report.html"
        report_html.write_text(render_html_report(bundle), encoding="utf-8")
        written["html"] = report_html

    return written
