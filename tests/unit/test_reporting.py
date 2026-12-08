"""Unit tests for offline JSON, Markdown, and HTML report rendering."""

from datetime import UTC, datetime
from pathlib import Path

import pytest

from tracewise.core.evidence import EvidenceArtifact, EvidenceRecord
from tracewise.core.execution import RunSummary, WorkerResult
from tracewise.core.finding import Finding
from tracewise.reporting.models import write_reports


@pytest.mark.unit
def test_write_all_report_formats_and_redaction(tmp_path: Path) -> None:
    now = datetime.now(UTC)
    summary = RunSummary(
        run_id="run-rep-1",
        base_url="http://127.0.0.1:8000/?token=secret123",
        base_origin="http://127.0.0.1:8000",
        started_at=now,
        ended_at=now,
        duration_ms=42,
        status="failed",
        workers_used=1,
        results=[
            WorkerResult(
                scenario_id="SC-1",
                scenario_name="Broken",
                status="failed",
                started_at=now,
                ended_at=now,
                duration_ms=42,
            )
        ],
        evidence_artifacts=[
            EvidenceArtifact(
                id="art-1",
                kind="screenshot",
                relative_path="screenshots/SC-1_failure.png",
                sha256="a" * 64,
                byte_size=128,
                redacted=False,
                may_contain_visible_pii=True,
            )
        ],
        evidence_records=[
            EvidenceRecord(
                id="ev-1",
                run_id="run-rep-1",
                scenario_id="SC-1",
                kind="http_error",
                detail="Failed with Bearer leak-token",
                artifact_ids=["art-1"],
            )
        ],
        findings=[
            Finding(
                id="FND-001",
                fingerprint="b" * 64,
                title="Broken endpoint",
                category="http_5xx",
                route="/broken",
                scenario_ids=["SC-1"],
                status="confirmed",
                severity="high",
                confidence="high",
                description="Server failed with password=hunter2",
                evidence_ids=["ev-1"],
            )
        ],
    )

    out_dir = tmp_path / "out"
    written = write_reports(summary, out_dir, ["html", "json", "markdown"])
    assert set(written) == {"html", "json", "findings_json", "markdown"}

    for key, path in written.items():
        assert path.exists()
        content = path.read_text(encoding="utf-8")
        assert "secret123" not in content
        assert "hunter2" not in content
        if key != "findings_json":
            assert "Privacy Notice" in content or "may_contain_visible_pii" in content
