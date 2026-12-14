"""BYOK credential resolution, OS keyring CRUD, and hidden one-shot input."""

from __future__ import annotations

import getpass
import os
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Final, Literal

from tracewise.core.ai import ProviderId
from tracewise.core.errors import CredentialError
from tracewise.credentials.policy import _load_keyring_module, verify_keyring_backend

PROVIDER_ENV_VARS: Final[dict[ProviderId, str]] = {
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "gemini": "GEMINI_API_KEY",
}
KEYRING_ACCOUNT: Final[str] = "default"


def keyring_service_name(provider: ProviderId) -> str:
    """Return the provider-scoped OS keyring service identifier."""
    return f"tracewise.ai.{provider}"


class ResolvedCredential:
    """In-memory credential wrapper that never reveals its secret in repr/str."""

    __slots__ = ("_secret", "provider", "source")

    def __init__(
        self,
        *,
        provider: ProviderId,
        source: Literal["env", "keyring", "one_shot"],
        secret: str,
    ) -> None:
        cleaned = secret.strip()
        if not cleaned:
            raise CredentialError(f"Empty API key provided for '{provider}'.")
        self.provider = provider
        self.source = source
        self._secret = cleaned

    def get_secret_value(self) -> str:
        """Return the raw API key strictly for in-process provider SDK auth."""
        return self._secret

    def __repr__(self) -> str:
        return (
            f"ResolvedCredential(provider={self.provider!r}, "
            f"source={self.source!r}, secret='[REDACTED]')"
        )

    def __str__(self) -> str:
        return self.__repr__()


@dataclass(frozen=True, slots=True)
class CredentialStatus:
    """Safe, fragment-free credential status for a provider."""

    provider: ProviderId
    configured: bool
    source: Literal["env", "keyring", "none"]
    env_var: str
    backend_path: str | None
    backend_approved: bool
    note: str | None = None


def _default_hidden_prompt(prompt: str) -> str:
    if not sys.stdin.isatty():
        raise CredentialError(
            "Hidden API key prompt requires an interactive TTY.",
            code="missing_credentials",
            hint="Set the provider environment variable in non-interactive/CI environments.",
        )
    return getpass.getpass(prompt)


def store_credential(
    provider: ProviderId,
    secret: str,
    *,
    keyring_module: Any | None = None,
) -> str:
    """Persist a provider API key into a verified, allowlisted OS keyring backend."""
    cleaned = secret.strip()
    if not cleaned:
        raise CredentialError("API key must not be empty.", code="invalid_credentials")

    status = verify_keyring_backend(keyring_module=keyring_module, raise_on_unapproved=True)
    kr = _load_keyring_module(keyring_module)
    service = keyring_service_name(provider)
    try:
        kr.set_password(service, KEYRING_ACCOUNT, cleaned)
    except Exception as exc:
        raise CredentialError(
            f"Failed to save '{provider}' API key into OS keyring: {exc}",
            code="keyring_write_failed",
            hint="Ensure your OS keyring is unlocked, or set the provider env var instead.",
        ) from exc
    return status.backend_path or "os-keyring"


def remove_credential(
    provider: ProviderId,
    *,
    keyring_module: Any | None = None,
) -> bool:
    """Delete a locally stored provider key from the verified OS keyring."""
    verify_keyring_backend(keyring_module=keyring_module, raise_on_unapproved=True)
    kr = _load_keyring_module(keyring_module)
    service = keyring_service_name(provider)
    try:
        existing = kr.get_password(service, KEYRING_ACCOUNT)
        if existing is None:
            return False
        kr.delete_password(service, KEYRING_ACCOUNT)
        return True
    except Exception as exc:
        raise CredentialError(
            f"Failed to remove '{provider}' API key from OS keyring: {exc}",
            code="keyring_delete_failed",
        ) from exc


