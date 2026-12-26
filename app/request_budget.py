"""Process-local global request budgets for selected expensive API routes.

Budgets are shared across all visitors on this application process. They are a
coarse abuse/cost guard, not a distributed quota.

Setting CLIENT_IP_HEADER (for example ``cf-connecting-ip``) also caps each
client at half of every public budget. Name only a header that the hosting edge
overwrites; a header that callers can set lets them dodge the client cap. The
shared cap still applies. Unset, missing or invalid values use the shared cap only.
"""
from __future__ import annotations

from collections import OrderedDict, deque
from dataclasses import dataclass
import ipaddress
import json
import math
import os
import threading
import time
from typing import Callable


@dataclass(frozen=True)
class GlobalRequestBudgetRule:
    name: str
    path: str
    limit: int
    window_seconds: int
    methods: tuple[str, ...] = ("GET",)
    exact: bool = False
    private_only: bool = False

    def matches(self, path: str, method: str) -> bool:
        if method.upper() not in self.methods:
            return False
        return path == self.path if self.exact else path.startswith(self.path)


# Rules with the same name share one budget. Analysis routes intentionally share
# a single allowance because they consume overlapping candle/trade resources.
DEFAULT_GLOBAL_REQUEST_BUDGETS = (
    GlobalRequestBudgetRule("coin-research", "/api/v1/coin-research/", 6, 60),
    GlobalRequestBudgetRule("futures-research", "/api/v1/research/binance-futures/", 12, 60),
    GlobalRequestBudgetRule("market-signal", "/api/v1/analysis/signal/", 6, 60),
    GlobalRequestBudgetRule("analysis-candles", "/api/v1/analysis/binance/", 30, 60),
    GlobalRequestBudgetRule("analysis-candles", "/api/v1/analysis/multi-timeframe/", 30, 60),
    GlobalRequestBudgetRule("analysis-candles", "/api/v1/research/summary/", 30, 60),
    GlobalRequestBudgetRule("analyst-report", "/api/v1/analysis/analyst/", 3, 60, private_only=True),
    GlobalRequestBudgetRule("analysis-candles", "/assistant/market/", 30, 60),
    GlobalRequestBudgetRule("market-data", "/api/v1/candles/", 120, 60),
    GlobalRequestBudgetRule("market-data", "/api/v1/prices/", 120, 60),
    GlobalRequestBudgetRule("market-data", "/api/v1/stats/", 120, 60),
    GlobalRequestBudgetRule("market-data", "/api/v1/last-trade/", 120, 60),
    GlobalRequestBudgetRule("market-data", "/api/v1/market/", 120, 60),
    GlobalRequestBudgetRule("coin-directory-search", "/api/v1/coins", 60, 60, exact=True),
    GlobalRequestBudgetRule("coinpaprika-top100", "/api/v1/coins/top-market-cap", 12, 60, exact=True),
)


MAX_TRACKED_CLIENT_WINDOWS = 4096


def client_key(scope) -> str | None:
    """Return the client address from the configured edge header, or None."""
    name = os.getenv("CLIENT_IP_HEADER", "").strip().lower().encode("ascii", "ignore")
    if not name:
        return None
    values = [value for key, value in scope.get("headers", []) if key.lower() == name]
    if len(values) != 1:
        return None
    try:
        address = ipaddress.ip_address(values[0].decode("ascii").strip())
    except (UnicodeDecodeError, ValueError):
        return None
    if address.version == 6:
        if address.ipv4_mapped:
            return str(address.ipv4_mapped)
        # One subscriber usually holds a whole /64.
        return str(ipaddress.ip_network((address, 64), strict=False))
    return str(address)


