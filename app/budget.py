"""Process-local token-bucket budgets for upstream market-data work."""
from __future__ import annotations

import math
import threading
import time


class TokenBucket:
    """Thread-safe token bucket shared by all callers in this app process.

    This is an application guardrail, not a provider-published quota or a
    per-client rate limiter. State resets when the process restarts/sleeps.
    """

    def __init__(self, *, capacity: int, refill_per_second: float):
        if isinstance(capacity, bool) or capacity < 1:
            raise ValueError("capacity must be at least one.")
        if isinstance(refill_per_second, bool) or refill_per_second <= 0:
            raise ValueError("refill_per_second must be positive.")
        self.capacity = float(capacity)
        self.refill_per_second = float(refill_per_second)
        self._tokens = float(capacity)
        self._updated_at = time.monotonic()
        self._lock = threading.Lock()

    def consume(self, cost: float = 1) -> int:
        """Consume tokens, returning 0 or the required Retry-After seconds."""
        if isinstance(cost, bool) or cost <= 0:
            raise ValueError("cost must be positive.")
        if cost > self.capacity:
            raise ValueError("cost cannot exceed bucket capacity.")
        with self._lock:
            now = time.monotonic()
            elapsed = max(0.0, now - self._updated_at)
            self._tokens = min(
                self.capacity,
                self._tokens + elapsed * self.refill_per_second,
            )
            self._updated_at = now
            if self._tokens >= cost:
                self._tokens -= cost
                return 0
            missing = cost - self._tokens
            return max(1, math.ceil(missing / self.refill_per_second))

    def reset(self):
        """Restore full capacity; intended for deterministic tests."""
        with self._lock:
            self._tokens = self.capacity
            self._updated_at = time.monotonic()

    def available_tokens(self) -> float:
        with self._lock:
            now = time.monotonic()
            elapsed = max(0.0, now - self._updated_at)
            return min(self.capacity, self._tokens + elapsed * self.refill_per_second)
