"""Stable fingerprinting and deduplication for deterministic findings."""

from __future__ import annotations

import hashlib
import re

from tracewise.analysis.classifier import (
    CONFIDENCE_RANK,
    SEVERITY_RANK,
    STATUS_RANK,
    validate_finding_rules,
)
from tracewise.core.finding import Finding

_UUID_RE = re.compile(
    r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b",
    re.IGNORECASE,
)
_NUMERIC_SEGMENT_RE = re.compile(r"/\d+(?=/|$)")
_PORT_RE = re.compile(r":\d{2,5}(?=/|$)")
_WHITESPACE_RE = re.compile(r"\s+")


def normalize_route(route: str) -> str:
    """Normalize dynamic IDs and ports in routes for stable grouping."""
    cleaned = _PORT_RE.sub("", route.strip())
    cleaned = _NUMERIC_SEGMENT_RE.sub("/{id}", cleaned)
    cleaned = _UUID_RE.sub("{uuid}", cleaned)
    return cleaned or "/"


def normalize_signature(text: str) -> str:
    """Normalize volatile IDs and whitespace in error signatures."""
    cleaned = _UUID_RE.sub("{uuid}", text.strip())
    cleaned = _NUMERIC_SEGMENT_RE.sub("/{id}", cleaned)
    cleaned = _WHITESPACE_RE.sub(" ", cleaned)
    return cleaned[:240]


def compute_fingerprint(category: str, route: str, signature: str) -> str:
    """Compute a deterministic SHA-256 fingerprint for deduplication."""
    material = f"{category}|{normalize_route(route)}|{normalize_signature(signature)}"
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def _merge_unique(first: list[str], second: list[str]) -> list[str]:
    seen = set(first)
    merged = list(first)
    for item in second:
        if item not in seen:
            seen.add(item)
            merged.append(item)
    return merged


def deduplicate_findings(findings: list[Finding]) -> list[Finding]:
    """Group findings with identical fingerprints, preserving counts and evidence."""
    grouped: dict[str, Finding] = {}

    for finding in findings:
        validate_finding_rules(finding)
        existing = grouped.get(finding.fingerprint)
        if existing is None:
            grouped[finding.fingerprint] = finding
            continue

        status = (
            finding.status
            if STATUS_RANK[finding.status] > STATUS_RANK[existing.status]
            else existing.status
        )
        severity = (
            finding.severity
            if SEVERITY_RANK[finding.severity] > SEVERITY_RANK[existing.severity]
            else existing.severity
        )
        confidence = (
            finding.confidence
            if CONFIDENCE_RANK[finding.confidence] > CONFIDENCE_RANK[existing.confidence]
            else existing.confidence
        )

        grouped[finding.fingerprint] = existing.model_copy(
            update={
                "status": status,
                "severity": severity,
                "confidence": confidence,
                "scenario_ids": _merge_unique(existing.scenario_ids, finding.scenario_ids),
                "evidence_ids": _merge_unique(existing.evidence_ids, finding.evidence_ids),
                "occurrence_count": existing.occurrence_count + finding.occurrence_count,
            }
        )

    ordered = sorted(
        grouped.values(),
        key=lambda f: (
            -SEVERITY_RANK[f.severity],
            -STATUS_RANK[f.status],
            -CONFIDENCE_RANK[f.confidence],
            f.category,
            f.route,
        ),
    )
    return [f.model_copy(update={"id": f"FND-{idx:03d}"}) for idx, f in enumerate(ordered, start=1)]
