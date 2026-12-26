"""Configurable owner-only HTTP Basic access control.

The middleware is opt-in: APP_ACCESS_MODE=private protects the dashboard,
static assets and every API route except the process-health endpoint. It fails
closed when private mode is misconfigured. No credentials are stored in code.
"""
from __future__ import annotations

import base64
import binascii
import hmac
import os
import math
import time
from collections import deque
from threading import Lock


_HEALTH_PATH = "/api/v1/health"
_REALM = b'Basic realm="Crypto Live Data Network", charset="UTF-8"'
_AUTH_REQUIRED = b'{"detail":"Authentication required."}'
_ACCESS_CONFIG_ERROR = b'{"detail":"Private access mode is misconfigured; configure a strong APP_ACCESS_PASSWORD."}'
_AUTH_RATE_LIMITED = b'{"detail":"Too many failed authentication attempts. Retry later."}'
_MAX_FAILED_AUTH_ATTEMPTS = 5
_FAILED_AUTH_WINDOW_SECONDS = 60.0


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
        if mode == "public":
            await self.app(scope, receive, send)
            return
        if mode != "private":
            await self._respond(send, 503, _ACCESS_CONFIG_ERROR)
            return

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
        await self.app(scope, receive, send)
