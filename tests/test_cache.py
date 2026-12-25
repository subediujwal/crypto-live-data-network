import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.cache import TTLCache


def test_ttl_cache_returns_copies_and_marks_cache_hits():
    cache = TTLCache(ttl_seconds=10, max_entries=4)
    calls = []

    value, status, age = cache.get_or_create("btc", lambda: calls.append(1) or {"levels": [1, 2]})
    value["levels"].append(3)
    cached, cached_status, cached_age = cache.get_or_create("btc", lambda: calls.append(2) or {})

    assert status == "fresh"
    assert age == 0
    assert cached_status == "cached"
    assert cached_age >= 0
    assert cached == {"levels": [1, 2]}
    assert calls == [1]


def test_ttl_cache_expires_values(monkeypatch):
    import app.cache as cache_module

    clock = [100.0]
    monkeypatch.setattr(cache_module.time, "monotonic", lambda: clock[0])
    cache = TTLCache(ttl_seconds=5, max_entries=4)
    calls = []

    cache.get_or_create("key", lambda: calls.append("first") or 1)
    clock[0] += 5
    value, status, _age = cache.get_or_create("key", lambda: calls.append("second") or 2)

    assert value == 2
    assert status == "fresh"
    assert calls == ["first", "second"]


def test_ttl_cache_single_flights_concurrent_loads():
    cache = TTLCache(ttl_seconds=10, max_entries=4)
    entered = threading.Event()
    release = threading.Event()
    calls = []

    def factory():
        calls.append(1)
        entered.set()
        assert release.wait(timeout=2)
        return {"value": 7}

    with ThreadPoolExecutor(max_workers=5) as pool:
        futures = [pool.submit(cache.get_or_create, "same-key", factory) for _ in range(5)]
        assert entered.wait(timeout=2)
        time.sleep(0.05)
        release.set()
        results = [future.result(timeout=2) for future in futures]

    assert len(calls) == 1
    assert sum(status == "fresh" for _value, status, _age in results) == 1
    assert all(value == {"value": 7} for value, _status, _age in results)


def test_ttl_cache_evicts_least_recently_used_entry():
    cache = TTLCache(ttl_seconds=10, max_entries=2)
    cache.get_or_create("a", lambda: "A")
    cache.get_or_create("b", lambda: "B")
    cache.get_or_create("a", lambda: "unused")
    cache.get_or_create("c", lambda: "C")

    assert len(cache) == 2
    _value, status, _age = cache.get_or_create("b", lambda: "B2")
    assert status == "fresh"


def test_ttl_cache_does_not_cache_factory_exceptions():
    cache = TTLCache(ttl_seconds=10, max_entries=2)
    calls = []

    def failing():
        calls.append(1)
        raise RuntimeError("upstream unavailable")

    with pytest.raises(RuntimeError):
        cache.get_or_create("key", failing)
    value, status, _age = cache.get_or_create("key", lambda: calls.append(2) or "recovered")

    assert value == "recovered"
    assert status == "fresh"
    assert calls == [1, 2]


def test_ttl_cache_rejects_invalid_configuration():
    with pytest.raises(ValueError):
        TTLCache(ttl_seconds=0)
    with pytest.raises(ValueError):
        TTLCache(ttl_seconds=1, max_entries=0)


def test_ttl_cache_deletes_one_value_and_reloads_it():
    cache = TTLCache(ttl_seconds=10, max_entries=4)
    calls = []

    cache.get_or_create("keep", lambda: "kept")
    cache.get_or_create("refresh", lambda: calls.append("old") or "old")
    assert cache.delete("refresh") is True
    assert cache.delete("missing") is False

    value, status, _age = cache.get_or_create(
        "refresh", lambda: calls.append("new") or "new"
    )
    kept, kept_status, _kept_age = cache.get_or_create("keep", lambda: "wrong")

    assert value == "new"
    assert status == "fresh"
    assert kept == "kept"
    assert kept_status == "cached"
    assert calls == ["old", "new"]
