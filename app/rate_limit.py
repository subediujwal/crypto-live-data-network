"""Small process-local sliding-window limits for upstream-expensive API routes.

This is a defence-in-depth request guard, not a distributed quota service.
State is bounded and resets on process restart; multi-instance deployments
need a shared store or gateway-level limiter before relying on global limits.
"""
from __future__ import annotations

from collections import OrderedDict, deque
from dataclasses import dataclass
import json
import math
import threading
import time
from typing import Callable
from urllib.parse import parse_qs


@dataclass(frozen=True)
class RateLimitRule:
    name: str
    path: str
    limit: int
    window_seconds: int
    methods: tuple[str, ...] = ("GET",)
    exact: bool = False
    query_requires: tuple[str, str] | None = None

    def matches(self, path: str, method: str, query_string: bytes = b"") -> bool:
        if method.upper() not in self.methods:
            return False
        if not (path == self.path if self.exact else path.startswith(self.path)):
            return False
        if self.query_requires is not None:
            key, expected = self.query_requires
            try:
                values = parse_qs(query_string.decode("ascii", errors="ignore")).get(key, [])
            except ValueError:
                return False
            if expected.lower() == "true":
                matched = any(value.lower() in {"true", "1", "yes", "on"} for value in values)
            else:
                matched = any(value.lower() == expected.lower() for value in values)
            if not matched:
                return False
        return True


DEFAULT_RATE_LIMIT_RULES = (
    RateLimitRule("coin-research", "/api/v1/coin-research/", 6, 60),
    RateLimitRule("research-summary", "/api/v1/research/summary/", 6, 60),
    RateLimitRule("futures-research", "/api/v1/research/binance-futures/", 6, 60),
    RateLimitRule("multi-timeframe-analysis", "/api/v1/analysis/multi-timeframe/", 6, 60),
    RateLimitRule("assistant-market", "/assistant/market/", 6, 60),
    RateLimitRule("hourly-research-force-refresh", "/api/v1/research/hourly/latest", 1, 60, exact=True, query_requires=("force", "true")),
    RateLimitRule("top-10000-snapshot", "/api/v1/coins/top-market-cap-10000", 2, 60, exact=True),
    RateLimitRule("top-10000-snapshot", "/api/v1/coins/top-market-cap-1000", 2, 60, exact=True),
    RateLimitRule("top-10000-refresh-status", "/api/v1/coins/top-market-cap-10000/status", 30, 60, exact=True),
    RateLimitRule("top-10000-refresh-trigger", "/api/v1/coins/top-market-cap-10000/refresh", 1, 300, methods=("POST",), exact=True),
)


class EndpointRateLimitMiddleware:
    """Apply bounded per-client sliding-window limits to selected expensive routes."""

    def __init__(
        self,
        app,
        *,
        rules: tuple[RateLimitRule, ...] = DEFAULT_RATE_LIMIT_RULES,
        clock: Callable[[], float] = time.monotonic,
        max_clients: int = 4096,
    ):
        self.app = app
        self.rules = tuple(rules)
        self.clock = clock
        self.max_clients = max(1, int(max_clients))
        self._events: OrderedDict[tuple[str, str], deque[float]] = OrderedDict()
        self._lock = threading.Lock()

    @staticmethod
    def _client_key(scope) -> str:
        client = scope.get("client")
        if isinstance(client, (tuple, list)) and client:
            host = str(client[0]).strip()
            if host:
                return host[:128]
        return "unknown-client"

    def _rule_for(self, path: str, method: str, query_string: bytes = b"") -> RateLimitRule | None:
        return next((rule for rule in self.rules if rule.matches(path, method, query_string)), None)

    def _consume(self, client: str, rule: RateLimitRule) -> tuple[bool, int]:
        now = self.clock()
        key = (client, rule.name)
        with self._lock:
            events = self._events.get(key)
            if events is None:
                if len(self._events) >= self.max_clients:
                    self._events.popitem(last=False)
                events = deque()
                self._events[key] = events
            else:
                self._events.move_to_end(key)

            cutoff = now - rule.window_seconds
            while events and events[0] <= cutoff:
                events.popleft()

            if len(events) >= rule.limit:
                retry_after = max(1, math.ceil(events[0] + rule.window_seconds - now))
                return False, retry_after

            events.append(now)
            return True, 0

    async def _reject(self, send, rule: RateLimitRule, retry_after: int) -> None:
        body = json.dumps({
            "detail": "Request rate limit exceeded.",
            "limit": rule.limit,
            "window_seconds": rule.window_seconds,
            "retry_after_seconds": retry_after,
        }, separators=(",", ":")).encode("utf-8")
        await send({
            "type": "http.response.start",
            "status": 429,
            "headers": [
                (b"content-type", b"application/json; charset=utf-8"),
                (b"content-length", str(len(body)).encode("ascii")),
                (b"cache-control", b"no-store"),
                (b"retry-after", str(retry_after).encode("ascii")),
                (b"ratelimit-limit", str(rule.limit).encode("ascii")),
                (b"ratelimit-remaining", b"0"),
            ],
        })
        await send({"type": "http.response.body", "body": body})

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        rule = self._rule_for(scope.get("path", ""), scope.get("method", "GET"), scope.get("query_string", b""))
        if rule is None:
            await self.app(scope, receive, send)
            return

        allowed, retry_after = self._consume(self._client_key(scope), rule)
        if not allowed:
            await self._reject(send, rule, retry_after)
            return

        await self.app(scope, receive, send)
