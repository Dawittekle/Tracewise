"""Grafana k6 --summary-export JSON parser and generator-environment metadata."""

from __future__ import annotations

import os
import platform
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from tracewise.core.errors import PerformanceError
from tracewise.core.performance import GeneratorEnvironment, LoadProfile, LoadRunMetrics


def build_generator_environment(*, k6_version: str | None = None) -> GeneratorEnvironment:
    """Capture local load-generator machine/container metadata."""
    runtime_mode = "docker" if Path("/.dockerenv").exists() else "native"
    return GeneratorEnvironment(
        os=f"{platform.system()} {platform.release()}",
        python_version=f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        cpu_count=os.cpu_count() or 1,
        runtime_mode=runtime_mode,
        k6_version=k6_version,
    )


def _metric_values(metrics: dict[str, Any], name: str) -> dict[str, Any]:
    raw = metrics.get(name)
    if not isinstance(raw, dict):
        return {}
    values = raw.get("values")
    return values if isinstance(values, dict) else {}


def _check_thresholds_passed(metrics: dict[str, Any]) -> bool:
    for metric_data in metrics.values():
        if not isinstance(metric_data, dict):
            continue
        thresholds = metric_data.get("thresholds")
        if not isinstance(thresholds, dict):
            continue
        for rule in thresholds.values():
            if isinstance(rule, dict) and rule.get("ok") is False:
                return False
    return True


def parse_k6_summary(
    summary_data: dict[str, Any],
    *,
    profile: LoadProfile,
    target_origin: str,
    generator: GeneratorEnvironment,
    started_at: datetime,
    ended_at: datetime,
) -> LoadRunMetrics:
    """Normalize k6 --summary-export JSON into LoadRunMetrics."""
    metrics = summary_data.get("metrics")
    if not isinstance(metrics, dict) or "http_reqs" not in metrics:
        raise PerformanceError(
            "Invalid k6 summary JSON: missing 'metrics.http_reqs'.",
            hint="Ensure k6 ran with --summary-export.",
        )

    http_reqs = _metric_values(metrics, "http_reqs")
    http_failed = _metric_values(metrics, "http_req_failed")
    duration = _metric_values(metrics, "http_req_duration")
    data_sent = _metric_values(metrics, "data_sent")
    data_recv = _metric_values(metrics, "data_received")
    checks = _metric_values(metrics, "checks")
    dropped = _metric_values(metrics, "dropped_iterations")

    total_reqs = int(http_reqs.get("count", 0))
    rps = float(http_reqs.get("rate", 0.0))

    # k6 http_req_failed exposes `passes` (failed requests) and `value` (rate 0..1)
    failed_reqs = int(http_failed.get("passes", 0))
    error_rate = float(http_failed.get("value", 0.0))
    if total_reqs > 0 and failed_reqs == 0 and error_rate > 0.0:
        failed_reqs = round(total_reqs * error_rate)

    return LoadRunMetrics(
        profile_id=profile.id,
        target_origin=target_origin,
        vus=profile.vus,
        duration_seconds=profile.duration_seconds,
        total_requests=total_reqs,
        failed_requests=failed_reqs,
        error_rate=min(max(error_rate, 0.0), 1.0),
        rps=max(rps, 0.0),
        latency_avg_ms=float(duration.get("avg", 0.0)),
        latency_p90_ms=float(duration.get("p(90)", 0.0)),
        latency_p95_ms=float(duration.get("p(95)", 0.0)),
        latency_max_ms=float(duration.get("max", 0.0)),
        data_sent_bytes=int(data_sent.get("count", 0)),
        data_received_bytes=int(data_recv.get("count", 0)),
        checks_passed=int(checks.get("passes", 0)),
        checks_failed=int(checks.get("fails", 0)),
        thresholds_passed=_check_thresholds_passed(metrics),
        dropped_iterations=int(dropped.get("count", 0)),
        generator=generator,
        started_at=started_at,
        ended_at=ended_at,
    )
