"""Browser integration tests for read-only discovery and `tracewise scan`."""

import json
from pathlib import Path

import pytest
from tests.fixtures.demo_server import DemoServerHandle
from typer.testing import CliRunner

from tracewise.cli.app import app
from tracewise.core.application_model import ApplicationModel

runner = CliRunner()


@pytest.mark.browser
@pytest.mark.integration
def test_scan_demo_app_is_read_only_and_enforces_limits(
    demo_server: DemoServerHandle,
    tmp_path: Path,
) -> None:
    ws = tmp_path / ".tracewise"
    out_file = ws / "app_model.json"

    res = runner.invoke(
        app,
        [
            "scan",
            "--url",
            demo_server.base_url,
            "--workspace",
            str(ws),
            "--output",
            str(out_file),
        ],
    )
    assert res.exit_code == 0, res.stdout + res.stderr
    assert out_file.exists()

    model = ApplicationModel.model_validate_json(out_file.read_text(encoding="utf-8"))
    assert model.schema_version == 1
    paths = {r.path for r in model.routes}
    assert {"/", "/products", "/products/1", "/feedback", "/login", "/broken"}.issubset(paths)

    # Read-only guarantee: zero POST/PUT/DELETE requests sent to demo server
    mutating = [
        (m, p) for (m, p) in demo_server.state.requests if m not in {"GET", "HEAD", "OPTIONS"}
    ]
    assert mutating == []

    # /broken triggers passive fetch to /api/broken -> observed endpoint recorded
    assert any(
        ep.path == "/api/broken" and 500 in ep.status_codes for ep in model.observed_endpoints
    )

    # /redirect-external must be blocked without escaping origin
    assert any(
        w.category in {"redirect_blocked", "origin_blocked"} and "example.invalid" in w.url
        for w in model.warnings
    )


@pytest.mark.browser
@pytest.mark.integration
def test_scan_respects_max_routes(demo_server: DemoServerHandle, tmp_path: Path) -> None:
    out_file = tmp_path / "limited.json"
    res = runner.invoke(
        app,
        [
            "scan",
            "--url",
            demo_server.base_url,
            "--workspace",
            str(tmp_path / ".tracewise"),
            "--output",
            str(out_file),
            "--max-routes",
            "2",
        ],
    )
    assert res.exit_code == 0, res.stdout + res.stderr
    payload = json.loads(out_file.read_text(encoding="utf-8"))
    assert payload["stats"]["routes_visited"] == 2
