"""SQLite repository for runs, scenarios, findings, artifacts, and retention."""

from __future__ import annotations

import json
import shutil
import sqlite3
from pathlib import Path
from typing import Any

from tracewise.core.application_model import ApplicationModel
from tracewise.core.errors import StorageError
from tracewise.core.execution import RunSummary
from tracewise.core.performance import LoadRunMetrics
from tracewise.core.scenario import FillStep, Scenario
from tracewise.evidence.redactor import REDACTED, redact_text, redact_url
from tracewise.storage.migrations import open_database


def _sanitize_summary_for_storage(summary: RunSummary) -> RunSummary:
    """Redact URLs and error text inside RunSummary before persisting to SQLite."""
    safe_results = [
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
    return summary.model_copy(
        update={
            "base_url": redact_url(summary.base_url),
            "results": safe_results,
        }
    )


def _scrub_sensitive_scenario(scenario: Scenario) -> Scenario:
    """Scrub sensitive FillStep values before persisting scenario snapshots."""
    scrubbed_steps = [
        (
            step.model_copy(update={"value": REDACTED})
            if isinstance(step, FillStep) and step.sensitive
            else step
        )
        for step in scenario.steps
    ]
    return scenario.model_copy(update={"steps": scrubbed_steps})


class RunRepository:
    """Manages local SQLite run history and workspace artifact retention."""

    def __init__(self, workspace_dir: Path) -> None:
        self.workspace_dir = workspace_dir.expanduser().resolve()
        self.db_path = self.workspace_dir / "database" / "history.sqlite"

    def _connect(self) -> sqlite3.Connection:
        return open_database(self.db_path)

    def save_application_model(self, model: ApplicationModel) -> None:
        """Persist an ApplicationModel snapshot."""
        conn = self._connect()
        try:
            with conn:
                conn.execute(
                    """
                    INSERT INTO applications (
                        base_url, base_origin, schema_version, generated_at, model_json
                    ) VALUES (?, ?, ?, ?, ?);
                    """,
                    (
                        model.base_url,
                        model.base_origin,
                        model.schema_version,
                        model.generated_at.isoformat(),
                        model.model_dump_json(),
                    ),
                )
        finally:
            conn.close()

    def save_run(
        self,
        summary: RunSummary,
        *,
        scenarios: list[Scenario] | None = None,
    ) -> None:
        """Persist a RunSummary, scenario snapshots, actions, observations, and findings."""
        summary = _sanitize_summary_for_storage(summary)
        scenario_map = {sc.id: _scrub_sensitive_scenario(sc) for sc in (scenarios or [])}
        rel_dir: str | None = None
        if summary.artifact_dir:
            art_path = Path(summary.artifact_dir).resolve()
            if art_path.is_relative_to(self.workspace_dir):
                rel_dir = art_path.relative_to(self.workspace_dir).as_posix()

        conn = self._connect()
        try:
            with conn:
                conn.execute(
                    """
                    INSERT INTO runs (
                        run_id, base_url, base_origin, status, workers_used,
                        started_at, ended_at, duration_ms, artifact_rel_dir, summary_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        summary.run_id,
                        summary.base_url,
                        summary.base_origin,
                        summary.status,
                        summary.workers_used,
                        summary.started_at.isoformat(),
                        summary.ended_at.isoformat(),
                        summary.duration_ms,
                        rel_dir,
                        summary.model_dump_json(),
                    ),
                )

                for worker in summary.results:
                    sc_obj = scenario_map.get(worker.scenario_id)
                    conn.execute(
                        """
                        INSERT INTO scenarios (
                            run_id, scenario_id, name, risk, status, duration_ms,
                            error_message, environment_error, scenario_json
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                        """,
                        (
                            summary.run_id,
                            worker.scenario_id,
                            worker.scenario_name,
                            sc_obj.risk if sc_obj else "low",
                            worker.status,
                            worker.duration_ms,
                            worker.error_message,
                            int(worker.environment_error),
                            sc_obj.model_dump_json() if sc_obj else None,
                        ),
                    )

                    for action in worker.action_results:
                        conn.execute(
                            """
                            INSERT INTO actions (
                                run_id, scenario_id, step_index, action, status,
                                duration_ms, url, locator_summary, value_redacted, error_message
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                            """,
                            (
                                summary.run_id,
                                worker.scenario_id,
                                action.step_index,
                                action.action,
                                action.status,
                                action.duration_ms,
                                action.url,
                                action.locator_summary,
                                int(action.value_redacted),
                                action.error_message,
                            ),
                        )

                    for obs in worker.observations:
                        conn.execute(
                            """
                            INSERT INTO observations (
                                run_id, scenario_id, step_index, kind, url,
                                status_code, method, message, timestamp
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                            """,
                            (
                                summary.run_id,
                                worker.scenario_id,
                                obs.step_index,
                                obs.kind,
                                obs.url,
                                obs.status_code,
                                obs.method,
                                obs.message,
                                obs.timestamp.isoformat(),
                            ),
                        )

                for art in summary.evidence_artifacts:
                    conn.execute(
                        """
                        INSERT INTO evidence_artifacts (
                            id, run_id, kind, relative_path, sha256,
                            byte_size, redacted, may_contain_visible_pii
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                        """,
                        (
                            art.id,
                            summary.run_id,
                            art.kind,
                            art.relative_path,
                            art.sha256,
                            art.byte_size,
                            int(art.redacted),
                            int(art.may_contain_visible_pii),
                        ),
                    )

                for rec in summary.evidence_records:
                    conn.execute(
                        """
                        INSERT INTO evidence_records (
                            id, run_id, scenario_id, step_index, kind, url,
                            detail, artifact_ids_json, timestamp
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                        """,
                        (
                            rec.id,
                            summary.run_id,
                            rec.scenario_id,
                            rec.step_index,
                            rec.kind,
                            rec.url,
                            rec.detail,
                            json.dumps(rec.artifact_ids),
                            rec.timestamp.isoformat(),
                        ),
                    )

                for finding in summary.findings:
                    conn.execute(
                        """
                        INSERT INTO findings (
                            run_id, finding_id, fingerprint, title, category, route,
                            status, severity, confidence, occurrence_count, finding_json
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                        """,
                        (
                            summary.run_id,
                            finding.id,
                            finding.fingerprint,
                            finding.title,
                            finding.category,
                            finding.route,
                            finding.status,
                            finding.severity,
                            finding.confidence,
                            finding.occurrence_count,
                            finding.model_dump_json(),
                        ),
                    )
        finally:
            conn.close()

    def list_runs(self, *, limit: int = 20) -> list[dict[str, Any]]:
        """List recent runs ordered newest-first."""
        if not self.db_path.exists():
            return []
        conn = self._connect()
        try:
            rows = conn.execute(
                """
                SELECT run_id, base_url, status, workers_used, started_at, duration_ms
                FROM runs
                ORDER BY started_at DESC
                LIMIT ?;
                """,
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def get_run(self, run_id: str) -> RunSummary:
        """Load a RunSummary by run_id."""
        if not self.db_path.exists():
            raise StorageError(
                f"No history database found at '{self.db_path}'.",
                hint="Run `tracewise test` first to record a run.",
            )
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT summary_json FROM runs WHERE run_id = ?;",
                (run_id,),
            ).fetchone()
            if row is None:
                raise StorageError(
                    f"Run '{run_id}' not found.",
                    hint="Run `tracewise runs list` to inspect recorded runs.",
                )
            return RunSummary.model_validate_json(row["summary_json"])
        finally:
            conn.close()

    def get_latest_run(self) -> RunSummary:
        """Load the most recent RunSummary."""
        if not self.db_path.exists():
            raise StorageError(
                f"No history database found at '{self.db_path}'.",
                hint="Run `tracewise test` first to record a run.",
            )
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT summary_json FROM runs ORDER BY started_at DESC LIMIT 1;"
            ).fetchone()
            if row is None:
                raise StorageError(
                    "No recorded runs found.",
                    hint="Run `tracewise test` first.",
                )
            return RunSummary.model_validate_json(row["summary_json"])
        finally:
            conn.close()

    def get_replay_scenarios(self, identifier: str) -> tuple[str, str, list[Scenario]]:
        """Look up saved scenarios by run_id or scenario_id for replay."""
        if not self.db_path.exists():
            raise StorageError(
                f"No history database found at '{self.db_path}'.",
                hint="Run `tracewise test` first.",
            )
        conn = self._connect()
        try:
            run_row = conn.execute(
                "SELECT run_id, base_url FROM runs WHERE run_id = ?;",
                (identifier,),
            ).fetchone()
            if run_row is not None:
                sc_rows = conn.execute(
                    "SELECT scenario_json FROM scenarios "
                    "WHERE run_id = ? AND scenario_json IS NOT NULL;",
                    (identifier,),
                ).fetchall()
                scenarios = [Scenario.model_validate_json(r["scenario_json"]) for r in sc_rows]
                if not scenarios:
                    raise StorageError(f"Run '{identifier}' has no saved scenario snapshots.")
                return str(run_row["base_url"]), str(run_row["run_id"]), scenarios

            sc_row = conn.execute(
                """
                SELECT s.run_id, r.base_url, s.scenario_json
                FROM scenarios s
                JOIN runs r ON r.run_id = s.run_id
                WHERE s.scenario_id = ? AND s.scenario_json IS NOT NULL
                ORDER BY r.started_at DESC
                LIMIT 1;
                """,
                (identifier,),
            ).fetchone()
            if sc_row is None:
                raise StorageError(
                    f"No saved run or scenario '{identifier}' found for replay.",
                    hint="Run `tracewise runs list` to check recorded IDs.",
                )
            return (
                str(sc_row["base_url"]),
                str(sc_row["run_id"]),
                [Scenario.model_validate_json(sc_row["scenario_json"])],
            )
        finally:
            conn.close()

    def prune_runs(self, *, keep: int = 20) -> list[str]:
        """Delete runs older than the newest `keep` runs and remove their artifact folders."""
        if keep < 0:
            raise StorageError("Retention count `keep` must be >= 0.")
        if not self.db_path.exists():
            return []

        conn = self._connect()
        deleted_ids: list[str] = []
        rel_dirs: list[str | None] = []
        try:
            rows = conn.execute(
                """
                SELECT run_id, artifact_rel_dir
                FROM runs
                ORDER BY started_at DESC
                LIMIT -1 OFFSET ?;
                """,
                (keep,),
            ).fetchall()
            if not rows:
                return []

            deleted_ids = [str(r["run_id"]) for r in rows]
            rel_dirs = [r["artifact_rel_dir"] for r in rows]

            with conn:
                placeholders = ",".join("?" for _ in deleted_ids)
                conn.execute(f"DELETE FROM runs WHERE run_id IN ({placeholders});", deleted_ids)
        finally:
            conn.close()

        runs_root = (self.workspace_dir / "runs").resolve()
        for rel in rel_dirs:
            if not rel:
                continue
            candidate = (self.workspace_dir / rel).resolve()
            if candidate.is_relative_to(runs_root) and candidate.is_dir():
                shutil.rmtree(candidate, ignore_errors=True)

        return deleted_ids

    def save_load_run(self, perf_run_id: str, metrics: LoadRunMetrics) -> None:
        """Persist normalized k6 LoadRunMetrics into load_runs."""
        conn = self._connect()
        try:
            with conn:
                conn.execute(
                    """
                    INSERT INTO load_runs (
                        perf_run_id, profile_id, target_origin, vus,
                        duration_seconds, thresholds_passed, started_at, metrics_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        perf_run_id,
                        metrics.profile_id,
                        metrics.target_origin,
                        metrics.vus,
                        metrics.duration_seconds,
                        int(metrics.thresholds_passed),
                        metrics.started_at.isoformat(),
                        metrics.model_dump_json(),
                    ),
                )
        finally:
            conn.close()

    def list_load_runs(self, *, limit: int = 20) -> list[LoadRunMetrics]:
        """List recent normalized k6 load runs ordered newest-first."""
        if not self.db_path.exists():
            return []
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT metrics_json FROM load_runs ORDER BY started_at DESC LIMIT ?;",
                (limit,),
            ).fetchall()
            return [LoadRunMetrics.model_validate_json(r["metrics_json"]) for r in rows]
        finally:
            conn.close()
