"""Unit tests for BYOK credential resolution order, redaction, and keyring CRUD."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from tracewise.core.errors import CredentialError
from tracewise.credentials.resolver import (
    inspect_credential_status,
    keyring_service_name,
    remove_credential,
    resolve_credential,
    store_credential,
)


def _memory_approved_keyring() -> tuple[SimpleNamespace, dict[tuple[str, str], str]]:
    store: dict[tuple[str, str], str] = {}
    backend_cls = type(
        "Keyring",
        (),
        {"__module__": "keyring.backends.SecretService", "priority": 5.0},
    )
    backend = backend_cls()

    def get_password(service: str, account: str) -> str | None:
        return store.get((service, account))

    def set_password(service: str, account: str, secret: str) -> None:
        store[(service, account)] = secret

    def delete_password(service: str, account: str) -> None:
        if (service, account) not in store:
            raise KeyError("missing")
        del store[(service, account)]

    kr = SimpleNamespace(
        get_keyring=lambda: backend,
        get_password=get_password,
        set_password=set_password,
        delete_password=delete_password,
    )
    return kr, store


@pytest.mark.unit
def test_credential_resolution_prefers_env_then_keyring_then_one_shot() -> None:
    kr, store = _memory_approved_keyring()
    store[(keyring_service_name("openai"), "default")] = "sk-keyring-secret-123456"

    # 1. Env wins over keyring
    cred_env = resolve_credential(
        "openai",
        env={"OPENAI_API_KEY": "sk-env-secret-999999"},
        keyring_module=kr,
    )
    assert cred_env.source == "env"
    assert cred_env.get_secret_value() == "sk-env-secret-999999"
    assert "sk-env-secret" not in repr(cred_env)
    assert "sk-env-secret" not in str(cred_env)

    # 2. Keyring used when env missing
    cred_kr = resolve_credential("openai", env={}, keyring_module=kr)
    assert cred_kr.source == "keyring"
    assert cred_kr.get_secret_value() == "sk-keyring-secret-123456"

    # 3. One-shot prompt used when allowed and both env & keyring absent
    one_shot_key = "AIza" + "OneShotKey" + "1234567890123456"
    cred_one = resolve_credential(
        "gemini",
        allow_one_shot=True,
        prompt_fn=lambda _prompt: one_shot_key,
        env={},
        keyring_module=kr,
    )
    assert cred_one.source == "one_shot"
    assert cred_one.get_secret_value() == one_shot_key


@pytest.mark.unit
def test_store_inspect_and_remove_keyring_credential() -> None:
    kr, _store = _memory_approved_keyring()

    ant_key = "sk-ant-" + "testkey-" + "12345678901234"
    backend_path = store_credential("anthropic", ant_key, keyring_module=kr)
    assert backend_path == "keyring.backends.SecretService.Keyring"

    status = inspect_credential_status("anthropic", env={}, keyring_module=kr)
    assert status.configured is True
    assert status.source == "keyring"
    assert status.backend_approved is True

    assert remove_credential("anthropic", keyring_module=kr) is True
    assert remove_credential("anthropic", keyring_module=kr) is False

    with pytest.raises(CredentialError):
        resolve_credential("anthropic", env={}, keyring_module=kr)
