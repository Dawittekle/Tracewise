"""Unit tests for LoadProfile schema, k6 script generation, and dry-run preview."""

from pathlib import Path

import pytest

from tracewise.performance.preview import format_dry_run_preview
from tracewise.performance.script_generator import generate_k6_script
from tracewise.performance.validator import load_and_validate_profile


@pytest.mark.unit
def test_demo_smoke_profile_loads_generates_k6_and_previews() -> None:
    profile, scope = load_and_validate_profile(Path("examples/perf-profiles/demo-smoke.yaml"))
    assert profile.id == "PERF-DEMO-SMOKE"
    assert profile.vus == 5
    assert profile.duration_seconds == 5

    script = generate_k6_script(profile)
    assert "http.request(ep.method, url, body, params)" in script
    assert '"/api/health"' in script
    assert '"/api/items"' in script

    preview = format_dry_run_preview(profile, scope)
    assert "PERF-DEMO-SMOKE" in preview
    assert "GET /api/health" in preview
    assert "5 VUs for 5s" in preview
