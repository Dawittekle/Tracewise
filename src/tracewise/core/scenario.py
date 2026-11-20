"""Versioned deterministic Scenario data contracts and 11-action allowlist."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class LocatorSpec(BaseModel):
    """Resilient element locator specification preferring semantic attributes."""

    model_config = ConfigDict(extra="forbid")

    role: str | None = None
    name: str | None = None
    label: str | None = None
    text: str | None = None
    test_id: str | None = None
    css: str | None = None

    @model_validator(mode="after")
    def _validate_non_empty(self) -> "LocatorSpec":
        if not any((self.role, self.label, self.text, self.test_id, self.css)):
            raise ValueError(
                "LocatorSpec must specify at least one of: role, label, text, test_id, or css."
            )
        if self.name is not None and not self.role:
            raise ValueError("LocatorSpec.name requires LocatorSpec.role to be set.")
        return self


class NavigateStep(BaseModel):
    """Navigate to a relative path or an authorized URL."""

    model_config = ConfigDict(extra="forbid")

    action: Literal["navigate"]
    target: str = Field(min_length=1, max_length=2048)


class ClickStep(BaseModel):
    """Click a visible target element."""

    model_config = ConfigDict(extra="forbid")

    action: Literal["click"]
    target: LocatorSpec


class FillStep(BaseModel):
    """Fill a text/email/password/textarea input."""

    model_config = ConfigDict(extra="forbid")

    action: Literal["fill"]
    target: LocatorSpec
    value: str = Field(max_length=4096)
    sensitive: bool = False


class SelectStep(BaseModel):
    """Select an option from a <select> element."""

    model_config = ConfigDict(extra="forbid")

    action: Literal["select"]
    target: LocatorSpec
    value: str = Field(min_length=1, max_length=512)


class CheckStep(BaseModel):
    """Check a checkbox or radio control."""

    model_config = ConfigDict(extra="forbid")

    action: Literal["check"]
    target: LocatorSpec


class UncheckStep(BaseModel):
    """Uncheck a checkbox control."""

    model_config = ConfigDict(extra="forbid")

    action: Literal["uncheck"]
    target: LocatorSpec


class WaitForStep(BaseModel):
    """Wait for an element to reach a given DOM/visibility state."""

    model_config = ConfigDict(extra="forbid")

    action: Literal["wait_for"]
    target: LocatorSpec
    state: Literal["visible", "hidden", "attached", "detached"] = "visible"
    timeout_ms: int | None = Field(default=None, ge=100, le=60_000)


class AssertVisibleStep(BaseModel):
    """Assert that a target element is visible."""

    model_config = ConfigDict(extra="forbid")

    action: Literal["assert_visible"]
    target: LocatorSpec


class AssertTextStep(BaseModel):
    """Assert that a target element contains or matches expected text."""

    model_config = ConfigDict(extra="forbid")

    action: Literal["assert_text"]
    target: LocatorSpec
    expected: str = Field(max_length=2048)
    exact: bool = False


class AssertUrlStep(BaseModel):
    """Assert that the current page URL matches an expected value or substring."""

    model_config = ConfigDict(extra="forbid")

    action: Literal["assert_url"]
    expected: str = Field(min_length=1, max_length=2048)
    match: Literal["exact", "prefix", "contains"] = "contains"


class ScreenshotStep(BaseModel):
    """Capture a named screenshot under the run's screenshots directory."""

    model_config = ConfigDict(extra="forbid")

    action: Literal["screenshot"]
    name: str = Field(pattern=r"^[A-Za-z0-9_-]{1,80}$")


ScenarioStep = Annotated[
    (
        NavigateStep
        | ClickStep
        | FillStep
        | SelectStep
        | CheckStep
        | UncheckStep
        | WaitForStep
        | AssertVisibleStep
        | AssertTextStep
        | AssertUrlStep
        | ScreenshotStep
    ),
    Field(discriminator="action"),
]


class Scenario(BaseModel):
    """Versioned, declarative browser test scenario."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1] = 1
    id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")
    name: str = Field(min_length=1, max_length=120)
    goal: str = Field(default="", max_length=500)
    preconditions: list[str] = Field(default_factory=list)
    risk: Literal["low", "medium", "high"] = "low"
    requires_approval: bool = False
    tags: list[str] = Field(default_factory=list)
    steps: list[ScenarioStep] = Field(min_length=1, max_length=50)
    metadata: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _enforce_risk_approval(self) -> "Scenario":
        if self.risk in {"medium", "high"}:
            self.requires_approval = True
        return self
