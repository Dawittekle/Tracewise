"""Deterministic secret and sensitive-data redaction helpers."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

REDACTED = "[REDACTED]"

SENSITIVE_HEADER_NAMES = frozenset(
    {
        "authorization",
        "proxy-authorization",
        "cookie",
        "set-cookie",
        "x-api-key",
        "x-auth-token",
        "x-csrf-token",
    }
)

SENSITIVE_QUERY_PARAMS = frozenset(
    {
        "token",
        "access_token",
        "refresh_token",
        "id_token",
        "api_key",
        "apikey",
        "key",
        "secret",
        "password",
        "passwd",
        "session",
        "session_id",
        "sig",
        "signature",
    }
)

_BEARER_RE = re.compile(r"\bBearer\s+[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE)
_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{4,}\b")
_PROVIDER_KEY_RE = re.compile(
    r"\b(?:sk-ant-[A-Za-z0-9_-]{12,}|sk-[A-Za-z0-9_-]{16,}|AIza[A-Za-z0-9_-]{20,})\b"
)
_KV_SECRET_RE = re.compile(
    r"(?i)\b(password|passwd|secret|api[_-]?key|token|access_token|authorization|cookie)"
    r"(\s*[:=]\s*)([^\s,;\"']+)"
)


def redact_headers(
    headers: Mapping[str, str],
    *,
    extra_keys: Iterable[str] = (),
) -> dict[str, str]:
    """Return a copy of headers with sensitive values replaced by [REDACTED]."""
    sensitive = SENSITIVE_HEADER_NAMES | {k.lower() for k in extra_keys}
    return {k: (REDACTED if k.lower() in sensitive else redact_text(v)) for k, v in headers.items()}


def redact_url(
    url: str,
    *,
    extra_params: Iterable[str] = (),
) -> str:
    """Redact sensitive query parameter values in a URL."""
    parsed = urlparse(url)
    if not parsed.query:
        return url

    sensitive = SENSITIVE_QUERY_PARAMS | {p.lower() for p in extra_params}
    pairs = parse_qsl(parsed.query, keep_blank_values=True)
    redacted_pairs = [(k, REDACTED if k.lower() in sensitive else v) for k, v in pairs]
    return urlunparse(parsed._replace(query=urlencode(redacted_pairs)))


def redact_text(text: str) -> str:
    """Redact bearer tokens, JWTs, provider API keys, and common secret key-value pairs."""
    out = _BEARER_RE.sub(f"Bearer {REDACTED}", text)
    out = _JWT_RE.sub(REDACTED, out)
    out = _PROVIDER_KEY_RE.sub(REDACTED, out)
    out = _KV_SECRET_RE.sub(rf"\1\2{REDACTED}", out)
    return out
