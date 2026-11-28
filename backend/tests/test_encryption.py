import base64

import pytest
from cryptography.fernet import Fernet

from app.core.encryption import CredentialCipher, EncryptionError


def test_roundtrip_and_mask():
    cipher = CredentialCipher([Fernet.generate_key().decode()])
    token = cipher.encrypt("sk-super-secret-value-123")
    assert token != "sk-super-secret-value-123"
    assert cipher.decrypt(token) == "sk-super-secret-value-123"
    masked = CredentialCipher.mask("sk-super-secret-value-123")
    assert "super-secret" not in masked
    assert masked.startswith("sk-")


def test_rotation_with_two_keys():
    old_key = Fernet.generate_key().decode()
    new_key = Fernet.generate_key().decode()
    old_cipher = CredentialCipher([old_key])
    token = old_cipher.encrypt("key-to-rotate")

    rotated_cipher = CredentialCipher([new_key, old_key])
    assert rotated_cipher.decrypt(token) == "key-to-rotate"
    reencrypted = rotated_cipher.rotate(token)
    # The re-encrypted value no longer needs the old key.
    assert CredentialCipher([new_key]).decrypt(reencrypted) == "key-to-rotate"


def test_wrong_key_raises():
    cipher = CredentialCipher([Fernet.generate_key().decode()])
    token = cipher.encrypt("value")
    other = CredentialCipher([Fernet.generate_key().decode()])
    with pytest.raises(EncryptionError):
        other.decrypt(token)


def test_invalid_key_rejected():
    with pytest.raises(EncryptionError):
        CredentialCipher(["not-a-valid-fernet-key"])
