import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.budget import TokenBucket


def test_token_bucket_allows_initial_capacity_then_returns_retry_after():
    bucket = TokenBucket(capacity=3, refill_per_second=1)

    assert bucket.consume() == 0
    assert bucket.consume(2) == 0
    assert bucket.consume() == 1


def test_token_bucket_refills_smoothly(monkeypatch):
    import app.budget as budget_module

    clock = [100.0]
    monkeypatch.setattr(budget_module.time, "monotonic", lambda: clock[0])
    bucket = TokenBucket(capacity=2, refill_per_second=0.5)

    assert bucket.consume(2) == 0
    assert bucket.consume() == 2
    clock[0] += 2
    assert bucket.consume() == 0
    assert bucket.available_tokens() == 0


def test_token_bucket_retry_after_rounds_up(monkeypatch):
    import app.budget as budget_module

    clock = [100.0]
    monkeypatch.setattr(budget_module.time, "monotonic", lambda: clock[0])
    bucket = TokenBucket(capacity=1, refill_per_second=0.25)

    assert bucket.consume() == 0
    assert bucket.consume() == 4


def test_token_bucket_caps_refill_at_capacity(monkeypatch):
    import app.budget as budget_module

    clock = [100.0]
    monkeypatch.setattr(budget_module.time, "monotonic", lambda: clock[0])
    bucket = TokenBucket(capacity=2, refill_per_second=1)

    clock[0] += 100
    assert bucket.available_tokens() == 2
    assert bucket.consume(2) == 0


def test_token_bucket_is_thread_safe():
    bucket = TokenBucket(capacity=10, refill_per_second=0.001)
    with ThreadPoolExecutor(max_workers=20) as pool:
        results = list(pool.map(lambda _index: bucket.consume(), range(20)))

    assert results.count(0) == 10
    assert all(value >= 1 for value in results if value != 0)


def test_token_bucket_reset_restores_capacity():
    bucket = TokenBucket(capacity=1, refill_per_second=0.1)
    assert bucket.consume() == 0
    assert bucket.consume() == 10
    bucket.reset()
    assert bucket.consume() == 0


def test_token_bucket_rejects_invalid_configuration_and_cost():
    with pytest.raises(ValueError):
        TokenBucket(capacity=0, refill_per_second=1)
    with pytest.raises(ValueError):
        TokenBucket(capacity=1, refill_per_second=0)
    bucket = TokenBucket(capacity=1, refill_per_second=1)
    with pytest.raises(ValueError):
        bucket.consume(0)
    with pytest.raises(ValueError):
        bucket.consume(2)
