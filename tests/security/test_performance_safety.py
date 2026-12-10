"""Security and boundary tests for LoadProfile validation and k6 script safety."""

import json

import pytest

from tracewise.core.errors import PerformanceError
from tracewise.performance.script_generator import generate_k6_script
from tracewise.performance.validator import parse_load_profile_text, validate_load_profile


@pytest.mark.security
@pytest.mark.unit
@pytest.mark.parametrize(
    "bad_overrides",
    [
        {"vus": 500},
        {"duration_seconds": 3600},
        {"endpoints": []},
        {"endpoints": [{"method": "GET", "path": "//evil.com/steal"}]},
        {"endpoints": [{"method": "GET", "path": "/api", "json_body": {"x": 1}}]},
    ],
)
def test_out_of_policy_load_profiles_rejected(bad_overrides: dict[str, object]) -> None:
    payload: dict[str, object] = {
        "schema_version": 1,
        "id": "PERF-BAD",
        "name": "Bad profile",
        "target_base_url": "http://127.0.0.1:8000",
        "vus": 5,
        "duration_seconds": 5,
        "endpoints": [{"method": "GET", "path": "/api/health"}],
    }
    payload.update(bad_overrides)
    with pytest.raises(PerformanceError):
        parse_load_profile_text(json.dumps(payload), suffix=".json")


@pytest.mark.security
@pytest.mark.unit
def test_metadata_target_blocked_and_js_injection_safely_escaped() -> None:
    meta_profile = parse_load_profile_text(
        json.dumps(
            {
                "schema_version": 1,
                "id": "PERF-META",
                "name": "Metadata",
                "target_base_url": "http://169.254.169.254/latest/meta-data/",
                "endpoints": [{"method": "GET", "path": "/"}],
            }
        ),
        suffix=".json",
    )
    with pytest.raises(PerformanceError, match="safety policy"):
        validate_load_profile(meta_profile, allow_private_networks=True)

    # Attempt JS breakout in endpoint path; json.dumps keeps it inside a JSON string literal.
    tricky_profile = parse_load_profile_text(
        json.dumps(
            {
                "schema_version": 1,
                "id": "PERF-ESC",
                "name": "Escaping",
                "target_base_url": "http://127.0.0.1:8000",
                "endpoints": [{"method": "GET", "path": '/api/items?q="; process.exit(1); //'}],
            }
        ),
        suffix=".json",
    )
    script = generate_k6_script(tricky_profile)
    assert '\\"; process.exit(1); //' in script
