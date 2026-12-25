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
import threading
import time
from collections import deque


_HEALTH_PATH = "/api/v1/health"
_REALM = b'Basic realm="Crypto Live Data Network", charset="UTF-8"'
_AUTH_REQUIRED = b'{"detail":"Authentication required."}'
_ACCESS_CONFIG_ERROR = b'{"detail":"Private access mode is misconfigured; configure a strong APP_ACCESS_PASSWORD."}'
_AUTH_RATE_LIMITED = b'{"detail":"Too many failed authentication attempts. Try again later."}'
_AUTH_FAILURE_LIMIT = 8
_AUTH_FAILURE_WINDOW_SECONDS = 60
_AUTH_FAILURE_MAX_CLIENTS = 2048


class AccessControlMiddleware:
    """Pure ASGI middleware supporting explicit public or private app access."""

    def __init__(self, app):
        self.app = app
        self._auth_failures: dict[str, deque[float]] = {}
        self._auth_failure_lock = threading.Lock()

    @staticmethod
    def _client_key(scope) -> str:
        # Trust the ASGI peer address only; never trust user-supplied X-Forwarded-For.
        client = scope.get("client")
        if isinstance(client, (tuple, list)) and client and isinstance(client[0], str):
            return client[0][:128]
        return "unknown-client"

    def _reserve_auth_attempt(self, client_key: str, now: float) -> int | None:
        cutoff = now - _AUTH_FAILURE_WINDOW_SECONDS
        with self._auth_failure_lock:
            # Bound memory even if requests arrive from many distinct peer addresses.
            if client_key not in self._auth_failures and len(self._auth_failures) >= _AUTH_FAILURE_MAX_CLIENTS:
                oldest_key = min(self._auth_failures, key=lambda key: self._auth_failures[key][-1])
                self._auth_failures.pop(oldest_key, None)
            attempts = self._auth_failures.setdefault(client_key, deque())
            while attempts and attempts[0] <= cutoff:
                attempts.popleft()
            if not attempts:
                self._auth_failures.pop(client_key, None)
                attempts = self._auth_failures.setdefault(client_key, deque())
            if len(attempts) >= _AUTH_FAILURE_LIMIT:
                return max(1, int(attempts[0] + _AUTH_FAILURE_WINDOW_SECONDS - now + 0.999))
            attempts.append(now)
            return None

    def _clear_auth_failures(self, client_key: str) -> None:
        with self._auth_failure_lock:
            self._auth_failures.pop(client_key, None)

    async def _respond(self, send, status: int, body: bytes, *, challenge: bool = False, retry_after: int | None = None):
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
        client_key = self._client_key(scope)
        retry_after = self._reserve_auth_attempt(client_key, time.monotonic())
        if retry_after is not None:
            await self._respond(send, 429, _AUTH_RATE_LIMITED, retry_after=retry_after)
            return
        if not self._authorized(scope, username, password):
            await self._respond(send, 401, _AUTH_REQUIRED, challenge=True)
            return
        self._clear_auth_failures(client_key)
        await self.app(scope, receive, send)
