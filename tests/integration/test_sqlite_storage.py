"""Integration tests for SQLite schema, migrations, persistence, and pruning."""

import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from tracewise.core.errors import StorageError
from tracewise.core.execution import ActionResult, RunSummary, WorkerResult
from tracewise.core.scenario import FillStep, LocatorSpec, Scenario
from tracewise.storage.migrations import CURRENT_SCHEMA_VERSION, open_database
from tracewise.storage.repository import RunRepository


def _make_summary(run_id: str, started_at: datetime, artifact_dir: Path) -> RunSummary:
    return RunSummary(
        run_id=run_id,
        base_url="http://127.0.0.1:8000",
        base_origin="http://127.0.0.1:8000",
        started_at=started_at,
        ended_at=started_at,
        duration_ms=10,
        status="passed",
        workers_used=1,
        artifact_dir=str(artifact_dir),
        results=[
            WorkerResult(
                scenario_id="SC-1",
                scenario_name="Login",
                status="passed",
                started_at=started_at,
                ended_at=started_at,
                duration_ms=10,
                action_results=[
                    ActionResult(
                        step_index=1,
                        action="fill",
                        status="passed",
                        started_at=started_at,
                        ended_at=started_at,
                        duration_ms=5,
                        value_redacted=True,
                    )
                ],
            )
        ],
    )


@pytest.mark.integration
def test_sqlite_migrations_and_future_version_rejection(tmp_path: Path) -> None:
    db_path = tmp_path / "database" / "history.sqlite"
    conn = open_database(db_path)
    ver = conn.execute("SELECT MAX(version) FROM schema_migrations;").fetchone()[0]
    assert ver == CURRENT_SCHEMA_VERSION
    conn.close()

    # Re-opening is idempotent
    conn2 = open_database(db_path)
    conn2.close()

    # Simulate newer unsupported schema version
    raw = sqlite3.connect(str(db_path))
    raw.execute(
        "INSERT INTO schema_migrations (version, applied_at, description) VALUES (?, ?, ?);",
        (99, datetime.now(UTC).isoformat(), "Future schema"),
    )
    raw.commit()
    raw.close()

    with pytest.raises(StorageError, match="newer than supported"):
        open_database(db_path)


@pytest.mark.integration
def test_save_run_scrubs_sensitive_fill_and_prunes_old_runs(tmp_path: Path) -> None:
    ws = tmp_path / ".tracewise"
    repo = RunRepository(ws)

    sc = Scenario(
        id="SC-1",
        name="Login",
        risk="medium",
        steps=[
            FillStep(
                action="fill",
                target=LocatorSpec(label="Password"),
                value="super-secret-value",
                sensitive=True,
            )
        ],
    )

    t0 = datetime.now(UTC)
    for idx in range(3):
        run_id = f"run-{idx}"
        art_dir = ws / "runs" / run_id
        art_dir.mkdir(parents=True, exist_ok=True)
        (art_dir / "marker.txt").write_text("artifact", encoding="utf-8")
        summary = _make_summary(run_id, t0 + timedelta(seconds=idx), art_dir)
        repo.save_run(summary, scenarios=[sc])

    # Sensitive value must be scrubbed in persisted scenario snapshot
    _, _, replay_scs = repo.get_replay_scenarios("run-2")
    assert isinstance(replay_scs[0].steps[0], FillStep)
    assert replay_scs[0].steps[0].value == "[REDACTED]"

    latest = repo.get_latest_run()
    assert latest.run_id == "run-2"

    deleted = repo.prune_runs(keep=1)
    assert set(deleted) == {"run-0", "run-1"}
    assert not (ws / "runs" / "run-0").exists()
    assert not (ws / "runs" / "run-1").exists()
    assert (ws / "runs" / "run-2").exists()
    assert len(repo.list_runs()) == 1
