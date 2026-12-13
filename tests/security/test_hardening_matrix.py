"""Cross-cutting hardening tests for SSRF, redaction-to-SQLite-to-report, and XSS."""

import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import pytest

from tracewise.analysis.detectors import analyze_run
from tracewise.core.errors import TargetPolicyError, ValidationError
from tracewise.core.execution import ActionResult, RawObservationEvent, RunSummary, WorkerResult
from tracewise.core.scenario import FillStep, LocatorSpec, Scenario
from tracewise.core.target_policy import TargetScope, validate_redirect
from tracewise.evidence.store import collect_run_evidence
from tracewise.reporting.models import write_reports
from tracewise.scenarios.validator import parse_scenario_text
from tracewise.storage.repository import RunRepository


@pytest.mark.security
@pytest.mark.integration
def test_end_to_end_secret_redaction_across_evidence_sqlite_and_reports(tmp_path: Path) -> None:
    ws = tmp_path / ".tracewise"
    run_dir = ws / "runs" / "run-sec-1"
    run_dir.mkdir(parents=True)

    now = datetime.now(UTC)
    secret_pw = "UltraSecretPassword!99"
    secret_tok = "tok_live_9988776655"
    xss_str = "<script>alert('hardening')</script>"

    scenario = Scenario(
        id="SC-SEC",
        name=f"Security {xss_str}",
        risk="medium",
        steps=[
            FillStep(
                action="fill",
                target=LocatorSpec(label="Password"),
                value=secret_pw,
                sensitive=True,
            )
        ],
    )

    raw_summary = RunSummary(
        run_id="run-sec-1",
        base_url=f"http://127.0.0.1:8000/?token={secret_tok}",
        base_origin="http://127.0.0.1:8000",
        started_at=now,
        ended_at=now,
        duration_ms=25,
        status="failed",
        workers_used=1,
        artifact_dir=str(run_dir),
        results=[
            WorkerResult(
                scenario_id="SC-SEC",
                scenario_name=scenario.name,
                status="failed",
                started_at=now,
                ended_at=now,
                duration_ms=25,
                action_results=[
                    ActionResult(
                        step_index=1,
                        action="assert_text",
                        status="failed",
                        started_at=now,
                        ended_at=now,
                        duration_ms=10,
                        url=f"http://127.0.0.1:8000/login?api_key={secret_tok}",
                        error_message=f"Bearer {secret_tok} {xss_str}",
                    )
                ],
                observations=[
                    RawObservationEvent(
                        kind="http_error",
                        url=f"http://127.0.0.1:8000/api?secret={secret_pw}",
                        status_code=500,
                        message=f"password={secret_pw}",
                        step_index=1,
                    )
                ],
            )
        ],
    )

    artifacts, records = collect_run_evidence(raw_summary, run_dir=run_dir)
    enriched = raw_summary.model_copy(
        update={"evidence_artifacts": artifacts, "evidence_records": records}
    )
    findings = analyze_run(enriched)
    final_summary = enriched.model_copy(update={"findings": findings})

    repo = RunRepository(ws)
    repo.save_run(final_summary, scenarios=[scenario])
    written = write_reports(final_summary, run_dir, ["html", "json", "markdown"])

    # Verify zero secrets leaked in SQLite DB
    conn = sqlite3.connect(str(repo.db_path))
    db_dump = "\n".join(conn.iterdump())
    conn.close()
    assert secret_pw not in db_dump
    assert secret_tok not in db_dump

    # Verify zero secrets and zero unescaped XSS tags in all reports
    for path in written.values():
        text = path.read_text(encoding="utf-8")
        assert secret_pw not in text
        assert secret_tok not in text
        if path.suffix in {".html", ".md"}:
            assert "<script>alert('hardening')</script>" not in text


@pytest.mark.security
@pytest.mark.unit
def test_cgnat_and_redirect_ssrf_and_scenario_injection_matrix() -> None:
    def _cgnat_resolver(_host: str, _port: int | None) -> list[str]:
        return ["100.64.0.5"]

    with pytest.raises(TargetPolicyError):
        TargetScope.from_base_url("https://internal.example.test", resolver=_cgnat_resolver)

    def _redir_resolver(host: str, _port: int | None) -> list[str]:
        return {"localhost": ["127.0.0.1"], "meta.test": ["169.254.169.254"]}[host]

    scope = TargetScope.from_base_url("http://localhost:8000", resolver=_redir_resolver)
    with pytest.raises(TargetPolicyError):
        validate_redirect(
            "http://localhost:8000/",
            "http://meta.test/latest",
            scope,
            resolver=_redir_resolver,
        )

    bad_json = (
        '{"schema_version": 1, "id": "S1", "name": "x", '
        '"steps": [{"action": "shell", "cmd": "id"}]}'
    )
    with pytest.raises(ValidationError):
        parse_scenario_text(bad_json)
