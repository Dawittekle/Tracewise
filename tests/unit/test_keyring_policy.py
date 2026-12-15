"""Unit tests for fail-closed OS keyring backend allowlist verification."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from tracewise.core.errors import CredentialError
from tracewise.credentials.policy import verify_keyring_backend


def _fake_keyring(module_name: str, class_name: str, priority: float = 5.0) -> SimpleNamespace:
    backend_cls = type(class_name, (), {"__module__": module_name, "priority": priority})
    backend = backend_cls()
    return SimpleNamespace(get_keyring=lambda: backend)


@pytest.mark.unit
@pytest.mark.parametrize(
    ("module_name", "class_name"),
    [
        ("keyring.backends.macOS", "Keyring"),
        ("keyring.backends.SecretService", "Keyring"),
        ("keyring.backends.kwallet", "DBusKeyring"),
        ("keyring.backends.kwallet", "DBusKeyringKWallet4"),
        ("keyring.backends.Windows", "WinVaultKeyring"),
    ],
)
def test_approved_os_keyring_backends_pass(module_name: str, class_name: str) -> None:
    kr = _fake_keyring(module_name, class_name, priority=5.0)
    status = verify_keyring_backend(keyring_module=kr, raise_on_unapproved=True)
    assert status.available is True
    assert status.approved is True
    assert status.backend_path == f"{module_name}.{class_name}"


@pytest.mark.unit
@pytest.mark.parametrize(
    ("module_name", "class_name", "priority"),
    [
        ("keyring.backends.fail", "Keyring", 0.0),
        ("keyring.backends.null", "Keyring", -1.0),
        ("keyrings.alt.file", "PlaintextKeyring", 0.5),
        ("keyrings.alt.file", "EncryptedKeyring", 0.6),
        ("keyring.backends.chainer", "ChainerBackend", 10.0),
        ("keyring.backends.SecretService", "Keyring", 0.0),
    ],
)
def test_unapproved_or_zero_priority_backends_fail_closed(
    module_name: str, class_name: str, priority: float
) -> None:
    kr = _fake_keyring(module_name, class_name, priority=priority)
    with pytest.raises(CredentialError):
        verify_keyring_backend(keyring_module=kr, raise_on_unapproved=True)

    status = verify_keyring_backend(keyring_module=kr, raise_on_unapproved=False)
    assert status.approved is False
