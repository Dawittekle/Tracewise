"""Unit tests for versioned ApplicationModel contracts."""

import ast
from pathlib import Path

import pytest

from tracewise.core.application_model import (
    ApplicationModel,
    DiscoveryStats,
    DiscoveryWarning,
    ObservedEndpoint,
    PageElement,
    RouteRecord,
)


@pytest.mark.unit
def test_application_model_round_trip() -> None:
    model = ApplicationModel(
        base_url="http://localhost:8000/",
        base_origin="http://localhost:8000",
        routes=[
            RouteRecord(
                path="/",
                url="http://localhost:8000/",
                depth=0,
                status_code=200,
                title="Home",
                headings=["Tracewise Demo Store"],
                links=["http://localhost:8000/products"],
                elements=[
                    PageElement(
                        kind="link",
                        role="link",
                        name="Products",
                        href="/products",
                    )
                ],
            )
        ],
        observed_endpoints=[ObservedEndpoint(method="GET", path="/api/broken", status_codes=[500])],
        warnings=[
            DiscoveryWarning(
                url="https://example.invalid/",
                reason="Outside allowed origins",
                category="origin_blocked",
            )
        ],
        stats=DiscoveryStats(
            routes_visited=1,
            routes_skipped=0,
            navigations_attempted=1,
            max_depth_reached=0,
            duration_ms=42,
        ),
    )

    serialized = model.model_dump_json()
    reloaded = ApplicationModel.model_validate_json(serialized)
    assert reloaded.schema_version == 1
    assert reloaded.base_origin == "http://localhost:8000"
    assert reloaded.routes[0].path == "/"
    assert reloaded.observed_endpoints[0].status_codes == [500]


@pytest.mark.unit
def test_core_application_model_has_no_playwright_import() -> None:
    src = Path("src/tracewise/core/application_model.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    imports = {
        node.module.split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module
    }
    imports.update(
        alias.name.split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    )
    assert "playwright" not in imports
