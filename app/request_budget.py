"""Process-local global request budgets for selected expensive API routes.

Budgets are shared across all visitors on this application process. They do not
use client IP or forwarded headers and are a coarse abuse/cost guard, not a
distributed quota or per-user fairness mechanism.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import math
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

    def matches(self, path: str, method: str) -> bool:
        if method.upper() not in self.methods:
            return False
        return path == self.path if self.exact else path.startswith(self.path)


# Rules with the same name share one budget. Analysis routes intentionally share
# a single allowance because they consume overlapping candle/trade resources.
DEFAULT_GLOBAL_REQUEST_BUDGETS = (
    GlobalRequestBudgetRule("coin-research", "/api/v1/coin-research/", 6, 60),
    GlobalRequestBudgetRule("futures-research", "/api/v1/research/binance-futures/", 12, 60),
    GlobalRequestBudgetRule("analysis-candles", "/api/v1/analysis/binance/", 30, 60),
    GlobalRequestBudgetRule("analysis-candles", "/api/v1/analysis/multi-timeframe/", 30, 60),
    GlobalRequestBudgetRule("analysis-candles", "/api/v1/research/summary/", 30, 60),
    GlobalRequestBudgetRule("analysis-candles", "/assistant/market/", 30, 60),
    GlobalRequestBudgetRule("coin-directory-search", "/api/v1/coins", 60, 60, exact=True),
    GlobalRequestBudgetRule("coinpaprika-top100", "/api/v1/coins/top-market-cap", 12, 60, exact=True),
)


class GlobalRequestBudgetState:
    """Bounded sliding-window state with aggregate counters and no visitor identity."""

    def __init__(
        self,
        rules: tuple[GlobalRequestBudgetRule, ...] = DEFAULT_GLOBAL_REQUEST_BUDGETS,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.rules = tuple(rules)
        self.clock = clock
        self._rules_by_name = {}
        self._events = {}
        self._counts = {}
        for rule in self.rules:
            previous = self._rules_by_name.get(rule.name)
            if previous and (previous.limit, previous.window_seconds) != (rule.limit, rule.window_seconds):
                raise ValueError(f"Rules sharing budget {rule.name!r} must use identical limits.")
            self._rules_by_name.setdefault(rule.name, rule)
            self._events.setdefault(rule.name, deque())
            self._counts.setdefault(rule.name, {"admitted": 0, "rejected": 0})
        self._lock = threading.Lock()
        self.started_at = datetime.now(timezone.utc).isoformat()

    def consume(self, rule: GlobalRequestBudgetRule) -> tuple[bool, int, int]:
        now = self.clock()
        with self._lock:
            events = self._events[rule.name]
            cutoff = now - rule.window_seconds
            while events and events[0] <= cutoff:
                events.popleft()

            if len(events) >= rule.limit:
                self._counts[rule.name]["rejected"] += 1
                retry_after = max(1, math.ceil(events[0] + rule.window_seconds - now))
                return False, retry_after, 0

            events.append(now)
            self._counts[rule.name]["admitted"] += 1
            return True, 0, max(0, rule.limit - len(events))

    def snapshot(self) -> dict:
        now = self.clock()
        with self._lock:
            groups = {}
            for name, rule in self._rules_by_name.items():
                events = self._events[name]
                cutoff = now - rule.window_seconds
                while events and events[0] <= cutoff:
                    events.popleft()
                remaining = max(0, rule.limit - len(events))
                retry_after = (
                    max(1, math.ceil(events[0] + rule.window_seconds - now))
                    if remaining == 0 and events else 0
                )
                groups[name] = {
                    "limit": rule.limit,
                    "window_seconds": rule.window_seconds,
                    "requests_in_window": len(events),
                    "remaining_requests": remaining,
                    "admitted_requests_since_start": self._counts[name]["admitted"],
                    "rejected_requests_since_start": self._counts[name]["rejected"],
                    "retry_after_seconds_if_exhausted": retry_after,
                }
        return {
            "scope": "all_visitors_on_one_application_process",
            "started_at": self.started_at,
            "groups": groups,
            "limitations": [
                "Counters and windows reset when the application process restarts or sleeps.",
                "State is not shared across multiple workers or application instances.",
                "Visitors share each route-group budget; one visitor can temporarily exhaust it for everyone.",
                "No client IP, forwarded header, symbol, query string, or credential is retained.",
                "These are admission limits, not durable provider quotas or per-user fairness controls.",
            ],
        }

    def reset(self) -> None:
        """Reset state for deterministic tests and controlled process lifecycle use."""
        with self._lock:
            for name, events in self._events.items():
                events.clear()
                self._counts[name] = {"admitted": 0, "rejected": 0}
            self.started_at = datetime.now(timezone.utc).isoformat()


GLOBAL_REQUEST_BUDGET_STATE = GlobalRequestBudgetState()


class GlobalRequestBudgetMiddleware:
    """Enforce bounded sliding-window budgets shared by all visitors."""

    def __init__(
        self,
        app,
        *,
        rules: tuple[GlobalRequestBudgetRule, ...] = DEFAULT_GLOBAL_REQUEST_BUDGETS,
        clock: Callable[[], float] = time.monotonic,
        state: GlobalRequestBudgetState | None = None,
    ):
        self.app = app
        self.state = state or GlobalRequestBudgetState(rules=rules, clock=clock)
        self.rules = self.state.rules

    def _rule_for(self, path: str, method: str) -> GlobalRequestBudgetRule | None:
        return next((rule for rule in self.rules if rule.matches(path, method)), None)

    def _consume(self, rule: GlobalRequestBudgetRule) -> tuple[bool, int, int]:
        return self.state.consume(rule)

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
