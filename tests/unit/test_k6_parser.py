"""Unit tests for Grafana k6 summary JSON parser and generator metadata."""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from tracewise.core.errors import PerformanceError
from tracewise.performance.parser import build_generator_environment, parse_k6_summary
from tracewise.performance.validator import load_and_validate_profile


@pytest.mark.unit
def test_parse_k6_summary_passing_and_threshold_failure() -> None:
    profile, scope = load_and_validate_profile(Path("examples/perf-profiles/demo-smoke.yaml"))
    raw = json.loads(Path("tests/fixtures/k6_summary_sample.json").read_text(encoding="utf-8"))
    gen = build_generator_environment(k6_version="k6 v0.55.0")
    now = datetime.now(UTC)

    metrics = parse_k6_summary(
        raw,
        profile=profile,
        target_origin=scope.base_origin,
        generator=gen,
        started_at=now,
        ended_at=now,
    )
    assert metrics.total_requests == 250
    assert metrics.rps == 49.8
    assert metrics.latency_p95_ms == 9.8
    assert metrics.thresholds_passed is True
    assert "do not prove the maximum capacity" in metrics.generator.disclaimer

    # Flip threshold ok -> False
    raw["metrics"]["http_req_duration"]["thresholds"]["p(95)<500"]["ok"] = False
    failed_metrics = parse_k6_summary(
        raw,
        profile=profile,
        target_origin=scope.base_origin,
        generator=gen,
        started_at=now,
        ended_at=now,
    )
    assert failed_metrics.thresholds_passed is False


@pytest.mark.unit
def test_parse_k6_summary_rejects_malformed_json() -> None:
    profile, scope = load_and_validate_profile(Path("examples/perf-profiles/demo-smoke.yaml"))
    gen = build_generator_environment()
    now = datetime.now(UTC)
    with pytest.raises(PerformanceError, match=r"metrics\.http_reqs"):
        parse_k6_summary(
            {"metrics": {}},
            profile=profile,
            target_origin=scope.base_origin,
            generator=gen,
            started_at=now,
            ended_at=now,
        )
