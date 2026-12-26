"""Enforce public dashboard access and signed owner sessions on privileged routes.

APP_ACCESS_MODE=private retains the legacy site-wide Basic-auth option. In
public mode, scanner and explicitly privileged API routes still require the
separate signed owner session and same-origin protections.
"""
from __future__ import annotations

import base64
import binascii
import hmac
import os
import math
import time
from collections import deque
from contextvars import ContextVar
from threading import Lock
from urllib.parse import parse_qs

from app.scanner_auth import verify_scanner_session


_HEALTH_PATH = "/api/v1/health"
_REALM = b'Basic realm="Crypto Live Data Network", charset="UTF-8"'
_AUTH_REQUIRED = b'{"detail":"Authentication required."}'
_ACCESS_CONFIG_ERROR = b'{"detail":"Private access mode is misconfigured; configure a strong APP_ACCESS_PASSWORD."}'
_AUTH_RATE_LIMITED = b'{"detail":"Too many failed authentication attempts. Retry later."}'
_MAX_FAILED_AUTH_ATTEMPTS = 5
_FAILED_AUTH_WINDOW_SECONDS = 60.0
_OWNER_SESSION_ACTIVE = ContextVar("scanner_owner_session_active", default=False)


def scanner_owner_session_active() -> bool:
    """Return whether the current request passed an owner-auth middleware gate."""
    return bool(_OWNER_SESSION_ACTIVE.get())
_SCANNER_SESSION_COOKIE = "cldn_scanner_session"
_OWNER_AUTH_REQUIRED = b'{"detail":{"error":"scanner_owner_auth_required","message":"Sign in to use owner-only scanner and operations features."}}'
_OWNER_AUTH_CONFIG_ERROR = b'{"detail":{"error":"scanner_owner_auth_not_configured","message":"Owner scanner access is disabled until SCANNER_OWNER_PASSWORD and SCANNER_SESSION_SECRET are configured."}}'


def _owner_only_request(scope) -> bool:
    path = scope.get("path", "")
    method = scope.get("method", "GET").upper()
    if path == "/api/v1/scanner" or path.startswith("/api/v1/scanner/"):
        if path in {
            "/api/v1/scanner/auth/login",
            "/api/v1/scanner/auth/logout",
            "/api/v1/scanner/auth/session",
        }:
            return False
        return True
    if path in {
        "/api/v1/ops/request-budgets",
        "/api/v1/research/universe/scan",
        "/api/v1/research/universe/analyze",
        "/api/v1/coins/top-market-cap-10000/refresh",
    }:
        return True
    if path.startswith("/api/v1/research/binance-futures/") or path.startswith("/api/v1/analysis/analyst/"):
        return True
    if path.startswith("/api/v1/research/hourly/") and method == "GET":
        query = parse_qs(scope.get("query_string", b"").decode("latin-1"))
        return any(value.lower() in {"1", "true", "yes", "on"} for value in query.get("force", []))
    return False


def _scope_header(scope, name: bytes) -> bytes | None:
    return next((value for key, value in scope.get("headers", []) if key.lower() == name), None)


def _owner_cookie(scope) -> str | None:
    raw = _scope_header(scope, b"cookie")
    if not raw:
        return None
    for item in raw.decode("latin-1").split(";"):
        key, separator, value = item.strip().partition("=")
        if separator and key == _SCANNER_SESSION_COOKIE:
            return value
    return None


def _same_origin_mutation(scope) -> bool:
    origin = _scope_header(scope, b"origin")
    host = _scope_header(scope, b"host")
    requested_with = _scope_header(scope, b"x-requested-with")
    fetch_site = (_scope_header(scope, b"sec-fetch-site") or b"").lower()
    if not origin or not host or requested_with != b"XMLHttpRequest" or fetch_site == b"cross-site":
        return False
    try:
        from urllib.parse import urlsplit
        parsed = urlsplit(origin.decode("latin-1"))
        expected_host = host.decode("latin-1").lower()
        return parsed.netloc.lower() == expected_host and (
            parsed.scheme == "https" or (parsed.scheme == "http" and expected_host.startswith(("localhost", "127.0.0.1")))
        )
    except (UnicodeError, ValueError):
        return False