def inspect_credential_status(
    provider: ProviderId,
    *,
    env: Mapping[str, str] | None = None,
    keyring_module: Any | None = None,
) -> CredentialStatus:
    """Inspect credential availability without revealing any key fragments."""
    source_env = os.environ if env is None else env
    env_var = PROVIDER_ENV_VARS[provider]
    backend_status = verify_keyring_backend(
        keyring_module=keyring_module,
        raise_on_unapproved=False,
    )

    note: str | None = None
    if provider == "gemini" and not source_env.get(env_var) and source_env.get("GOOGLE_API_KEY"):
        note = (
            "GOOGLE_API_KEY is set, but Tracewise requires GEMINI_API_KEY explicitly to avoid "
            "ambiguous key selection."
        )

    if (source_env.get(env_var) or "").strip():
        return CredentialStatus(
            provider=provider,
            configured=True,
            source="env",
            env_var=env_var,
            backend_path=backend_status.backend_path,
            backend_approved=backend_status.approved,
            note=note,
        )

    if backend_status.approved:
        kr = _load_keyring_module(keyring_module)
        try:
            stored = kr.get_password(keyring_service_name(provider), KEYRING_ACCOUNT)
        except Exception as exc:
            return CredentialStatus(
                provider=provider,
                configured=False,
                source="none",
                env_var=env_var,
                backend_path=backend_status.backend_path,
                backend_approved=False,
                note=f"OS keyring locked or unreadable: {exc}",
            )
        if stored:
            return CredentialStatus(
                provider=provider,
                configured=True,
                source="keyring",
                env_var=env_var,
                backend_path=backend_status.backend_path,
                backend_approved=True,
                note=note,
            )

    return CredentialStatus(
        provider=provider,
        configured=False,
        source="none",
        env_var=env_var,
        backend_path=backend_status.backend_path,
        backend_approved=backend_status.approved,
        note=note or (None if backend_status.approved else backend_status.reason),
    )


def resolve_credential(
    provider: ProviderId,
    *,
    allow_one_shot: bool = False,
    prompt_fn: Callable[[str], str] | None = None,
    env: Mapping[str, str] | None = None,
    keyring_module: Any | None = None,
) -> ResolvedCredential:
    """Resolve provider API key via env -> allowlisted OS keyring -> one-shot prompt."""
    source_env = os.environ if env is None else env
    env_var = PROVIDER_ENV_VARS[provider]

    env_val = (source_env.get(env_var) or "").strip()
    if env_val:
        return ResolvedCredential(provider=provider, source="env", secret=env_val)

    if provider == "gemini" and (source_env.get("GOOGLE_API_KEY") or "").strip():
        raise CredentialError(
            "GOOGLE_API_KEY is set, but Tracewise requires GEMINI_API_KEY explicitly.",
            code="ambiguous_credentials",
            hint=(
                "Export GEMINI_API_KEY (using a restricted/scoped Gemini key) or store it via "
                "`tracewise ai auth add gemini`."
            ),
        )

    backend_status = verify_keyring_backend(
        keyring_module=keyring_module,
        raise_on_unapproved=False,
    )
    if backend_status.approved:
        kr = _load_keyring_module(keyring_module)
        try:
            stored = kr.get_password(keyring_service_name(provider), KEYRING_ACCOUNT)
        except Exception as exc:
            if not allow_one_shot:
                raise CredentialError(
                    f"Unable to read '{provider}' API key from OS keyring: {exc}",
                    code="keyring_locked",
                    hint=f"Unlock your OS keyring, set {env_var}, or pass --allow-one-shot-key.",
                ) from exc
            stored = None
        if stored and stored.strip():
            return ResolvedCredential(provider=provider, source="keyring", secret=stored)

    if allow_one_shot:
        ask = prompt_fn or _default_hidden_prompt
        entered = ask(f"Enter {provider} API key (used in memory for this run only): ")
        return ResolvedCredential(provider=provider, source="one_shot", secret=entered)

    hint = (
        f"Set {env_var}, run `tracewise ai auth add --provider {provider}`, "
        "or pass --allow-one-shot-key in an interactive terminal."
    )
    if not backend_status.approved:
        hint = f"{backend_status.reason} Set {env_var} or pass --allow-one-shot-key."
    raise CredentialError(
        f"No API key found for provider '{provider}'.",
        code="missing_credentials",
        hint=hint,
    )
