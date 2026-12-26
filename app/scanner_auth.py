"""Signed, short-lived scanner-owner session primitives.

These helpers are deliberately transport-agnostic. They are wired into the
FastAPI owner-session middleware and login endpoints, with endpoint-level tests.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time


_MIN_SECRET_LENGTH = 32
_DEFAULT_TTL_SECONDS = 30 * 60
_MAX_TTL_SECONDS = 60 * 60 * 8


class ScannerAuthConfigurationError(RuntimeError):
    """Raised when scanner-owner authentication is not safely configured."""


def _b64url_encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _b64url_decode(value: str) -> bytes:
    if not value or any(char not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_" for char in value):
        raise ValueError("invalid token encoding")
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _session_secret(secret: str | None = None) -> bytes:
    configured = os.getenv("SCANNER_SESSION_SECRET", "") if secret is None else secret
    if not isinstance(configured, str) or len(configured) < _MIN_SECRET_LENGTH:
        raise ScannerAuthConfigurationError(
            "Scanner sessions are disabled until SCANNER_SESSION_SECRET contains at least 32 characters."
        )
    return configured.encode("utf-8")


def create_scanner_session(
    *,
    secret: str | None = None,
    now: int | None = None,
    ttl_seconds: int = _DEFAULT_TTL_SECONDS,
) -> str:
    """Create an authenticated, expiring, URL-safe HMAC-SHA256 session token."""
    key = _session_secret(secret)
    if isinstance(ttl_seconds, bool) or not isinstance(ttl_seconds, int) or not 1 <= ttl_seconds <= _MAX_TTL_SECONDS:
        raise ValueError("session lifetime must be between 1 second and 8 hours")
    issued_at = int(time.time()) if now is None else int(now)
    payload = json.dumps(
        {"iat": issued_at, "exp": issued_at + ttl_seconds, "v": 1},
        separators=(",", ":"), sort_keys=True,
    ).encode("utf-8")
    encoded = _b64url_encode(payload)
    signature = hmac.new(key, encoded.encode("ascii"), hashlib.sha256).digest()
    return encoded + "." + _b64url_encode(signature)


def verify_scanner_session(
    token: str | None,
    *,
    secret: str | None = None,
    now: int | None = None,
) -> bool:
    """Return False for every malformed, tampered, unsupported, or expired token."""
    try:
        key = _session_secret(secret)
        if not isinstance(token, str) or len(token) > 2048 or token.count(".") != 1:
            return False
        encoded, supplied_signature = token.split(".", 1)
        expected_signature = hmac.new(key, encoded.encode("ascii"), hashlib.sha256).digest()
        actual_signature = _b64url_decode(supplied_signature)
        if not hmac.compare_digest(expected_signature, actual_signature):
            return False
        payload = json.loads(_b64url_decode(encoded).decode("utf-8"))
        if not isinstance(payload, dict) or set(payload) != {"iat", "exp", "v"}:
            return False
        issued_at, expires_at, version = payload["iat"], payload["exp"], payload["v"]
        if any(isinstance(value, bool) or not isinstance(value, int) for value in (issued_at, expires_at, version)):
            return False
        current = int(time.time()) if now is None else int(now)
        if version != 1 or issued_at > current or expires_at <= current:
            return False
        if expires_at <= issued_at or expires_at - issued_at > _MAX_TTL_SECONDS:
            return False
        return True
    except (ScannerAuthConfigurationError, ValueError, TypeError, UnicodeError, json.JSONDecodeError, OverflowError):
        return False


def verify_scanner_owner_password(candidate: str | None) -> bool:
    """Compare the submitted password to the configured owner secret in constant time."""
    expected = os.getenv("SCANNER_OWNER_PASSWORD", "")
    if len(expected) < 16 or not isinstance(candidate, str):
        return False
    return hmac.compare_digest(candidate.encode("utf-8"), expected.encode("utf-8"))
