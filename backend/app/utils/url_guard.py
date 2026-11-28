"""SSRF guard for user-supplied provider endpoints."""
from __future__ import annotations

import ipaddress
from urllib.parse import urlparse

from app.core.config import settings
from app.core.errors import ValidationError

BLOCKED_HOSTS = {"metadata.google.internal", "metadata", "169.254.169.254", "0.0.0.0"}


def _is_private(host: str) -> bool:
    """Classify a host without a blocking DNS lookup.

    IP literals are checked directly. Hostnames are treated as internal when they
    are single-label (``redis``, ``metadata``) or use an internal suffix; public
    dotted hostnames are allowed. This keeps validation fast and offline-safe
    while still blocking the obvious internal targets.
    """
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        lowered = host.lower().rstrip(".")
        if "." not in lowered:
            return True  # single-label name resolves inside the deployment network
        if lowered.endswith((".local", ".internal", ".localdomain", ".svc", ".cluster.local")):
            return True
        return False
    return ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved


def validate_base_url(url: str, *, is_local_provider: bool = False) -> str:
    """Validate and normalize a provider base URL.

    Localhost means the *backend* machine. Private ranges are refused unless the
    operator explicitly enables them, so a hosted deployment cannot be used to
    probe the internal network.
    """
    if not url:
        raise ValidationError("Base URL is required")
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https"):
        raise ValidationError("Base URL must start with http:// or https://")
    host = (parsed.hostname or "").lower()
    if not host:
        raise ValidationError("Base URL must include a host")
    if host in BLOCKED_HOSTS:
        raise ValidationError("This host is not allowed")
    if parsed.username or parsed.password:
        raise ValidationError("Credentials must not be embedded in the base URL")

    loopback = host in ("localhost", "127.0.0.1", "::1", "host.docker.internal")
    if loopback:
        if not settings.ALLOW_LOCAL_PROVIDERS:
            raise ValidationError("Local provider endpoints are disabled on this deployment")
        return url.rstrip("/")

    if _is_private(host):
        if host in settings.allowed_private_hosts:
            return url.rstrip("/")
        if not (settings.ALLOW_PRIVATE_NETWORK_PROVIDERS or (is_local_provider and settings.ALLOW_LOCAL_PROVIDERS)):
            raise ValidationError(
                "Private network endpoints are not allowed. Use a public endpoint, or ask the "
                "administrator to allow this host."
            )
    return url.rstrip("/")
