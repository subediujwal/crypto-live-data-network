"""Small process-local TTL cache with per-key single-flight loading."""
from __future__ import annotations

from collections import OrderedDict
from copy import deepcopy
import threading
import time
from typing import Callable, Hashable, TypeVar


T = TypeVar("T")


class TTLCache:
    """Thread-safe bounded TTL cache that avoids duplicate concurrent loads.

    Cache contents and locks are process-local. Callers must expose cache age
    in API responses when the data is user-visible or time-sensitive.
    """

    def __init__(self, *, ttl_seconds: float, max_entries: int = 128):
        if isinstance(ttl_seconds, bool) or ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive.")
        if isinstance(max_entries, bool) or max_entries < 1:
            raise ValueError("max_entries must be at least one.")
        self.ttl_seconds = float(ttl_seconds)
        self.max_entries = int(max_entries)
        self._entries = OrderedDict()
        self._key_locks = {}
        self._guard = threading.Lock()

    def _read_locked(self, key: Hashable, now: float):
        entry = self._entries.get(key)
        if entry is None:
            return None
        stored_at, value = entry
        age = max(0.0, now - stored_at)
        if age >= self.ttl_seconds:
            self._entries.pop(key, None)
            return None
        self._entries.move_to_end(key)
        return deepcopy(value), round(age, 3)

    def get_or_create(self, key: Hashable, factory: Callable[[], T], *, timeout_seconds: float | None = None):
        """Return a cached value or load once; optionally bound single-flight waiting."""
        if timeout_seconds is not None and (
            isinstance(timeout_seconds, bool)
            or not isinstance(timeout_seconds, (int, float))
            or timeout_seconds <= 0
        ):
            raise ValueError("timeout_seconds must be positive when provided.")
        with self._guard:
            cached = self._read_locked(key, time.monotonic())
            if cached is not None:
                value, age = cached
                return value, "cached", age
            state = self._key_locks.get(key)
            if state is None:
                state = {"lock": threading.Lock(), "users": 0}
                self._key_locks[key] = state
            state["users"] += 1

        acquired = False
        try:
            acquired = (
                state["lock"].acquire()
                if timeout_seconds is None
                else state["lock"].acquire(timeout=timeout_seconds)
            )
            if not acquired:
                raise TimeoutError("Timed out waiting for the shared cache load.")
            try:
                with self._guard:
                    cached = self._read_locked(key, time.monotonic())
                    if cached is not None:
                        value, age = cached
                        return value, "cached", age

                value = factory()
                stored_at = time.monotonic()
                with self._guard:
                    self._entries[key] = (stored_at, deepcopy(value))
                    self._entries.move_to_end(key)
                    while len(self._entries) > self.max_entries:
                        self._entries.popitem(last=False)
                return deepcopy(value), "fresh", 0.0
            finally:
                state["lock"].release()
        finally:
            with self._guard:
                state["users"] -= 1
                if state["users"] == 0 and self._key_locks.get(key) is state:
                    self._key_locks.pop(key, None)

    def clear(self):
        """Clear cached values; in-flight loads may still populate the cache."""
        with self._guard:
            self._entries.clear()

    def __len__(self):
        with self._guard:
            return len(self._entries)
