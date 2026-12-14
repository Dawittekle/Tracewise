"""Unit tests for ApplicationModel -> SanitizedAppModel data minimization."""

from __future__ import annotations

import pytest

from tracewise.core.application_model import (
    ApplicationModel,
    DiscoveryStats,
    DiscoveryWarning,
    FormSummary,
    ObservedEndpoint,
    PageElement,
    RouteRecord,
)
from tracewise.planning.projection import project_application_model


def _dirty_app_model() -> ApplicationModel:
    oa_tok = "sk-" + "dirty-" + "1234567890abcdef"
    ant_tok = "sk-ant-" + "dirty-" + "1234567890"
    return ApplicationModel(
        base_url="https://user:pass@app.local:8443/login?token=secret#frag",
        base_origin="https://user:pass@app.local:8443/ignored?token=secret#frag",
        routes=[
            RouteRecord(
                path="/login",
                url=f"https://app.local:8443/login?next=/secret&api_key={oa_tok}",
                depth=0,
                status_code=200,
                title=f"Login for +1-555-234-5678 {ant_tok}",
                headings=["Welcome alice@example.com"],
                elements=[
                    PageElement(
                        kind="input",
                        name="email",
                        label="Email bob@corp.org",
                        href="https://app.local:8443/reset?code=9999#top",
                    )
                ],
                forms=[
                    FormSummary(
                        action="https://app.local:8443/login?csrf=xyz",
                        method="post",
                        field_names=["email", "password"],
                    )
                ],
            ),
            RouteRecord(
                path="/admin/users",
                url="https://app.local:8443/admin/users",
                depth=1,
                status_code=200,
                title="Admin Users",
            ),
        ],
        observed_endpoints=[
            ObservedEndpoint(method="post", path="/api/login?debug=1", status_codes=[200, 401]),
            ObservedEndpoint(method="get", path="/admin/audit", status_codes=[200]),
        ],
        warnings=[
            DiscoveryWarning(
                url="https://evil.example.org/?leak=secret_token",
                reason="Blocked redirect",
                category="redirect_blocked",
            )
        ],
        stats=DiscoveryStats(
            routes_visited=2,
            routes_skipped=0,
            navigations_attempted=2,
            max_depth_reached=1,
            duration_ms=100,
        ),
    )


@pytest.mark.unit
def test_project_application_model_scrubs_pii_secrets_and_exclusions() -> None:
    sanitized, sha = project_application_model(
        _dirty_app_model(),
        project_name="Demo App alice@example.com",
        exclude_routes=["/admin/*"],
        exclude_headings=True,
        exclude_endpoints=True,
    )

    assert len(sha) == 64
    assert sanitized.base_origin == "https://app.local:8443"
    assert "user:pass" not in sanitized.base_origin
    assert sanitized.excluded_routes == ["/admin/users"]
    assert sanitized.observed_endpoints == []

    assert [r.path for r in sanitized.routes] == ["/login"]
    dumped = sanitized.model_dump_json()
    for forbidden in (
        "alice@example.com",
        "bob@corp.org",
        "555-234-5678",
        "1234567890abcdef",
        "dirty-1234567890",
        "csrf=xyz",
        "code=9999",
        "evil.example.org",
        "leak=secret_token",
    ):
        assert forbidden not in dumped

    assert sanitized.routes[0].headings == []
    assert sanitized.routes[0].elements[0].href_path == "/reset"
    assert sanitized.routes[0].forms[0].action_path == "/login"
