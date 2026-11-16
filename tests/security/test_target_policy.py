"""Security and unit tests for target URL, origin, redirect, and DNS/IP policies."""

import pytest

from tracewise.core.errors import TargetPolicyError
from tracewise.core.target_policy import (
    TargetScope,
    extract_origin,
    normalize_url,
    validate_redirect,
    validate_target_url,
)


def _static_resolver(mapping: dict[str, list[str]]):
    def _resolve(host: str, _port: int | None) -> list[str]:
        return mapping[host]

    return _resolve


@pytest.mark.security
@pytest.mark.unit
def test_normalize_and_extract_origin() -> None:
    assert normalize_url("HTTP://LOCALHOST:80/products#top") == "http://localhost/products"
    assert extract_origin("https://Example.COM:443/app") == "https://example.com"
    assert extract_origin("http://[::1]:3000/test") == "http://[::1]:3000"


@pytest.mark.security
@pytest.mark.unit
@pytest.mark.parametrize(
    "bad_url",
    [
        "",
        "file:///etc/passwd",
        "javascript:alert(1)",
        "data:text/html,<script>alert(1)</script>",
        "ftp://localhost/file",
        "http://user:pass@localhost:3000",
        "http://0.0.0.0:3000",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::ffff:169.254.169.254]/latest/meta-data/",
        "http://[fe80::1]/",
    ],
)
def test_prohibited_schemes_credentials_and_metadata_blocked(bad_url: str) -> None:
    with pytest.raises(TargetPolicyError):
        TargetScope.from_base_url(
            bad_url,
            allow_private_networks=True,
            allow_remote_confirmed=True,
        )


@pytest.mark.security
@pytest.mark.unit
def test_loopback_allowed_in_local_mode() -> None:
    resolver = _static_resolver({"localhost": ["127.0.0.1"]})
    scope = TargetScope.from_base_url("http://localhost:3000", resolver=resolver)
    assert (
        validate_target_url("http://localhost:3000/products", scope, resolver=resolver)
        == "http://localhost:3000/products"
    )

    ip_scope = TargetScope.from_base_url("http://127.0.0.1:8000")
    assert validate_target_url("http://127.0.0.1:8000/", ip_scope) == "http://127.0.0.1:8000/"

    v6_scope = TargetScope.from_base_url("http://[::1]:3000")
    assert validate_target_url("http://[::1]:3000/", v6_scope) == "http://[::1]:3000/"


@pytest.mark.security
@pytest.mark.unit
def test_dns_rebinding_and_metadata_resolution_blocked() -> None:
    rebinding_resolver = _static_resolver({"evil.example.test": ["127.0.0.1"]})
    with pytest.raises(TargetPolicyError):
        TargetScope.from_base_url(
            "https://evil.example.test",
            allow_remote_confirmed=True,
            resolver=rebinding_resolver,
        )

    metadata_resolver = _static_resolver({"meta.example.test": ["::ffff:169.254.169.254"]})
    with pytest.raises(TargetPolicyError):
        TargetScope.from_base_url(
            "https://meta.example.test",
            allow_private_networks=True,
            allow_remote_confirmed=True,
            resolver=metadata_resolver,
        )


@pytest.mark.security
@pytest.mark.unit
def test_private_network_requires_explicit_opt_in() -> None:
    compose_resolver = _static_resolver({"demo-app": ["172.18.0.3"]})
    with pytest.raises(TargetPolicyError):
        TargetScope.from_base_url("http://demo-app:8000", resolver=compose_resolver)

    scope = TargetScope.from_base_url(
        "http://demo-app:8000",
        allow_private_networks=True,
        resolver=compose_resolver,
    )
    assert (
        validate_target_url("http://demo-app:8000/health", scope, resolver=compose_resolver)
        == "http://demo-app:8000/health"
    )


@pytest.mark.security
@pytest.mark.unit
def test_remote_target_requires_confirmation() -> None:
    public_resolver = _static_resolver({"app.example.org": ["93.184.216.34"]})
    with pytest.raises(TargetPolicyError):
        TargetScope.from_base_url("https://app.example.org", resolver=public_resolver)

    scope = TargetScope.from_base_url(
        "https://app.example.org",
        allow_remote_confirmed=True,
        resolver=public_resolver,
    )
    assert (
        validate_target_url("https://app.example.org/login", scope, resolver=public_resolver)
        == "https://app.example.org/login"
    )


@pytest.mark.security
@pytest.mark.unit
def test_cross_origin_redirect_blocked() -> None:
    resolver = _static_resolver({"localhost": ["127.0.0.1"], "evil.com": ["93.184.216.34"]})
    scope = TargetScope.from_base_url("http://localhost:3000", resolver=resolver)

    with pytest.raises(TargetPolicyError):
        validate_redirect(
            "http://localhost:3000/redirect-external",
            "https://evil.com/phish",
            scope,
            resolver=resolver,
        )
