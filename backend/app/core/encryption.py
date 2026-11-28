"""Authenticated encryption for provider credentials (Fernet / AES-128-CBC+HMAC).

- Keys live outside the database (environment).
- Multiple keys are supported for rotation: the first key encrypts new values,
  every key can decrypt old ones.
- Decrypted secrets are never logged and never returned by the API.
"""
from __future__ import annotations

from typing import List

from cryptography.fernet import Fernet, InvalidToken, MultiFernet

from app.core.config import settings


class EncryptionError(RuntimeError):
    """Raised when a secret cannot be encrypted/decrypted."""


class CredentialCipher:
    def __init__(self, keys: List[str] | None = None) -> None:
        raw = keys or settings.fernet_keys
        if not raw:
            raise EncryptionError("No encryption key configured")
        try:
            self._fernets = [Fernet(k.encode() if isinstance(k, str) else k) for k in raw]
        except (ValueError, TypeError) as exc:  # malformed key
            raise EncryptionError("Invalid ENCRYPTION_KEY: must be a urlsafe base64 32-byte key") from exc
        self._multi = MultiFernet(self._fernets)

    def encrypt(self, plaintext: str) -> str:
        if plaintext is None:
            raise EncryptionError("Cannot encrypt None")
        return self._multi.encrypt(plaintext.encode("utf-8")).decode("ascii")

    def decrypt(self, token: str) -> str:
        try:
            return self._multi.decrypt(token.encode("ascii")).decode("utf-8")
        except (InvalidToken, ValueError) as exc:
            raise EncryptionError("Stored credential cannot be decrypted with the configured keys") from exc

    def rotate(self, token: str) -> str:
        """Re-encrypt with the primary key (used after a key rotation)."""
        return self.encrypt(self.decrypt(token))

    @staticmethod
    def mask(secret: str | None) -> str:
        """Non-reversible display value: never exposes the real credential."""
        if not secret:
            return ""
        if len(secret) <= 8:
            return "*" * len(secret)
        return f"{secret[:3]}{'*' * 8}{secret[-4:]}"


_cipher: CredentialCipher | None = None


def get_cipher() -> CredentialCipher:
    global _cipher
    if _cipher is None:
        _cipher = CredentialCipher()
    return _cipher


def reset_cipher() -> None:
    """Test helper: force re-reading of keys."""
    global _cipher
    _cipher = None
