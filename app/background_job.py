"""Single-flight background generation for one slow, cacheable report.

The generator runs on its own daemon thread, so request workers never run it.
State is process-local and is lost on restart.
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Callable

logger = logging.getLogger(__name__)


class BackgroundReport:
    def __init__(
        self,
        generate: Callable[[], dict],
        *,
        failure_cooldown_seconds: float = 60.0,
        max_stale_seconds: float = 7200.0,
        clock: Callable[[], float] = time.monotonic,
    ):
        self._generate = generate
        self.failure_cooldown_seconds = failure_cooldown_seconds
        self.max_stale_seconds = max_stale_seconds
        self._clock = clock
        self._lock = threading.Lock()
        self._report: dict | None = None
        self._cached_at = 0.0
        self._running: threading.Event | None = None
        self._failed_at: float | None = None

    def peek(self) -> tuple[dict | None, float, bool]:
        """Return (report, age_seconds, is_expired) without starting work."""
        with self._lock:
            if self._report is None:
                return None, 0.0, True
            age = max(0.0, self._clock() - self._cached_at)
            expired = age >= int(self._report.get("cache_ttl_seconds", 3600))
            return self._report, age, expired

    def start(self) -> threading.Event | None:
        """Start or join a generation; None means a recent failure is cooling down.

        The returned event is set when that generation ends, successfully or not.
        """
        with self._lock:
            if self._running is not None:
                return self._running
            if self._failed_at is not None and self._clock() - self._failed_at < self.failure_cooldown_seconds:
                return None
            done = threading.Event()
            thread = threading.Thread(target=self._run, args=(done,), name="background-report", daemon=True)
            thread.start()
            self._running = done
            return done

    def _run(self, done: threading.Event) -> None:
        report = None
        try:
            report = self._generate()
        except Exception:
            logger.exception("Background report generation failed.")
        finally:
            with self._lock:
                if report is None:
                    self._failed_at = self._clock()
                else:
                    self._report = report
                    self._cached_at = self._clock()
                    self._failed_at = None
                self._running = None
            done.set()
