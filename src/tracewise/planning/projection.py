"""Data-minimized outbound ApplicationModel projection for AI scenario planning."""

from __future__ import annotations

import fnmatch
import hashlib
import re
from collections.abc import Sequence
from urllib.parse import urlparse

from tracewise.core.ai import (
    SanitizedAppModel,
    SanitizedElement,
    SanitizedEndpoint,
    SanitizedForm,
    SanitizedRoute,
)
from tracewise.core.application_model import ApplicationModel
from tracewise.evidence.redactor import REDACTED, redact_text

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"(?<!\w)(?:\+?\d[\d\s().-]{7,}\d)(?!\w)")


def _scrub_pii_and_truncate(value: str | None, *, max_len: int) -> str | None:
    if value is None:
        return None
    cleaned = redact_text(value)
    cleaned = _EMAIL_RE.sub(REDACTED, cleaned)
    cleaned = _PHONE_RE.sub(REDACTED, cleaned)
    cleaned = " ".join(cleaned.split())
    if not cleaned:
        return None
    if len(cleaned) > max_len:
        return cleaned[:max_len]
    return cleaned


def _sanitize_origin(raw_origin: str) -> str:
    parsed = urlparse(raw_origin.strip())
    if parsed.scheme and parsed.hostname:
        port_part = f":{parsed.port}" if parsed.port else ""
        return f"{parsed.scheme.lower()}://{parsed.hostname}{port_part}"[:256]
    return raw_origin.strip()[:256]


def _sanitize_path(raw_url_or_path: str | None, *, base_origin: str) -> str | None:
    if not raw_url_or_path:
        return None
    stripped = raw_url_or_path.strip()
    if not stripped:
        return None
    parsed = urlparse(stripped)
    if parsed.scheme:
        if parsed.scheme.lower() not in {"http", "https"}:
            return None
        origin = _sanitize_origin(f"{parsed.scheme}://{parsed.netloc}")
        if origin != base_origin:
            return None
        path = parsed.path or "/"
    else:
        path = parsed.path or "/"
    if not path.startswith("/"):
        path = "/" + path
    return path[:256]


def _is_route_excluded(path: str, patterns: Sequence[str]) -> bool:
    for pattern in patterns:
        pat = pattern.strip()
        if not pat:
            continue
        if fnmatch.fnmatch(path, pat) or path.startswith(pat):
            return True
    return False


def project_application_model(
    app_model: ApplicationModel,
    *,
    project_name: str | None = None,
    max_routes: int = 25,
    exclude_routes: Sequence[str] = (),
    exclude_endpoints: bool = False,
    exclude_headings: bool = False,
) -> tuple[SanitizedAppModel, str]:
    """Project ApplicationModel into a strictly minimized, PII-scrubbed SanitizedAppModel.

    Excludes cookies, auth headers, storage, form values, query strings, fragments,
    userinfo, screenshots, traces, and DiscoveryWarnings. Returns `(model, sha256)`.
    """
    safe_origin = _sanitize_origin(app_model.base_origin)
    parsed_origin = urlparse(safe_origin)
    derived_name = project_name or parsed_origin.hostname or "tracewise-app"
    safe_project = _scrub_pii_and_truncate(derived_name, max_len=120) or "tracewise-app"

    sanitized_routes: list[SanitizedRoute] = []
    excluded: list[str] = []

    for route in app_model.routes:
        safe_path = _sanitize_path(route.path or route.url, base_origin=safe_origin) or "/"
        if _is_route_excluded(safe_path, exclude_routes):
            if safe_path not in excluded:
                excluded.append(safe_path)
            continue
        if len(sanitized_routes) >= max_routes:
            if safe_path not in excluded:
                excluded.append(safe_path)
            continue

        headings: list[str] = []
        if not exclude_headings:
            for heading in route.headings[:10]:
                clean_h = _scrub_pii_and_truncate(heading, max_len=120)
                if clean_h:
                    headings.append(clean_h)

        elements: list[SanitizedElement] = []
        for elem in route.elements[:60]:
            elements.append(
                SanitizedElement(
                    kind=elem.kind,
                    role=_scrub_pii_and_truncate(elem.role, max_len=64),
                    name=_scrub_pii_and_truncate(elem.name, max_len=100),
                    label=_scrub_pii_and_truncate(elem.label, max_len=100),
                    text=_scrub_pii_and_truncate(elem.text, max_len=100),
                    test_id=_scrub_pii_and_truncate(elem.test_id, max_len=100),
                    input_type=_scrub_pii_and_truncate(elem.input_type, max_len=32),
                    href_path=_sanitize_path(elem.href, base_origin=safe_origin),
                )
            )

        forms: list[SanitizedForm] = []
        for form in route.forms[:10]:
            safe_fields: list[str] = []
            for fname in form.field_names[:30]:
                clean_fn = _scrub_pii_and_truncate(fname, max_len=64)
                if clean_fn:
                    safe_fields.append(clean_fn)
            forms.append(
                SanitizedForm(
                    action_path=_sanitize_path(form.action, base_origin=safe_origin),
                    method=(form.method or "GET").upper()[:16],
                    field_names=safe_fields,
                )
            )

        sanitized_routes.append(
            SanitizedRoute(
                path=safe_path,
                status_code=route.status_code,
                title=_scrub_pii_and_truncate(route.title, max_len=120) or "",
                headings=headings,
                elements=elements,
                forms=forms,
            )
        )

    sanitized_endpoints: list[SanitizedEndpoint] = []
    if not exclude_endpoints:
        for ep in app_model.observed_endpoints[:50]:
            ep_path = _sanitize_path(ep.path, base_origin=safe_origin)
            if ep_path is None or _is_route_excluded(ep_path, exclude_routes):
                continue
            sanitized_endpoints.append(
                SanitizedEndpoint(
                    method=ep.method.upper()[:16],
                    path=ep_path,
                    status_codes=list(ep.status_codes[:20]),
                )
            )

    projected = SanitizedAppModel(
        project_name=safe_project,
        base_origin=safe_origin,
        routes=sanitized_routes,
        observed_endpoints=sanitized_endpoints,
        excluded_routes=excluded,
    )
    payload_sha256 = hashlib.sha256(projected.model_dump_json().encode("utf-8")).hexdigest()
    return projected, payload_sha256
