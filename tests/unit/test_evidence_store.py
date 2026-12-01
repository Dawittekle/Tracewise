"""Unit tests for EvidenceArtifact SHA-256 registration and run evidence collection."""

import hashlib
from datetime import UTC, datetime
from pathlib import Path

import pytest

from tracewise.core.errors import StorageError
from tracewise.core.execution import ActionResult, RawObservationEvent, RunSummary, WorkerResult
from tracewise.evidence.store import collect_run_evidence, register_artifact


@pytest.mark.unit
def test_register_artifact_hashes_and_blocks_traversal(tmp_path: Path) -> None:
    run_dir = tmp_path / "run-1"
    shots = run_dir / "screenshots"
    shots.mkdir(parents=True)
    shot_file = shots / "SC-001_fail.png"
    shot_file.write_bytes(b"fake-png-bytes")

    art = register_artifact(shot_file, run_dir=run_dir, kind="screenshot")
    assert art.relative_path == "screenshots/SC-001_fail.png"
    assert art.sha256 == hashlib.sha256(b"fake-png-bytes").hexdigest()
    assert art.byte_size == len(b"fake-png-bytes")
    assert art.may_contain_visible_pii is True

    outside = tmp_path / "secret.txt"
    outside.write_text("nope", encoding="utf-8")
    with pytest.raises(StorageError, match="escapes run directory"):
        register_artifact(outside, run_dir=run_dir, kind="http_log")


@pytest.mark.unit
def test_collect_run_evidence_redacts_urls_and_errors(tmp_path: Path) -> None:
    run_dir = tmp_path / "run-2"
    (run_dir / "traces").mkdir(parents=True)
    trace_file = run_dir / "traces" / "SC-1.zip"
    trace_file.write_bytes(b"zipbytes")

    now = datetime.now(UTC)
    summary = RunSummary(
        run_id="run-2",
        base_url="http://127.0.0.1:8000",
        base_origin="http://127.0.0.1:8000",
        started_at=now,
        ended_at=now,
        duration_ms=25,
        status="failed",
        workers_used=1,
        results=[
            WorkerResult(
                scenario_id="SC-1",
                scenario_name="Test",
                status="failed",
                started_at=now,
                ended_at=now,
                duration_ms=25,
                trace_path=str(trace_file),
                action_results=[
                    ActionResult(
                        step_index=1,
                        action="assert_text",
                        status="failed",
                        started_at=now,
                        ended_at=now,
                        duration_ms=10,
                        url="http://127.0.0.1:8000/auth?token=leak123",
                        error_message="Failed with Bearer secret-bearer",
                    )
                ],
                observations=[
                    RawObservationEvent(
                        kind="http_error",
                        url="http://127.0.0.1:8000/api?api_key=k123",
                        status_code=500,
                        message="HTTP 500",
                    )
                ],
            )
        ],
    )

    artifacts, records = collect_run_evidence(summary, run_dir=run_dir)
    assert len(artifacts) == 1
    assert artifacts[0].kind == "trace"
    assert len(records) == 2
    serialized = "".join(r.model_dump_json() for r in records)
    assert "leak123" not in serialized
    assert "secret-bearer" not in serialized
    assert "k123" not in serialized
    assert records[0].artifact_ids == [artifacts[0].id]
