"""Integration tests for `tracewise ai usage` CLI and optional AI report section."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from typer.testing import CliRunner

from tracewise.cli.app import app
from tracewise.core.ai import LLMUsageRecord
from tracewise.core.execution import RunSummary
from tracewise.reporting.models import write_reports
from tracewise.storage.repository import RunRepository

runner = CliRunner()


@pytest.mark.integration
def test_ai_usage_cli_and_optional_report_section(tmp_path: Path) -> None:
    ws_dir = tmp_path / ".tracewise"
    repo = RunRepository(ws_dir)

    rec_priced = LLMUsageRecord(
        request_id="llm_priced_1",
        provider="openai",
        model_id="gpt-5.4-mini",
        duration_ms=250,
        status="ok",
        attempt_count=1,
        input_tokens=2000,
        output_tokens=500,
        estimated_cost_usd="0.001600",
        pricing_catalog_version="2026-12-14",
        pricing_effective_date="2026-12-01",
        cost_status="estimated",
        prompt_template_version="2026-12-v1",
        payload_sha256="a" * 64,
    )
    rec_unpriced = LLMUsageRecord(
        request_id="llm_unpriced_2",
        provider="gemini",
        model_id="custom-unlisted",
        duration_ms=300,
        status="timeout_ambiguous",
        attempt_count=1,
        estimated_cost_usd=None,
        cost_status="unavailable",
        prompt_template_version="2026-12-v1",
        payload_sha256="b" * 64,
    )
    repo.save_llm_request(rec_priced)
    repo.save_llm_request(rec_unpriced)

    res_json = runner.invoke(app, ["ai", "usage", "--workspace", str(ws_dir), "--json"])
    assert res_json.exit_code == 0, res_json.stdout
    data = json.loads(res_json.stdout)
    assert data["request_count"] == 2
    assert data["unpriced_count"] == 1
    assert data["estimated_total_usd"] == "0.001600"
    assert "not a provider invoice" in data["disclaimer"]

    res_txt = runner.invoke(app, ["ai", "usage", "--workspace", str(ws_dir)])
    assert res_txt.exit_code == 0, res_txt.stdout
    assert "cost unavailable" in res_txt.stdout

    summary = RunSummary(
        run_id="run_ai_report_1",
        status="passed",
        base_url="http://127.0.0.1:8000",
        base_origin="http://127.0.0.1:8000",
        started_at=datetime.now(UTC),
        ended_at=datetime.now(UTC),
        duration_ms=50,
        workers_used=1,
    )
    out_dir = tmp_path / "reports"
    written = write_reports(
        summary,
        out_dir,
        ["html", "markdown", "json"],
        ai_usage=[rec_priced, rec_unpriced],
    )
    html_text = written["html"].read_text(encoding="utf-8")
    md_text = written["markdown"].read_text(encoding="utf-8")
    assert "AI Planning Usage (BYOK)" in html_text
    assert "cost unavailable" in html_text
    assert "AI Planning Usage (BYOK)" in md_text
    assert "cost unavailable" in md_text
