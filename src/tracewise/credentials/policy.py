"""Fail-closed OS keyring backend verification and explicit allowlist."""

from __future__ import annotations

import importlib
from dataclasses import dataclass
from typing import Any, Final

from tracewise.core.errors import CredentialError

APPROVED_KEYRING_BACKENDS: Final[frozenset[tuple[str, str]]] = frozenset(
    {
        ("keyring.backends.macOS", "Keyring"),
        ("keyring.backends.SecretService", "Keyring"),
        ("keyring.backends.kwallet", "DBusKeyring"),
        ("keyring.backends.kwallet", "DBusKeyringKWallet4"),
        ("keyring.backends.Windows", "WinVaultKeyring"),
    }
)


@dataclass(frozen=True, slots=True)
class KeyringBackendStatus:
    """Verified inspection result for the active OS keyring backend."""

    available: bool
    approved: bool
    backend_path: str | None
    priority: float | None
    reason: str


def _load_keyring_module(keyring_module: Any | None = None) -> Any:
    if keyring_module is not None:
        return keyring_module
    try:
        return importlib.import_module("keyring")
    except ImportError as exc:
        raise CredentialError(
            "OS credential storage requires the optional `keyring` package.",
            code="keyring_unavailable",
            hint=(
                "Install with `uv sync --extra ai-keyring` "
                "(or `pip install tracewise[ai-keyring]`), "
                "or supply a provider API key environment variable instead."
            ),
        ) from exc


def verify_keyring_backend(
    *,
    keyring_module: Any | None = None,
    raise_on_unapproved: bool = True,
) -> KeyringBackendStatus:
    """Inspect active keyring backend and fail closed unless explicitly OS-allowlisted."""
    try:
        kr = _load_keyring_module(keyring_module)
    except CredentialError as exc:
        if raise_on_unapproved:
            raise
        return KeyringBackendStatus(
            available=False,
            approved=False,
            backend_path=None,
            priority=None,
            reason=exc.message,
        )

    try:
        backend = kr.get_keyring()
    except Exception as exc:
        status = KeyringBackendStatus(
            available=False,
            approved=False,
            backend_path=None,
            priority=None,
            reason=f"Failed to initialize OS keyring backend: {exc}",
        )
        if raise_on_unapproved:
            raise CredentialError(
                status.reason,
                code="keyring_unapproved",
                hint=(
                    "Ensure an approved OS keyring (macOS Keychain, SecretService, KWallet, or "
                    "Windows Credential Locker) is unlocked, or use a provider env var."
                ),
            ) from exc
        return status

    cls = type(backend)
    backend_pair = (cls.__module__, cls.__name__)
    backend_path = f"{cls.__module__}.{cls.__name__}"
    raw_priority = getattr(backend, "priority", None)
    priority = float(raw_priority) if isinstance(raw_priority, (int, float)) else None

    if backend_pair not in APPROVED_KEYRING_BACKENDS:
        reason = (
            f"Keyring backend '{backend_path}' is not in Tracewise's approved OS keyring "
            "allowlist (plaintext, null, chainer, and unknown backends are rejected)."
        )
        if raise_on_unapproved:
            raise CredentialError(
                reason,
                code="keyring_unapproved",
                hint=(
                    "Use an approved OS keychain session (macOS Keychain, Linux SecretService/"
                    "KWallet, Windows Credential Locker) or pass your provider env var."
                ),
            )
        return KeyringBackendStatus(
            available=True,
            approved=False,
            backend_path=backend_path,
            priority=priority,
            reason=reason,
        )

    if priority is None or priority < 1:
        reason = (
            f"Approved keyring backend '{backend_path}' reports non-viable priority ({priority})."
        )
        if raise_on_unapproved:
            raise CredentialError(
                reason,
                code="keyring_unapproved",
                hint=(
                    "Unlock your OS keychain or use a provider environment variable "
                    "in headless mode."
                ),
            )
        return KeyringBackendStatus(
            available=True,
            approved=False,
            backend_path=backend_path,
            priority=priority,
            reason=reason,
        )

    return KeyringBackendStatus(
        available=True,
        approved=True,
        backend_path=backend_path,
        priority=priority,
        reason="Approved OS-backed credential store active.",
    )
