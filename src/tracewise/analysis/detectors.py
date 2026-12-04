"""Deterministic failure and runtime-observation detectors."""

from __future__ import annotations

import re
from urllib.parse import urlparse

from tracewise.analysis.deduplicator import compute_fingerprint, deduplicate_findings
from tracewise.core.evidence import EvidenceRecord
from tracewise.core.execution import RunSummary, WorkerResult
from tracewise.core.finding import Finding, FindingConfidence, FindingSeverity, FindingStatus
from tracewise.evidence.redactor import redact_text, redact_url

DEFAULT_CONSOLE_IGNORE = (r"favicon\.ico",)


def _route_from_url(url: str | None) -> str:
    if not url:
        return "/"
    parsed = urlparse(url)
    return parsed.path or "/"


def _repro_steps(worker: WorkerResult) -> list[str]:
    steps: list[str] = []
    for act in worker.action_results:
        target_info = act.locator_summary or (redact_url(act.url) if act.url else "")
        steps.append(f"{act.step_index}. {act.action} ({target_info}) -> {act.status}")
    return steps


def _matching_evidence_ids(
    records: list[EvidenceRecord],
    *,
    scenario_id: str,
    step_index: int | None,
    kind: str,
) -> list[str]:
    exact = [
        r.id
        for r in records
        if r.scenario_id == scenario_id and r.kind == kind and r.step_index == step_index
    ]
    if exact:
        return exact
    return [r.id for r in records if r.scenario_id == scenario_id and r.kind == kind]


def _make_finding(
    *,
    category: str,
    title: str,
    route: str,
    signature: str,
    scenario_id: str,
    status: FindingStatus,
    severity: FindingSeverity,
    confidence: FindingConfidence,
    description: str,
    repro_steps: list[str],
    evidence_ids: list[str],
    environment: dict[str, str],
    suggested_next_action: str,
) -> Finding:
    # Confirmed findings require >= 1 evidence_id; downgrade safely if none was captured.
    effective_status: FindingStatus = status
    if effective_status == "confirmed" and not evidence_ids:
        effective_status = "suspected"

    return Finding(
        id="FND-TMP",
        fingerprint=compute_fingerprint(category, route, signature),
        title=redact_text(title),
        category=category,
        route=redact_url(route),
        scenario_ids=[scenario_id],
        status=effective_status,
        severity=severity,
        confidence=confidence,
        description=redact_text(description),
        reproduction_steps=[redact_text(s) for s in repro_steps],
        evidence_ids=evidence_ids,
        occurrence_count=1,
        environment=environment,
        suggested_next_action=suggested_next_action,
    )


