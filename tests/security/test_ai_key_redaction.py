"""Security tests for provider API key redaction and config secret rejection."""

from __future__ import annotations

from pathlib import Path

import pytest

from tracewise.config.loader import load_config
from tracewise.core.errors import ConfigError
from tracewise.evidence.redactor import REDACTED, redact_text


@pytest.mark.security
@pytest.mark.parametrize(
    "secret",
    [
        "sk-" + "test-" + "abc123def456ghi789",
        "sk-ant-" + "test-" + "abcdefghijkl123456",
        "AIza" + "TestKey" + "0" * 20,
    ],
)
def test_redact_text_scrubs_provider_api_keys(secret: str) -> None:
    msg = f"Authorization failed for key={secret} during request"
    cleaned = redact_text(msg)
    assert secret not in cleaned
    assert REDACTED in cleaned


@pytest.mark.security
def test_config_loader_rejects_api_keys_and_secret_fields(tmp_path: Path) -> None:
    cfg_file = tmp_path / "tracewise.yaml"
    bad_val = "sk-" + "shouldneverbehere123456"
    cfg_file.write_text(
        f"ai:\n  default_provider: openai\n  openai_api_key: {bad_val}\n",
        encoding="utf-8",
    )
    with pytest.raises(ConfigError):
        load_config(config_path=cfg_file)
