import threading

from app.background_job import BackgroundReport


def test_concurrent_starts_share_one_generation_and_do_not_block():
    release, calls = threading.Event(), []

    def generate():
        calls.append(1)
        release.wait(5)
        return {"cache_ttl_seconds": 60}

    job = BackgroundReport(generate)
    first, second = job.start(), job.start()

    assert first is second
    assert not first.is_set()
    assert job.peek() == (None, 0.0, True)
    release.set()
    assert first.wait(5)
    assert calls == [1]
    assert job.peek()[0] == {"cache_ttl_seconds": 60}


def test_failure_cools_down_then_recovers():
    now, attempts = [0.0], []

    def generate():
        attempts.append(1)
        if len(attempts) == 1:
            raise RuntimeError("provider down")
        return {"cache_ttl_seconds": 60}

    job = BackgroundReport(generate, failure_cooldown_seconds=30, clock=lambda: now[0])
    assert job.start().wait(5)
    assert job.peek()[0] is None
    assert job.start() is None

    now[0] = 31.0
    assert job.start().wait(5)
    assert job.peek()[0] is not None


def test_report_expires_by_its_own_ttl_and_survives_a_failed_refresh():
    now, fail = [0.0], [False]

    def generate():
        if fail[0]:
            raise RuntimeError("provider down")
        return {"cache_ttl_seconds": 60}

    job = BackgroundReport(generate, clock=lambda: now[0])
    job.start().wait(5)
    assert job.peek()[2] is False

    now[0], fail[0] = 61.0, True
    assert job.peek()[2] is True
    job.start().wait(5)
    report, age, expired = job.peek()
    assert report == {"cache_ttl_seconds": 60}
    assert (age, expired) == (61.0, True)
