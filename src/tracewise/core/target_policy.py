"""Target URL normalization, origin pinning, and DNS/IP SSRF guardrails."""

import ipaddress
import socket
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal
from urllib.parse import urlparse, urlunparse

from tracewise.core.errors import TargetPolicyError

ALLOWED_SCHEMES = frozenset({"http", "https"})
LOOPBACK_HOSTNAMES = frozenset({"localhost", "localhost.localdomain"})
CGNAT_NETWORK = ipaddress.IPv4Network("100.64.0.0/10")

DnsResolver = Callable[[str, int | None], list[str]]
IPAddress = ipaddress.IPv4Address | ipaddress.IPv6Address


@dataclass(frozen=True, slots=True)
class TargetScope:
    """Authorized origin and network scope for a Tracewise run."""

    base_origin: str
    allowed_origins: frozenset[str]
    environment: Literal["local", "staging", "custom"] = "local"
    allow_private_networks: bool = False
    allow_remote_confirmed: bool = False

    @classmethod
    def from_base_url(
        cls,
        base_url: str,
        *,
        allowed_origins: list[str] | None = None,
        environment: Literal["local", "staging", "custom"] = "local",
        allow_private_networks: bool = False,
        allow_remote_confirmed: bool = False,
        resolver: DnsResolver | None = None,
    ) -> "TargetScope":
        """Build and validate a TargetScope from a base URL and optional extra origins."""
        normalized_base = normalize_url(base_url)
        base_origin = extract_origin(normalized_base)
        origins = {base_origin}
        for origin_url in allowed_origins or []:
            origins.add(extract_origin(normalize_url(origin_url)))

        scope = cls(
            base_origin=base_origin,
            allowed_origins=frozenset(origins),
            environment=environment,
            allow_private_networks=allow_private_networks,
            allow_remote_confirmed=allow_remote_confirmed,
        )
        validate_target_url(normalized_base, scope, resolver=resolver)
        return scope


def _default_port(scheme: str) -> int:
    return 443 if scheme == "https" else 80


def _format_netloc(scheme: str, hostname: str, port: int | None) -> str:
    host_part = f"[{hostname}]" if ":" in hostname else hostname
    if port is None or port == _default_port(scheme):
        return host_part
    return f"{host_part}:{port}"


def normalize_url(raw_url: str) -> str:
    """Validate scheme/host/userinfo and return a canonical URL without fragments."""
    cleaned = raw_url.strip()
    if not cleaned:
        raise TargetPolicyError(
            "Target URL must not be empty.",
            hint="Provide a full http:// or https:// URL.",
        )

    parsed = urlparse(cleaned)
    scheme = parsed.scheme.lower()
    if scheme not in ALLOWED_SCHEMES:
        raise TargetPolicyError(
            f"Unsupported URL scheme '{parsed.scheme or '<none>'}' in '{raw_url}'.",
            hint="Only http:// and https:// URLs are permitted.",
        )

    if parsed.username is not None or parsed.password is not None:
        raise TargetPolicyError(
            f"Embedded credentials in URL '{raw_url}' are not allowed.",
            hint="Remove user:pass@ from the URL.",
        )

    if not parsed.hostname:
        raise TargetPolicyError(
            f"Target URL '{raw_url}' is missing a hostname.",
            hint="Provide a valid http:// or https:// URL with a host.",
        )

    try:
        port = parsed.port
    except ValueError as exc:
        raise TargetPolicyError(f"Invalid port in URL '{raw_url}': {exc}") from exc

    hostname = parsed.hostname.lower().rstrip(".")
    if not hostname:
        raise TargetPolicyError(f"Target URL '{raw_url}' has an empty hostname.")

    netloc = _format_netloc(scheme, hostname, port)
    path = parsed.path or "/"
    return urlunparse((scheme, netloc, path, parsed.params, parsed.query, ""))


def extract_origin(normalized_url: str) -> str:
    """Extract canonical 'scheme://host[:port]' origin from a URL."""
    canonical = normalize_url(normalized_url)
    parsed = urlparse(canonical)
    assert parsed.hostname is not None
    netloc = _format_netloc(parsed.scheme, parsed.hostname, parsed.port)
    return f"{parsed.scheme}://{netloc}"


