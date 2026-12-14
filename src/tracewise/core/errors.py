"""Structured exception hierarchy and CLI exit-code mapping."""

from typing import Final

EXIT_SUCCESS: Final[int] = 0
EXIT_FAILURE: Final[int] = 1
EXIT_USAGE_OR_VALIDATION: Final[int] = 2


class TracewiseError(Exception):
    """Base exception for all Tracewise operational and validation errors."""

    default_code = "tracewise_error"
    default_exit_code = EXIT_FAILURE

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        hint: str | None = None,
        exit_code: int | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code or self.default_code
        self.hint = hint
        self.exit_code = exit_code if exit_code is not None else self.default_exit_code

    def format_for_cli(self) -> str:
        """Render an actionable, secret-free error message for terminal output."""
        if self.hint:
            return f"Error [{self.code}]: {self.message}\nHint: {self.hint}"
        return f"Error [{self.code}]: {self.message}"


class ConfigError(TracewiseError):
    """Raised when configuration loading or validation fails."""

    default_code = "config_error"
    default_exit_code = EXIT_USAGE_OR_VALIDATION


class TargetPolicyError(TracewiseError):
    """Raised when a URL, origin, redirect, or resolved IP violates target policy."""

    default_code = "target_policy_error"
    default_exit_code = EXIT_USAGE_OR_VALIDATION


class ValidationError(TracewiseError):
    """Raised when scenario or profile schemas fail validation."""

    default_code = "validation_error"
    default_exit_code = EXIT_USAGE_OR_VALIDATION


class DiscoveryError(TracewiseError):
    """Raised when application discovery encounters an unrecoverable failure."""

    default_code = "discovery_error"
    default_exit_code = EXIT_FAILURE


class ExecutionError(TracewiseError):
    """Raised when browser execution or orchestration fails."""

    default_code = "execution_error"
    default_exit_code = EXIT_FAILURE


class StorageError(TracewiseError):
    """Raised when SQLite storage, migrations, or artifact persistence fails."""

    default_code = "storage_error"
    default_exit_code = EXIT_FAILURE


class PerformanceError(TracewiseError):
    """Raised when k6 profile validation, execution, or summary parsing fails."""

    default_code = "performance_error"
    default_exit_code = EXIT_FAILURE


class CredentialError(TracewiseError):
    """Raised when BYOK credential resolution, storage, or backend policy fails."""

    default_code = "credential_error"
    default_exit_code = EXIT_USAGE_OR_VALIDATION


class ProviderError(TracewiseError):
    """Raised when an external LLM provider request fails."""

    default_code = "provider_error"
    default_exit_code = EXIT_FAILURE


class BudgetError(TracewiseError):
    """Raised when an AI request exceeds configured token or USD cost budgets."""

    default_code = "budget_error"
    default_exit_code = EXIT_USAGE_OR_VALIDATION


class ConsentRequiredError(TracewiseError):
    """Raised when explicit user consent is missing for outbound AI data sharing."""

    default_code = "consent_required"
    default_exit_code = EXIT_USAGE_OR_VALIDATION
