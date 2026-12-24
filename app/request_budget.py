"""Conservative process-local request budgets for expensive public API routes.

Budgets are shared by every visitor handled by this application process. They
intentionally do not use client IP or forwarded headers. State resets on
process restart/sleep and is not shared across multiple instances.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
from math import ceil
from threading import Lock
import time
from urllib.parse import parse_qs


DEFAULT_RULES = {
    # group: (maximum burst, seconds to fully refill)
    "coin_research": (6, 60),
    "hourly_latest": (2, 60),
    "hourly_force": (1, 300),
    "top10000_refresh": (1, 300),
    "multi_timeframe": (20, 60),
    "research_summary": (30, 60),
    "futures_research": (20, 60),
    "analysis": (30, 60),
    "market_data": (90, 60),
    "coin_directory": (30, 60),
    "top100": (12, 60),
}


def classify_request(path: str, query_string: bytes = b"") -> str | None:
    """Map a URL to a fixed, bounded label; never retain symbols or query data."""
    if path == "/api/v1/coins/top-market-cap-10000/refresh":
        return "top10000_refresh"
    if path == "/api/v1/research/hourly/latest":
        force = parse_qs(query_string.decode("latin-1")).get("force", ["false"])[0].lower()
        return "hourly_force" if force in {"1", "true", "yes", "on"} else "hourly_latest"
    if path.startswith("/api/v1/coin-research/"):
        return "coin_research"
    if path.startswith("/api/v1/analysis/multi-timeframe/"):
        return "multi_timeframe"
    if path.startswith("/api/v1/research/summary/"):
        return "research_summary"
    if path.startswith("/api/v1/research/binance-futures/"):
        return "futures_research"
    if path.startswith("/api/v1/analysis/binance/"):
        return "analysis"
    if path.startswith((
        "/api/v1/market/", "/api/v1/prices/", "/api/v1/stats/24h/",
        "/api/v1/last-trade/", "/api/v1/candles/",
    )):
        return "market_data"
    if path == "/api/v1/coins":
        return "coin_directory"
    if path == "/api/v1/coins/top-market-cap":
        return "top100"
    return None


class RequestBudget:
    """Thread-safe token buckets and aggregate counters, scoped to one process."""

    def __init__(self, rules=None, clock=time.monotonic):
        self.rules = dict(rules or DEFAULT_RULES)
        self._clock = clock
        self._lock = Lock()
        self._started_at = datetime.now(timezone.utc).isoformat()
        self._buckets = {
            name: {"tokens": float(capacity), "updated_at": self._clock(),
                   "admitted": 0, "rejected": 0}
            for name, (capacity, _window) in self.rules.items()
        }

    def consume(self, group: str):
        if group not in self.rules:
            raise KeyError(f"Unknown request-budget group: {group}")
        capacity, window = self.rules[group]
        now = self._clock()
        refill_rate = float(capacity) / float(window)
        with self._lock:
            bucket = self._buckets[group]
            elapsed = max(0.0, now - bucket["updated_at"])
            bucket["tokens"] = min(float(capacity), bucket["tokens"] + elapsed * refill_rate)
            bucket["updated_at"] = now
            if bucket["tokens"] >= 1.0:
                bucket["tokens"] -= 1.0
                bucket["admitted"] += 1
                return True, 0
            bucket["rejected"] += 1
            retry_after = max(1, ceil((1.0 - bucket["tokens"]) / refill_rate))
            return False, retry_after

    def snapshot(self):
        now = self._clock()
        with self._lock:
            groups = {}
            for name, (capacity, window) in self.rules.items():
                bucket = self._buckets[name]
                refill_rate = float(capacity) / float(window)
                age = max(0.0, now - bucket["updated_at"])
                tokens = min(float(capacity), bucket["tokens"] + age * refill_rate)
                groups[name] = {
                    "capacity": capacity,
                    "refill_window_seconds": window,
                    "available_tokens": round(tokens, 3),
                    "admitted_requests": bucket["admitted"],
                    "rejected_requests": bucket["rejected"],
                }
        return {
            "scope": "single_application_process_shared_by_all_visitors",
            "started_at": self._started_at,
            "groups": groups,
            "limitations": [
                "Budgets and counters reset when the application process restarts or sleeps.",
                "State is not shared across multiple application instances.",
                "No client IP or forwarded header is used; visitors share each route-group budget.",
                "These are admission limits, not a durable provider quota or guaranteed request count.",
            ],
        }

    def reset(self):
        """Reset buckets and counters; intended for deterministic tests."""
        now = self._clock()
        with self._lock:
            for name, (capacity, _window) in self.rules.items():
                self._buckets[name] = {
                    "tokens": float(capacity), "updated_at": now,
                    "admitted": 0, "rejected": 0,
                }


REQUEST_BUDGET = RequestBudget()


class RequestBudgetMiddleware:
    """Apply shared budgets before expensive route handlers run."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http" or scope.get("method") not in {"GET", "POST"}:
            await self.app(scope, receive, send)
            return
        group = classify_request(
            scope.get("path", ""),
            scope.get("query_string", b""),
        )
        if group is None:
            await self.app(scope, receive, send)
            return
        admitted, retry_after = REQUEST_BUDGET.consume(group)
        if admitted:
            await self.app(scope, receive, send)
            return

        body = json.dumps({
            "detail": {
                "error": "The shared request budget for this endpoint group is temporarily exhausted.",
                "budget_group": group,
                "budget_scope": "all visitors on this application process",
                "retry_after_seconds": retry_after,
                "retry_policy": "Wait for Retry-After before retrying; do not poll in a tight loop.",
            }
        }).encode("utf-8")
        headers = [
            (b"content-type", b"application/json; charset=utf-8"),
            (b"content-length", str(len(body)).encode("ascii")),
            (b"cache-control", b"no-store"),
            (b"retry-after", str(retry_after).encode("ascii")),
        ]
        await send({"type": "http.response.start", "status": 429, "headers": headers})
        await send({"type": "http.response.body", "body": body})
