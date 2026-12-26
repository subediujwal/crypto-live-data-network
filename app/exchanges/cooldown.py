"""Stop calling a provider for a while after it reports rate limiting."""
from __future__ import annotations

import math
import threading
import time
from typing import Callable

from app.exchanges.binance import BinanceSpotAdapter


class RateLimitCooldown:
    """Process-local. After HTTP 418/429, fail fast until Retry-After elapses."""

    def __init__(self, clock: Callable[[], float] = time.monotonic):
        self._clock = clock
        self._until = 0.0
        self._lock = threading.Lock()

    def call(self, fetch: Callable[[], bytes], blocked: Callable[[str], Exception]) -> bytes:
        """Run fetch, or raise blocked(retry_after_seconds) while cooling down."""
        with self._lock:
            remaining = self._until - self._clock()
        if remaining > 0:
            raise blocked(str(math.ceil(remaining)))
        try:
            return fetch()
        except Exception as exc:
            status = getattr(exc, "status_code", None)
            if status in (418, 429):
                delay = BinanceSpotAdapter._retry_delay(getattr(exc, "retry_after", None), status)
                with self._lock:
                    self._until = max(self._until, self._clock() + delay)
            raise