def default_dns_resolver(hostname: str, port: int | None) -> list[str]:
    """Resolve a hostname to unique IP address strings using the OS resolver."""
    try:
        infos = socket.getaddrinfo(
            hostname,
            port or 80,
            type=socket.SOCK_STREAM,
        )
    except OSError as exc:
        raise TargetPolicyError(
            f"Unable to resolve hostname '{hostname}': {exc}",
            hint="Verify the hostname or ensure the local/Compose service is reachable.",
        ) from exc

    seen: list[str] = []
    for info in infos:
        addr = str(info[4][0])
        if addr not in seen:
            seen.append(addr)
    if not seen:
        raise TargetPolicyError(f"DNS lookup for '{hostname}' returned no IP addresses.")
    return seen


def _unwrap_ip(raw_ip: str) -> IPAddress:
    ip = ipaddress.ip_address(raw_ip)
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        return ip.ipv4_mapped
    return ip


def _is_literal_loopback_host(hostname: str) -> bool:
    if hostname in LOOPBACK_HOSTNAMES:
        return True
    try:
        ip = _unwrap_ip(hostname)
    except ValueError:
        return False
    return ip.is_loopback


def _check_resolved_ip(
    ip_str: str,
    *,
    hostname: str,
    scope: TargetScope,
) -> None:
    try:
        ip = _unwrap_ip(ip_str)
    except ValueError as exc:
        raise TargetPolicyError(
            f"Invalid resolved IP address '{ip_str}' for '{hostname}'.",
        ) from exc

    # Always block unspecified, multicast, and link-local / cloud metadata ranges.
    if ip.is_unspecified or ip.is_multicast or ip.is_link_local:
        raise TargetPolicyError(
            f"Blocked prohibited network destination '{ip}' for host '{hostname}'.",
            hint="Link-local, cloud metadata (169.254.0.0/16), and unspecified IPs are forbidden.",
        )

    # Check loopback before is_reserved because Python's ipaddress marks IPv6 ::1 as reserved.
    if ip.is_loopback:
        if _is_literal_loopback_host(hostname) and scope.environment == "local":
            return
        if _is_literal_loopback_host(hostname) and scope.allow_private_networks:
            return
        raise TargetPolicyError(
            f"Host '{hostname}' resolved to loopback IP '{ip}', which is not permitted here.",
            hint="Use localhost/127.0.0.1 in local mode; non-loopback names cannot map here.",
        )

    if ip.is_reserved:
        raise TargetPolicyError(
            f"Blocked prohibited reserved destination '{ip}' for host '{hostname}'.",
            hint="Reserved IP ranges are forbidden.",
        )

    is_cgnat = isinstance(ip, ipaddress.IPv4Address) and ip in CGNAT_NETWORK
    if ip.is_private or is_cgnat:
        if scope.allow_private_networks:
            return
        raise TargetPolicyError(
            f"Host '{hostname}' resolved to private network IP '{ip}'.",
            hint="Pass --allow-private-networks if testing a LAN, host-gateway, or Compose target.",
        )

    # Public / remote IP address.
    if not scope.allow_remote_confirmed:
        raise TargetPolicyError(
            f"Remote target '{hostname}' ({ip}) requires explicit authorization.",
            hint="Pass --confirm-authorized to confirm you are authorized to test this target.",
        )


def validate_target_url(
    url: str,
    scope: TargetScope,
    *,
    resolver: DnsResolver | None = None,
) -> str:
    """Validate URL syntax, origin membership, and resolved destination IPs."""
    canonical = normalize_url(url)
    origin = extract_origin(canonical)
    if origin not in scope.allowed_origins:
        raise TargetPolicyError(
            f"Origin '{origin}' is outside allowed origins {sorted(scope.allowed_origins)}.",
            hint="Stay on the configured origin or add it explicitly to target.allowed_origins.",
        )

    parsed = urlparse(canonical)
    assert parsed.hostname is not None
    port = parsed.port or _default_port(parsed.scheme)

    try:
        _unwrap_ip(parsed.hostname)
        resolved_ips = [parsed.hostname]
    except ValueError:
        dns_fn = resolver or default_dns_resolver
        resolved_ips = dns_fn(parsed.hostname, port)

    for ip_str in resolved_ips:
        _check_resolved_ip(ip_str, hostname=parsed.hostname, scope=scope)

    return canonical


def validate_navigation_request(
    url: str,
    scope: TargetScope,
    *,
    resolver: DnsResolver | None = None,
) -> str:
    """Validate a browser navigation or redirect target against TargetScope."""
    return validate_target_url(url, scope, resolver=resolver)


def validate_redirect(
    source_url: str,
    redirect_url: str,
    scope: TargetScope,
    *,
    resolver: DnsResolver | None = None,
) -> str:
    """Revalidate an HTTP redirect destination before following it."""
    _ = normalize_url(source_url)
    return validate_target_url(redirect_url, scope, resolver=resolver)
