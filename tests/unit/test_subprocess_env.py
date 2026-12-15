"""Unit tests for sanitized subprocess environment builder."""

from __future__ import annotations

import pytest

from tracewise.credentials.subprocess_env import build_sanitized_subprocess_env


@pytest.mark.unit
def test_build_sanitized_subprocess_env_strips_provider_and_cloud_secrets() -> None:
    dirty_env = {
        "PATH": "/usr/bin:/bin",
        "HOME": "/home/tester",
        "LANG": "C.UTF-8",
        "TRACEWISE_LOG_LEVEL": "INFO",
        "OPENAI_API_KEY": "sk-" + "secret-" + "1234567890123456",
        "ANTHROPIC_API_KEY": "sk-ant-" + "secret-" + "123456789012",
        "GEMINI_API_KEY": "AIza" + "Secret-" + "1234567890123456",
        "GOOGLE_API_KEY": "AIza" + "Legacy-" + "1234567890123456",
        "TRACEWISE_AI_API_KEY": "tw-secret",
        "CUSTOM_API_KEY": "custom-api-secret",
        "CUSTOM_SECRET_KEY": "custom-secret",
    }

    clean = build_sanitized_subprocess_env(dirty_env)

    assert clean["PATH"] == "/usr/bin:/bin"
    assert clean["HOME"] == "/home/tester"
    assert clean["LANG"] == "C.UTF-8"
    assert clean["TRACEWISE_LOG_LEVEL"] == "INFO"

    for secret_key in (
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "GEMINI_API_KEY",
        "GOOGLE_API_KEY",
        "TRACEWISE_AI_API_KEY",
        "CUSTOM_API_KEY",
        "CUSTOM_SECRET_KEY",
    ):
        assert secret_key not in clean