def analyze_run(
    summary: RunSummary,
    *,
    console_ignore_patterns: list[str] | None = None,
) -> list[Finding]:
    """Convert RunSummary outcomes and EvidenceRecords into deduplicated Findings."""
    ignore_res = [
        re.compile(pat, re.IGNORECASE)
        for pat in (
            console_ignore_patterns
            if console_ignore_patterns is not None
            else DEFAULT_CONSOLE_IGNORE
        )
    ]
    env_meta = {"base_origin": summary.base_origin}
    raw_findings: list[Finding] = []

    for worker in summary.results:
        repro = _repro_steps(worker)

        if worker.environment_error:
            route = _route_from_url(
                worker.action_results[-1].url if worker.action_results else summary.base_url
            )
            ev_ids = _matching_evidence_ids(
                summary.evidence_records,
                scenario_id=worker.scenario_id,
                step_index=worker.action_results[-1].step_index if worker.action_results else None,
                kind="action_error",
            )
            raw_findings.append(
                _make_finding(
                    category="environment_error",
                    title="Target application unreachable",
                    route=route,
                    signature=worker.error_message or "target_unreachable",
                    scenario_id=worker.scenario_id,
                    status="suspected",
                    severity="informational",
                    confidence="high",
                    description=worker.error_message or "Target server refused connection.",
                    repro_steps=repro,
                    evidence_ids=ev_ids,
                    environment=env_meta,
                    suggested_next_action="Verify the target web server is running and reachable.",
                )
            )
            continue

        if worker.status == "timed_out":
            route = _route_from_url(
                worker.action_results[-1].url if worker.action_results else summary.base_url
            )
            ev_ids = [r.id for r in summary.evidence_records if r.scenario_id == worker.scenario_id]
            raw_findings.append(
                _make_finding(
                    category="timeout",
                    title=f"Scenario '{worker.scenario_id}' timed out",
                    route=route,
                    signature=worker.error_message or "scenario_timeout",
                    scenario_id=worker.scenario_id,
                    status="suspected",
                    severity="medium",
                    confidence="medium",
                    description=worker.error_message or "Scenario exceeded configured timeout.",
                    repro_steps=repro,
                    evidence_ids=ev_ids,
                    environment=env_meta,
                    suggested_next_action=(
                        "Inspect slow endpoints or increase execution.scenario_timeout_seconds."
                    ),
                )
            )

        for action in worker.action_results:
            if action.status == "failed":
                route = _route_from_url(action.url)
                ev_ids = _matching_evidence_ids(
                    summary.evidence_records,
                    scenario_id=worker.scenario_id,
                    step_index=action.step_index,
                    kind="action_failed",
                )
                raw_findings.append(
                    _make_finding(
                        category="assertion_failure",
                        title=f"Assertion failed at {route} ({action.action})",
                        route=route,
                        signature=action.error_message or action.action,
                        scenario_id=worker.scenario_id,
                        status="confirmed",
                        severity="high",
                        confidence="high",
                        description=action.error_message or f"Step {action.step_index} failed.",
                        repro_steps=repro,
                        evidence_ids=ev_ids,
                        environment=env_meta,
                        suggested_next_action=(
                            "Review failure screenshot/trace and verify expected UI state."
                        ),
                    )
                )
            elif action.status == "error":
                route = _route_from_url(action.url)
                ev_ids = _matching_evidence_ids(
                    summary.evidence_records,
                    scenario_id=worker.scenario_id,
                    step_index=action.step_index,
                    kind="action_error",
                )
                raw_findings.append(
                    _make_finding(
                        category="execution_error",
                        title=f"Action error at {route} ({action.action})",
                        route=route,
                        signature=action.error_message or action.action,
                        scenario_id=worker.scenario_id,
                        status="suspected",
                        severity="medium",
                        confidence="medium",
                        description=action.error_message or f"Action {action.action} errored.",
                        repro_steps=repro,
                        evidence_ids=ev_ids,
                        environment=env_meta,
                        suggested_next_action=(
                            "Check locator stability, page readiness, or target policy logs."
                        ),
                    )
                )

        for obs in worker.observations:
            route = _route_from_url(obs.url)
            ev_ids = _matching_evidence_ids(
                summary.evidence_records,
                scenario_id=worker.scenario_id,
                step_index=obs.step_index,
                kind=obs.kind,
            )

            if obs.kind == "pageerror":
                raw_findings.append(
                    _make_finding(
                        category="pageerror",
                        title=f"Unhandled JavaScript error on {route}",
                        route=route,
                        signature=obs.message,
                        scenario_id=worker.scenario_id,
                        status="confirmed",
                        severity="high",
                        confidence="high",
                        description=obs.message,
                        repro_steps=repro,
                        evidence_ids=ev_ids,
                        environment=env_meta,
                        suggested_next_action=(
                            "Inspect browser console/trace and fix the uncaught exception."
                        ),
                    )
                )
            elif obs.kind == "http_error" and obs.status_code is not None:
                if obs.status_code >= 500:
                    raw_findings.append(
                        _make_finding(
                            category="http_5xx",
                            title=f"Server error HTTP {obs.status_code} on {route}",
                            route=route,
                            signature=f"{obs.method or 'GET'} {obs.status_code}",
                            scenario_id=worker.scenario_id,
                            status="confirmed",
                            severity="high",
                            confidence="high",
                            description=obs.message,
                            repro_steps=repro,
                            evidence_ids=ev_ids,
                            environment=env_meta,
                            suggested_next_action="Inspect server logs for the 5xx endpoint.",
                        )
                    )
                else:
                    raw_findings.append(
                        _make_finding(
                            category="http_4xx",
                            title=f"Client/HTTP {obs.status_code} response on {route}",
                            route=route,
                            signature=f"{obs.method or 'GET'} {obs.status_code}",
                            scenario_id=worker.scenario_id,
                            status="suspected",
                            severity="medium",
                            confidence="medium",
                            description=obs.message,
                            repro_steps=repro,
                            evidence_ids=ev_ids,
                            environment=env_meta,
                            suggested_next_action="Verify whether the 4xx response was expected.",
                        )
                    )
            elif obs.kind == "console_error":
                if any(rx.search(obs.message) for rx in ignore_res):
                    continue
                raw_findings.append(
                    _make_finding(
                        category="console_error",
                        title=f"Browser console error on {route}",
                        route=route,
                        signature=obs.message,
                        scenario_id=worker.scenario_id,
                        status="suspected",
                        severity="low",
                        confidence="medium",
                        description=obs.message,
                        repro_steps=repro,
                        evidence_ids=ev_ids,
                        environment=env_meta,
                        suggested_next_action="Review the console error in the Playwright trace.",
                    )
                )
            elif obs.kind == "policy_blocked":
                raw_findings.append(
                    _make_finding(
                        category="policy_blocked",
                        title=f"Disallowed navigation/redirect blocked at {route}",
                        route=route,
                        signature=obs.message,
                        scenario_id=worker.scenario_id,
                        status="confirmed",
                        severity="medium",
                        confidence="high",
                        description=obs.message,
                        repro_steps=repro,
                        evidence_ids=ev_ids,
                        environment=env_meta,
                        suggested_next_action=(
                            "Confirm whether the external/disallowed target was intentional."
                        ),
                    )
                )

    return deduplicate_findings(raw_findings)
