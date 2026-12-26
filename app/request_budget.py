"""Process-local global request budgets for selected expensive API routes.

Budgets are shared across all visitors on this application process. They do not
use client IP or forwarded headers and are a coarse abuse/cost guard, not a
distributed quota or per-user fairness mechanism.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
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
    # Catalogue screening is bounded separately from deep candle analysis.
    # The catalogue cache makes a modest per-minute allowance practical while
    # the expensive multi-timeframe analysis remains more tightly constrained.
    GlobalRequestBudgetRule(
        "market-universe-scan", "/api/v1/research/universe/scan", 10, 60,
        methods=("POST",), exact=True, private_only=True,
    ),
    GlobalRequestBudgetRule(
        "market-universe-analysis", "/api/v1/research/universe/analyze", 2, 300,
        methods=("POST",), exact=True, private_only=True,
    ),
    # Keep Spot and Futures start limits independent: one scanner must not
    # consume the other scanner's private-owner retry allowance.
    GlobalRequestBudgetRule(
        "spot-durable-scanner-job", "/api/v1/scanner/scan", 5, 300,
        methods=("POST",), exact=True, private_only=True,
    ),
    GlobalRequestBudgetRule(
        "futures-durable-scanner-job", "/api/v1/scanner/futures/scan", 2, 300,
        methods=("POST",), exact=True, private_only=True,
    ),
    GlobalRequestBudgetRule("market-signal", "/api/v1/analysis/signal/", 6, 60),
    GlobalRequestBudgetRule("coin-comparison", "/api/v1/coin-comparison/", 12, 60),
    GlobalRequestBudgetRule("analysis-candles", "/api/v1/analysis/binance/", 30, 60),
    GlobalRequestBudgetRule("analysis-candles", "/api/v1/analysis/multi-timeframe/", 30, 60),
    GlobalRequestBudgetRule("analysis-candles", "/api/v1/research/summary/", 30, 60),
    GlobalRequestBudgetRule("analyst-report", "/api/v1/analysis/analyst/", 3, 60, private_only=True),
    GlobalRequestBudgetRule("analysis-candles", "/assistant/market/", 30, 60),
    GlobalRequestBudgetRule("coin-directory-search", "/api/v1/coins", 60, 60, exact=True),
    GlobalRequestBudgetRule("coin-directory-resolve", "/api/v1/coins/resolve", 30, 60, exact=True),
    GlobalRequestBudgetRule("coinpaprika-top100", "/api/v1/coins/top-market-cap", 12, 60, exact=True),
    GlobalRequestBudgetRule("private-memory-read", "/api/v1/private-memory/", 30, 60, private_only=True),
    GlobalRequestBudgetRule("private-memory-search", "/api/v1/private-memory/search", 30, 60, methods=("POST",), exact=True, private_only=True),
    GlobalRequestBudgetRule("private-memory-write", "/api/v1/private-memory/", 12, 60, methods=("POST", "PATCH", "DELETE"), private_only=True),
)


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
        self._lock = threading.Lock()

    def _rule_for(self, path: str, method: str) -> GlobalRequestBudgetRule | None:
        private_mode = os.getenv("APP_ACCESS_MODE", "public").strip().lower() == "private"
        return next((rule for rule in self.rules if rule.matches(path, method) and (not rule.private_only or private_mode)), None)

    def _consume(self, rule: GlobalRequestBudgetRule) -> tuple[bool, int, int]:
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

            events.append(now)
            self._allowed_total[rule.name] += 1
            return True, 0, max(0, rule.limit - len(events))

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

    async def _reject(self, send, rule: GlobalRequestBudgetRule, retry_after: int) -> None:
        body = json.dumps({
            "detail": "Shared request budget exceeded.",
            "budget": rule.name,
            "scope": "all_visitors_on_this_instance",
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

        allowed, retry_after, _remaining = self._consume(rule)
        if not allowed:
            await self._reject(send, rule, retry_after)
            return

        await self.app(scope, receive, send)
