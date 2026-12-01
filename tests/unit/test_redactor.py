"""Unit and security tests for secret redaction."""

import pytest

from tracewise.evidence.redactor import REDACTED, redact_headers, redact_text, redact_url


@pytest.mark.security
@pytest.mark.unit
def test_redact_headers() -> None:
    cleaned = redact_headers(
        {
            "Authorization": "Bearer super-secret-token",
            "Cookie": "session=xyz123",
            "X-API-Key": "key_12345",
            "Content-Type": "application/json",
        }
    )
    assert cleaned["Authorization"] == REDACTED
    assert cleaned["Cookie"] == REDACTED
    assert cleaned["X-API-Key"] == REDACTED
    assert cleaned["Content-Type"] == "application/json"


@pytest.mark.security
@pytest.mark.unit
def test_redact_url_query_params() -> None:
    url = "https://app.example.test/callback?code=ok&token=secret123&api_key=k999"
    cleaned = redact_url(url)
    assert "secret123" not in cleaned
    assert "k999" not in cleaned
    assert "code=ok" in cleaned


@pytest.mark.security
@pytest.mark.unit
def test_redact_text_tokens_and_passwords() -> None:
    jwt = (
        "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9."
        "eyJzdWIiOiIxMjM0NTY3ODkwIn0."
        "dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U"
    )
    raw = f"Failed auth with Bearer abc.def.ghi token={jwt} password=hunter2"
    cleaned = redact_text(raw)
    assert "abc.def.ghi" not in cleaned
    assert jwt not in cleaned
    assert "hunter2" not in cleaned
    assert REDACTED in cleaned
