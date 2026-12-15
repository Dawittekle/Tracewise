"""Integration tests for SQLite v2->v3 migration and AI ledger/plan persistence."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from tracewise.core.ai import CandidatePlan, LLMUsageRecord
from tracewise.storage.migrations import CURRENT_SCHEMA_VERSION, open_database
from tracewise.storage.repository import RunRepository


@pytest.mark.integration
def test_sqlite_v3_migration_and_ai_repository_methods(tmp_path: Path) -> None:
    ws_dir = tmp_path / ".tracewise"
    db_path = ws_dir / "tracewise.db"

    conn = open_database(db_path)
    try:
        ver_row = conn.execute("SELECT MAX(version) AS v FROM schema_migrations;").fetchone()
        assert int(ver_row["v"]) == CURRENT_SCHEMA_VERSION == 3
        tables = {
            r["name"]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()
        }
        assert {"runs", "load_runs", "llm_requests", "ai_plans"}.issubset(tables)
    finally:
        conn.close()

    repo = RunRepository(ws_dir)
    usage = LLMUsageRecord(
        request_id="req_001",
        plan_id="plan_001",
        provider_request_id="prov_req_xyz",
        duration_ms=420,
        provider="openai",
        model_id="gpt-5.4-mini",
        status="ok",
        attempt_count=1,
        input_tokens=1000,
        cached_input_tokens=200,
        output_tokens=300,
        estimated_cost_usd="0.0012",
        pricing_catalog_version="2026-04",
        pricing_effective_date="2026-04-01",
        cost_status="estimated",
        prompt_template_version="v1",
        payload_sha256="a" * 64,
    )
    repo.save_llm_request(usage)
    fetched_usage = repo.list_llm_requests(provider="openai")
    assert len(fetched_usage) == 1
    assert fetched_usage[0].request_id == "req_001"
    assert fetched_usage[0].estimated_cost_usd == "0.0012"

    plan = CandidatePlan(
        plan_id="plan_001",
        provider="openai",
        model_id="gpt-5.4-mini",
        prompt_template_version="v1",
        app_model_sha256="b" * 64,
        base_origin="http://127.0.0.1:8000",
        goal="Smoke checkout",
        profiles=["first_time_user"],
        usage_request_ids=["req_001"],
    )
    repo.save_ai_plan_index(plan, plan_rel_path="plans/plan_001.json")
    plans = repo.list_ai_plans()
    assert len(plans) == 1
    assert plans[0]["plan_id"] == "plan_001"
    assert plans[0]["plan_rel_path"] == "plans/plan_001.json"


@pytest.mark.integration
def test_sqlite_rejects_future_schema_version_on_v3_db(tmp_path: Path) -> None:
    db_path = tmp_path / "future.db"
    conn = sqlite3.connect(str(db_path))
    conn.execute(
        "CREATE TABLE schema_migrations "
        "(version INTEGER PRIMARY KEY, applied_at TEXT, description TEXT);"
    )
    conn.execute("INSERT INTO schema_migrations VALUES (99, '2026-01-01T00:00:00Z', 'future');")
    conn.commit()
    conn.close()

    from tracewise.core.errors import StorageError

    with pytest.raises(StorageError):
        open_database(db_path)