class GlobalRequestBudgetMiddleware:
    """Enforce bounded sliding-window budgets shared by all visitors."""

    def __init__(
        self,
        app,
        *,
        rules: tuple[GlobalRequestBudgetRule, ...] = DEFAULT_GLOBAL_REQUEST_BUDGETS,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.app = app
        self.rules = tuple(rules)
        self.clock = clock
        # Fixed route-name keys keep state bounded. Duplicate names share a bucket.
        self._events = {rule.name: deque() for rule in self.rules}
        self._rules_by_name = {}
        for rule in self.rules:
            existing = self._rules_by_name.get(rule.name)
            if existing and (existing.limit, existing.window_seconds) != (rule.limit, rule.window_seconds):
                raise ValueError(f"Rules sharing budget {rule.name!r} must use the same limit and window.")
            self._rules_by_name[rule.name] = rule
        self._allowed_total = {name: 0 for name in self._events}
        self._rejected_total = {name: 0 for name in self._events}
        self._client_events = OrderedDict()
        self._lock = threading.Lock()

    def _rule_for(self, path: str, method: str) -> GlobalRequestBudgetRule | None:
        private_mode = os.getenv("APP_ACCESS_MODE", "public").strip().lower() == "private"
        return next((rule for rule in self.rules if rule.matches(path, method) and (not rule.private_only or private_mode)), None)

    def _consume(self, rule: GlobalRequestBudgetRule, client: str | None = None) -> tuple[bool, int, int]:
        now = self.clock()
        with self._lock:
            events = self._events[rule.name]
            cutoff = now - rule.window_seconds
            while events and events[0] <= cutoff:
                events.popleft()

            if len(events) >= rule.limit:
                self._rejected_total[rule.name] += 1
                retry_after = max(1, math.ceil(events[0] + rule.window_seconds - now))
                return False, retry_after, 0

            if client is not None:
                own = self._client_window(rule, client, cutoff)
                if len(own) >= self._client_limit(rule):
                    self._rejected_total[rule.name] += 1
                    return False, max(1, math.ceil(own[0] + rule.window_seconds - now)), 0
                own.append(now)

            events.append(now)
            self._allowed_total[rule.name] += 1
            return True, 0, max(0, rule.limit - len(events))

    @staticmethod
    def _client_limit(rule: GlobalRequestBudgetRule) -> int:
        return max(1, rule.limit // 2)

    def _client_window(self, rule: GlobalRequestBudgetRule, client: str, cutoff: float) -> deque:
        """Return this client's pruned window; the caller holds the lock."""
        key = (rule.name, client)
        events = self._client_events.setdefault(key, deque())
        self._client_events.move_to_end(key)
        while len(self._client_events) > MAX_TRACKED_CLIENT_WINDOWS:
            self._client_events.popitem(last=False)
        while events and events[0] <= cutoff:
            events.popleft()
        return events

    def snapshot(self) -> dict:
        """Return process-local counters and current-window usage for private diagnostics."""
        now = self.clock()
        with self._lock:
            budgets = {}
            for name, events in self._events.items():
                rule = self._rules_by_name[name]
                cutoff = now - rule.window_seconds
                while events and events[0] <= cutoff:
                    events.popleft()
                budgets[name] = {
                    "limit": rule.limit,
                    "window_seconds": rule.window_seconds,
                    "requests_in_window": len(events),
                    "allowed_total": self._allowed_total[name],
                    "rejected_total": self._rejected_total[name],
                }
            return {
                "scope": "all_visitors_on_this_instance",
                "process_local": True,
                "budgets": budgets,
            }

    async def _reject(self, send, rule: GlobalRequestBudgetRule, retry_after: int, *, per_client: bool = False) -> None:
        limit = self._client_limit(rule) if per_client else rule.limit
        body = json.dumps({
            "detail": "Client request budget exceeded." if per_client else "Shared request budget exceeded.",
            "budget": rule.name,
            "scope": "this_client" if per_client else "all_visitors_on_this_instance",
            "limit": limit,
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
                (b"ratelimit-limit", str(limit).encode("ascii")),
                (b"ratelimit-remaining", b"0"),
                (b"ratelimit-reset", str(retry_after).encode("ascii")),
            ],
        })
        await send({"type": "http.response.body", "body": body})

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        rule = self._rule_for(scope.get("path", ""), scope.get("method", "GET"))
        if rule is None:
            await self.app(scope, receive, send)
            return

        client = None if rule.private_only else client_key(scope)
        allowed, retry_after, _remaining = self._consume(rule, client)
        if not allowed:
            with self._lock:
                shared_full = len(self._events[rule.name]) >= rule.limit
            await self._reject(send, rule, retry_after, per_client=not shared_full)
            return

        await self.app(scope, receive, send)
