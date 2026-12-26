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


def _hanging_job(now, **options):
    releases, published = [], []

    def generate():
        release, number = threading.Event(), len(releases) + 1
        releases.append(release)
        release.wait(5)
        return {"cache_ttl_seconds": 60, "run": number}

    job = BackgroundReport(
        generate, max_run_seconds=10, on_publish=published.append, clock=lambda: now[0], **options
    )
    return job, releases, published


def _wait_for(releases, count):
    for _ in range(500):
        if len(releases) >= count:
            return
        threading.Event().wait(0.01)
    raise AssertionError("generation did not start")


def test_stuck_run_is_replaced_and_its_late_result_discarded():
    now = [0.0]
    job, releases, published = _hanging_job(now)
    stuck = job.start()
    _wait_for(releases, 1)

    now[0] = 11.0
    replacement = job.start()
    _wait_for(releases, 2)
    assert replacement is not stuck
    assert stuck.is_set()

    releases[1].set()
    assert replacement.wait(5)
    releases[0].set()
    for thread in job._abandoned:
        thread.join(5)

    assert job.peek()[0]["run"] == 2
    assert [report["run"] for report in published] == [2]


def test_abandoned_threads_are_capped():
    now = [0.0]
    job, releases, _ = _hanging_job(now, max_abandoned=1)
    job.start()
    _wait_for(releases, 1)
    now[0] = 11.0
    second = job.start()
    _wait_for(releases, 2)
    now[0] = 22.0

    assert job.start() is second
    assert len(releases) == 2
    for release in releases:
        release.set()
    assert second.wait(5)
