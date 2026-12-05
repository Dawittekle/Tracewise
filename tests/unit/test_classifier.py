"""Unit tests for Finding model and classification rule invariants."""

import pytest
from pydantic import ValidationError as PydanticValidationError

from tracewise.analysis.classifier import validate_finding_rules
from tracewise.core.errors import ValidationError
from tracewise.core.finding import Finding


@pytest.mark.unit
def test_confirmed_finding_requires_evidence_ids() -> None:
    with pytest.raises(PydanticValidationError):
        Finding(
            id="FND-1",
            fingerprint="a" * 64,
            title="No evidence",
            category="pageerror",
            route="/",
            status="confirmed",
            severity="high",
            confidence="high",
            description="Missing evidence",
            evidence_ids=[],
        )


@pytest.mark.unit
def test_classifier_enforces_critical_and_env_invariants() -> None:
    bad_critical = Finding(
        id="FND-2",
        fingerprint="b" * 64,
        title="Suspected critical",
        category="console_error",
        route="/",
        status="suspected",
        severity="critical",
        confidence="low",
        description="Cannot be critical if suspected",
        evidence_ids=["ev-1"],
    )
    with pytest.raises(ValidationError):
        validate_finding_rules(bad_critical)

    bad_env = Finding(
        id="FND-3",
        fingerprint="c" * 64,
        title="Env high",
        category="environment_error",
        route="/",
        status="suspected",
        severity="high",
        confidence="high",
        description="Env error must stay informational/low",
        evidence_ids=["ev-1"],
    )
    with pytest.raises(ValidationError):
        validate_finding_rules(bad_env)
