"""Documented, deterministic severity, status, and confidence rules."""

from tracewise.core.errors import ValidationError
from tracewise.core.finding import Finding, FindingConfidence, FindingSeverity, FindingStatus

SEVERITY_RANK: dict[FindingSeverity, int] = {
    "critical": 5,
    "high": 4,
    "medium": 3,
    "low": 2,
    "informational": 1,
}

STATUS_RANK: dict[FindingStatus, int] = {
    "confirmed": 3,
    "suspected": 2,
    "recommendation": 1,
}

CONFIDENCE_RANK: dict[FindingConfidence, int] = {
    "high": 3,
    "medium": 2,
    "low": 1,
}


def validate_finding_rules(finding: Finding) -> Finding:
    """Enforce deterministic severity and evidence invariants on a Finding."""
    if finding.status == "confirmed" and not finding.evidence_ids:
        raise ValidationError(
            f"Finding '{finding.id}' cannot be 'confirmed' without supporting evidence_ids."
        )
    if finding.severity == "critical" and finding.status != "confirmed":
        raise ValidationError(
            f"Finding '{finding.id}' cannot be 'critical' unless status is 'confirmed'."
        )
    if finding.category == "environment_error" and finding.severity not in {"informational", "low"}:
        raise ValidationError(
            f"Environment error '{finding.id}' must not be classified as high/critical app defect."
        )
    return finding
