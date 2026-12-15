"""Versioned SQLite schema setup and migrations."""

from __future__ import annotations

import contextlib
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from tracewise.core.errors import StorageError

CURRENT_SCHEMA_VERSION = 3

_SCHEMA_V1_SQL = """
CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    base_url TEXT NOT NULL,
    base_origin TEXT NOT NULL,
    schema_version INTEGER NOT NULL,
    generated_at TEXT NOT NULL,
    model_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY,
    base_url TEXT NOT NULL,
    base_origin TEXT NOT NULL,
    status TEXT NOT NULL,
    workers_used INTEGER NOT NULL,
    started_at TEXT NOT NULL,
    ended_at TEXT NOT NULL,
    duration_ms INTEGER NOT NULL,
    artifact_rel_dir TEXT,
    summary_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS scenarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL REFERENCES runs(run_id) ON DELETE CASCADE,
    scenario_id TEXT NOT NULL,
    name TEXT NOT NULL,
    risk TEXT NOT NULL,
    status TEXT NOT NULL,
    duration_ms INTEGER NOT NULL,
    error_message TEXT,
    environment_error INTEGER NOT NULL DEFAULT 0,
    scenario_json TEXT
);

CREATE TABLE IF NOT EXISTS actions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL REFERENCES runs(run_id) ON DELETE CASCADE,
    scenario_id TEXT NOT NULL,
    step_index INTEGER NOT NULL,
    action TEXT NOT NULL,
    status TEXT NOT NULL,
    duration_ms INTEGER NOT NULL,
    url TEXT,
    locator_summary TEXT,
    value_redacted INTEGER NOT NULL DEFAULT 0,
    error_message TEXT
);

CREATE TABLE IF NOT EXISTS observations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL REFERENCES runs(run_id) ON DELETE CASCADE,
    scenario_id TEXT NOT NULL,
    step_index INTEGER,
    kind TEXT NOT NULL,
    url TEXT NOT NULL,
    status_code INTEGER,
    method TEXT,
    message TEXT NOT NULL,
    timestamp TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS evidence_artifacts (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES runs(run_id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    relative_path TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    byte_size INTEGER NOT NULL,
    redacted INTEGER NOT NULL,
    may_contain_visible_pii INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS evidence_records (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES runs(run_id) ON DELETE CASCADE,
    scenario_id TEXT NOT NULL,
    step_index INTEGER,
    kind TEXT NOT NULL,
    url TEXT,
    detail TEXT NOT NULL,
    artifact_ids_json TEXT NOT NULL,
    timestamp TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS findings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL REFERENCES runs(run_id) ON DELETE CASCADE,
    finding_id TEXT NOT NULL,
    fingerprint TEXT NOT NULL,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    route TEXT NOT NULL,
    status TEXT NOT NULL,
    severity TEXT NOT NULL,
    confidence TEXT NOT NULL,
    occurrence_count INTEGER NOT NULL,
    finding_json TEXT NOT NULL
);
"""


_SCHEMA_V2_SQL = """
CREATE TABLE IF NOT EXISTS load_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    perf_run_id TEXT NOT NULL UNIQUE,
    profile_id TEXT NOT NULL,
    target_origin TEXT NOT NULL,
    vus INTEGER NOT NULL,
    duration_seconds INTEGER NOT NULL,
    thresholds_passed INTEGER NOT NULL,
    started_at TEXT NOT NULL,
    metrics_json TEXT NOT NULL
);
"""

_SCHEMA_V3_SQL = """
CREATE TABLE IF NOT EXISTS llm_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id TEXT NOT NULL UNIQUE,
    plan_id TEXT,
    provider_request_id TEXT,
    started_at TEXT NOT NULL,
    duration_ms INTEGER NOT NULL,
    task_type TEXT NOT NULL,
    provider TEXT NOT NULL,
    model_id TEXT NOT NULL,
    status TEXT NOT NULL,
    attempt_count INTEGER NOT NULL,
    error_code TEXT,
    input_tokens INTEGER,
    cached_input_tokens INTEGER,
    cache_write_tokens INTEGER,
    output_tokens INTEGER,
    reasoning_tokens INTEGER,
    tool_tokens INTEGER,
    provider_total_tokens INTEGER,
    estimated_cost_usd TEXT,
    currency TEXT NOT NULL,
    pricing_catalog_version TEXT,
    pricing_effective_date TEXT,
    cost_status TEXT NOT NULL,
    prompt_template_version TEXT NOT NULL,
    payload_sha256 TEXT NOT NULL,
    plan_schema_version INTEGER NOT NULL,
    record_json TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_llm_requests_started_at ON llm_requests (started_at DESC);
CREATE INDEX IF NOT EXISTS idx_llm_requests_provider ON llm_requests (provider);
CREATE INDEX IF NOT EXISTS idx_llm_requests_plan_id ON llm_requests (plan_id);

CREATE TABLE IF NOT EXISTS ai_plans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_id TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL,
    provider TEXT NOT NULL,
    model_id TEXT NOT NULL,
    base_origin TEXT NOT NULL,
    app_model_sha256 TEXT NOT NULL,
    scenario_count INTEGER NOT NULL,
    rejected_count INTEGER NOT NULL,
    plan_rel_path TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_ai_plans_created_at ON ai_plans (created_at DESC);
"""


def open_database(db_path: Path) -> sqlite3.Connection:
    """Open SQLite connection, verify schema version, and apply migrations."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        conn = sqlite3.connect(str(db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        with contextlib.suppress(sqlite3.OperationalError):
            conn.execute("PRAGMA journal_mode = WAL;")

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version INTEGER PRIMARY KEY,
                applied_at TEXT NOT NULL,
                description TEXT NOT NULL
            );
            """
        )
        row = conn.execute("SELECT MAX(version) AS max_ver FROM schema_migrations;").fetchone()
        current_ver = int(row["max_ver"]) if row and row["max_ver"] is not None else 0

        if current_ver > CURRENT_SCHEMA_VERSION:
            conn.close()
            raise StorageError(
                f"Database '{db_path}' uses schema version {current_ver}, "
                f"which is newer than supported version {CURRENT_SCHEMA_VERSION}.",
                hint="Upgrade Tracewise to a compatible version before reading this database.",
            )

        if current_ver < 1:
            with conn:
                conn.executescript(_SCHEMA_V1_SQL)
                conn.execute(
                    "INSERT INTO schema_migrations (version, applied_at, description) "
                    "VALUES (?, ?, ?);",
                    (1, datetime.now(UTC).isoformat(), "Initial Tracewise v1 schema"),
                )

        if current_ver < 2:
            with conn:
                conn.executescript(_SCHEMA_V2_SQL)
                conn.execute(
                    "INSERT INTO schema_migrations (version, applied_at, description) "
                    "VALUES (?, ?, ?);",
                    (2, datetime.now(UTC).isoformat(), "Add load_runs table for k6 metrics"),
                )

        if current_ver < 3:
            with conn:
                conn.executescript(_SCHEMA_V3_SQL)
                conn.execute(
                    "INSERT INTO schema_migrations (version, applied_at, description) "
                    "VALUES (?, ?, ?);",
                    (
                        3,
                        datetime.now(UTC).isoformat(),
                        "Add llm_requests and ai_plans tables for AI planning and usage ledger",
                    ),
                )

        return conn
    except StorageError:
        raise
    except sqlite3.Error as exc:
        raise StorageError(f"SQLite initialization failed at '{db_path}': {exc}") from exc
