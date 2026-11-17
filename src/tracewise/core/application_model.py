"""Versioned ApplicationModel data contracts produced by read-only discovery."""

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PageElement(BaseModel):
    """Normalized interactive or semantic element discovered on a route."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["link", "button", "input", "select", "textarea", "dialog"]
    role: str | None = None
    name: str | None = None
    label: str | None = None
    text: str | None = None
    test_id: str | None = None
    input_type: str | None = None
    href: str | None = None


class FormSummary(BaseModel):
    """Metadata for a form discovered on a route (never submitted during scan)."""

    model_config = ConfigDict(extra="forbid")

    action: str | None = None
    method: str = "GET"
    field_names: list[str] = Field(default_factory=list)


class RouteRecord(BaseModel):
    """Discovered page route and its extracted DOM summary."""

    model_config = ConfigDict(extra="forbid")

    path: str
    url: str
    depth: int = Field(ge=0)
    status_code: int | None = None
    title: str = ""
    headings: list[str] = Field(default_factory=list)
    links: list[str] = Field(default_factory=list)
    elements: list[PageElement] = Field(default_factory=list)
    forms: list[FormSummary] = Field(default_factory=list)
    reachable: bool = True
    error: str | None = None


class ObservedEndpoint(BaseModel):
    """First-party HTTP/API endpoint observed during passive page loads."""

    model_config = ConfigDict(extra="forbid")

    method: str
    path: str
    status_codes: list[int] = Field(default_factory=list)


class DiscoveryWarning(BaseModel):
    """Non-fatal boundary, redirect, or limit warning recorded during discovery."""

    model_config = ConfigDict(extra="forbid")

    url: str
    reason: str
    category: Literal[
        "origin_blocked",
        "redirect_blocked",
        "limit_reached",
        "navigation_error",
        "scheme_rejected",
    ]


class DiscoveryStats(BaseModel):
    """Summary counters for a discovery scan."""

    model_config = ConfigDict(extra="forbid")

    routes_visited: int = Field(ge=0)
    routes_skipped: int = Field(ge=0)
    navigations_attempted: int = Field(ge=0)
    max_depth_reached: int = Field(ge=0)
    duration_ms: int = Field(ge=0)


class ApplicationModel(BaseModel):
    """Versioned model of an application's reachable routes and controls."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1] = 1
    generated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    base_url: str
    base_origin: str
    routes: list[RouteRecord] = Field(default_factory=list)
    observed_endpoints: list[ObservedEndpoint] = Field(default_factory=list)
    warnings: list[DiscoveryWarning] = Field(default_factory=list)
    stats: DiscoveryStats