class AccessControlMiddleware:
    """Pure ASGI middleware supporting explicit public or private app access."""

    def __init__(self, app):
        self.app = app
        self._failed_auth_attempts = {}
        self._failed_auth_lock = Lock()

    async def _respond(
        self, send, status: int, body: bytes, *, challenge: bool = False,
        retry_after: int | None = None,
    ):
        headers = [
            (b"content-type", b"application/json; charset=utf-8"),
            (b"content-length", str(len(body)).encode("ascii")),
            (b"cache-control", b"no-store"),
        ]
        if challenge:
            headers.append((b"www-authenticate", _REALM))
        if retry_after is not None:
            headers.append((b"retry-after", str(retry_after).encode("ascii")))
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})

    @staticmethod
    def _authorized(scope, expected_username: str, expected_password: str) -> bool:
        header = next(
            (value for key, value in scope.get("headers", []) if key.lower() == b"authorization"),
            None,
        )
        if not header:
            return False
        scheme, separator, token = header.partition(b" ")
        if not separator or scheme.lower() != b"basic" or not token:
            return False
        try:
            decoded = base64.b64decode(token.strip(), validate=True).decode("utf-8")
        except (binascii.Error, UnicodeDecodeError, ValueError):
            return False
        username, separator, password = decoded.partition(":")
        if not separator:
            return False
        username_ok = hmac.compare_digest(username.encode("utf-8"), expected_username.encode("utf-8"))
        password_ok = hmac.compare_digest(password.encode("utf-8"), expected_password.encode("utf-8"))
        return bool(username_ok & password_ok)

    def _client_identifier(self, scope) -> str:
        client = scope.get("client")
        return str(client[0]) if isinstance(client, (tuple, list)) and client else "unknown"

    def _clear_failed_attempts(self, scope) -> None:
        with self._failed_auth_lock:
            self._failed_auth_attempts.pop(self._client_identifier(scope), None)

    def _record_failed_attempt(self, scope) -> int | None:
        """Return Retry-After once an IP exceeds the failed-login window."""
        identifier = self._client_identifier(scope)
        now = time.monotonic()
        with self._failed_auth_lock:
            # Bound memory by removing expired and empty client buckets.
            for key, attempts in list(self._failed_auth_attempts.items()):
                while attempts and now - attempts[0] >= _FAILED_AUTH_WINDOW_SECONDS:
                    attempts.popleft()
                if not attempts:
                    self._failed_auth_attempts.pop(key, None)
            if identifier not in self._failed_auth_attempts and len(self._failed_auth_attempts) >= 4096:
                self._failed_auth_attempts.pop(next(iter(self._failed_auth_attempts)), None)
            attempts = self._failed_auth_attempts.setdefault(identifier, deque())
            while attempts and now - attempts[0] >= _FAILED_AUTH_WINDOW_SECONDS:
                attempts.popleft()
            if len(attempts) >= _MAX_FAILED_AUTH_ATTEMPTS:
                remaining = _FAILED_AUTH_WINDOW_SECONDS - (now - attempts[0])
                return max(1, math.ceil(remaining))
            attempts.append(now)
        return None

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        if scope.get("path") == _HEALTH_PATH and scope.get("method") == "GET":
            await self.app(scope, receive, send)
            return

        mode = os.getenv("APP_ACCESS_MODE", "public").strip().lower()
        if mode == "private":
            # Preserve the established site-wide Basic-auth mode for existing
            # deployments and tests. A valid Basic credential is the owner gate.
            username = os.getenv("APP_ACCESS_USERNAME", "owner")
            password = os.getenv("APP_ACCESS_PASSWORD", "")
            if not username or ":" in username or len(password) < 16:
                await self._respond(send, 503, _ACCESS_CONFIG_ERROR)
                return
            if not self._authorized(scope, username, password):
                retry_after = self._record_failed_attempt(scope)
                if retry_after is not None:
                    await self._respond(send, 429, _AUTH_RATE_LIMITED, retry_after=retry_after)
                else:
                    await self._respond(send, 401, _AUTH_REQUIRED, challenge=True)
                return
            self._clear_failed_attempts(scope)
            owner_token = _OWNER_SESSION_ACTIVE.set(True)
            try:
                await self.app(scope, receive, send)
            finally:
                _OWNER_SESSION_ACTIVE.reset(owner_token)
            return

        if mode != "public":
            await self._respond(send, 503, _ACCESS_CONFIG_ERROR)
            return

        if _owner_only_request(scope):
            session_secret = os.getenv("SCANNER_SESSION_SECRET", "")
            owner_password = os.getenv("SCANNER_OWNER_PASSWORD", "")
            if len(session_secret) < 32 or len(owner_password) < 16:
                path = scope.get("path", "")
                if path.startswith("/api/v1/analysis/analyst/"):
                    await self._respond(send, 403, b'{"detail":{"error":"analyst_api_requires_private_mode","message":"The five-timeframe analyst API requires owner authentication."}}')
                elif path.startswith("/api/v1/research/hourly/"):
                    await self._respond(send, 403, _OWNER_AUTH_CONFIG_ERROR)
                else:
                    await self._respond(send, 404, _OWNER_AUTH_CONFIG_ERROR)
                return
            if not verify_scanner_session(_owner_cookie(scope), secret=session_secret):
                await self._respond(send, 401, _OWNER_AUTH_REQUIRED)
                return
            if scope.get("method", "GET").upper() in {"POST", "PUT", "PATCH", "DELETE"} and not _same_origin_mutation(scope):
                await self._respond(send, 403, b'{"detail":"Same-origin owner action verification failed."}')
                return
            owner_token = _OWNER_SESSION_ACTIVE.set(True)
            try:
                await self.app(scope, receive, send)
            finally:
                _OWNER_SESSION_ACTIVE.reset(owner_token)
            return

        await self.app(scope, receive, send)
