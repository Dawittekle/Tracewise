"""Unit tests for structured errors and logging configuration."""

import logging

import pytest

from tracewise.core.errors import (
    EXIT_FAILURE,
    EXIT_USAGE_OR_VALIDATION,
    ConfigError,
    DiscoveryError,
    ExecutionError,
    PerformanceError,
    StorageError,
    TargetPolicyError,
    TracewiseError,
    ValidationError,
)
from tracewise.core.logging import configure_logging


@pytest.mark.unit
def test_error_defaults_and_exit_codes() -> None:
    assert TracewiseError("boom").exit_code == EXIT_FAILURE
    assert DiscoveryError("crawl failed").exit_code == EXIT_FAILURE
    assert ExecutionError("action failed").exit_code == EXIT_FAILURE
    assert StorageError("db failed").exit_code == EXIT_FAILURE
    assert PerformanceError("k6 failed").exit_code == EXIT_FAILURE

    assert ConfigError("bad yaml").exit_code == EXIT_USAGE_OR_VALIDATION
    assert TargetPolicyError("blocked host").exit_code == EXIT_USAGE_OR_VALIDATION
    assert ValidationError("bad step").exit_code == EXIT_USAGE_OR_VALIDATION


@pytest.mark.unit
def test_error_format_for_cli() -> None:
    err = ConfigError("Unknown key 'foo'", hint="Run `tracewise init` to regenerate defaults.")
    formatted = err.format_for_cli()
    assert "Error [config_error]: Unknown key 'foo'" in formatted
    assert "Hint: Run `tracewise init` to regenerate defaults." in formatted


@pytest.mark.unit
def test_configure_logging_levels() -> None:
    logger = configure_logging(verbose=True)
    assert logger.level == logging.DEBUG
    logger = configure_logging(quiet=True)
    assert logger.level == logging.ERROR
    logger = configure_logging()
    assert logger.level == logging.INFO
