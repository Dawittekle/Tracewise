"""Unit tests for fingerprint normalization and finding deduplication."""

import pytest

from tracewise.analysis.deduplicator import compute_fingerprint, deduplicate_findings
from tracewise.core.finding import Finding


@pytest.mark.unit
def test_deduplicator_merges_identical_fingerprints_and_preserves_evidence() -> None:
    fp = compute_fingerprint("http_5xx", "/api/items/42", "GET 500")
    fp_same = compute_fingerprint("http_5xx", "/api/items/99", "GET 500")
    assert fp == fp_same

    f1 = Finding(
        id="FND-TMP",
        fingerprint=fp,
        title="Server error HTTP 500",
        category="http_5xx",
        route="/api/items/42",
        scenario_ids=["SC-1"],
        status="confirmed",
        severity="high",
        confidence="high",
        description="500 error",
        evidence_ids=["ev-1"],
    )
    f2 = Finding(
        id="FND-TMP",
        fingerprint=fp_same,
        title="Server error HTTP 500",
        category="http_5xx",
        route="/api/items/99",
        scenario_ids=["SC-2"],
        status="confirmed",
        severity="high",
        confidence="high",
        description="500 error",
        evidence_ids=["ev-2"],
    )

    merged = deduplicate_findings([f1, f2])
    assert len(merged) == 1
    assert merged[0].id == "FND-001"
    assert merged[0].occurrence_count == 2
    assert merged[0].scenario_ids == ["SC-1", "SC-2"]
    assert merged[0].evidence_ids == ["ev-1", "ev-2"]
