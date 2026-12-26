from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
import json
from urllib.error import HTTPError
from io import BytesIO

import pytest

from scripts import publish_hourly_research as publisher


def _report(
    symbol, *, verified=True, exchange="binance", fallback=False,
    generated_at="2026-12-24T12:00:00+00:00",
):
    received_at = datetime.fromisoformat(generated_at) - timedelta(milliseconds=10)
    event_time = received_at - timedelta(milliseconds=100)
    return {
        "report_type": "market_research_summary",
        "generated_at": generated_at,
        "request": {
            "symbol": symbol, "exchange": exchange, "timeframe": "1h",
            "requested_candles": publisher.CANDLE_LIMIT, "fallback_used": fallback,
        },
        "market_observation": ({
            "exchange": exchange, "symbol": symbol,
            "source_timestamp": event_time.isoformat(),
            "received_at": received_at.isoformat(),
            "data_status": "verified_recent_trade",
            "live_verified": True,
            **(
                {"freshness": {"age_ms": 100, "max_age_ms": 30_000}}
                if exchange == "binance" else {"source_age_ms": 100}
            ),
            "price": "100", "size": "1",
        } if verified else None),
        "candle_window": {"exchange": exchange, "live_verified": False},
        "technical_analysis": {"latest_close": "100", "trend": "bullish", "rsi_14": 55.0},
        "data_quality": {"recent_trade_live_verified": verified},
    }


def test_hourly_snapshot_requires_all_five_symbols_for_completed_status():
    reports = [_report(symbol) for symbol in publisher.SYMBOLS]
    snapshot = publisher.build_snapshot(reports, [], "2026-12-24T12:00:00+00:00")
    assert snapshot["status"] == "completed"
    assert snapshot["scan_counts"] == {
        "symbols_requested": 5,
        "symbols_scanned_successfully": 5,
        "symbols_failed": 0,
        "symbols_with_verified_recent_trade": 5,
        "symbols_with_unverified_freshness": 0,
        "fallback_symbols": 0,
    }
    assert snapshot["sources"] == ["binance"]
    assert snapshot["last_successful_scan_at"] == snapshot["generated_at"]
    assert snapshot["last_complete_scan_at"] == snapshot["generated_at"]



def test_duplicate_or_stray_errors_do_not_contradict_successful_symbol_results():
    reports = [_report(symbol) for symbol in publisher.SYMBOLS]
    errors = [
        {"symbol": "BTCUSDT", "error": "stale retry from an earlier attempt"},
        {"symbol": "UNKNOWNUSDT", "error": "not in configured coverage"},
        {"symbol": "ETHUSDT", "error": "duplicate error record"},
    ]
    snapshot = publisher.build_snapshot(
        reports, errors, "2026-12-24T12:00:00+00:00",
    )
    assert snapshot["status"] == "completed"
    assert snapshot["scan_counts"]["symbols_scanned_successfully"] == 5
    assert snapshot["scan_counts"]["symbols_failed"] == 0
    assert snapshot["errors"] == []


def test_same_venue_bybit_trade_can_verify_a_fallback_report():
    reports = [
        _report(symbol, exchange="bybit", verified=True, fallback=True)
        for symbol in publisher.SYMBOLS
    ]
    snapshot = publisher.build_snapshot(
        reports, [], "2026-12-24T12:00:00+00:00",
    )
    assert snapshot["status"] == "completed"
    assert snapshot["sources"] == ["bybit"]
    assert snapshot["scan_counts"]["symbols_with_verified_recent_trade"] == 5
    assert snapshot["scan_counts"]["fallback_symbols"] == 5


def test_partial_and_unavailable_snapshots_report_exact_counts():
    partial = publisher.build_snapshot(
        [_report("BTCUSDT", verified=False, exchange="bybit", fallback=True)],
        [{"symbol": "ETHUSDT", "error": "upstream unavailable"}],
        "2026-12-24T12:00:00+00:00",
    )
    unavailable = publisher.build_snapshot(
        [], [{"symbol": symbol, "error": "unavailable"} for symbol in publisher.SYMBOLS],
        "2026-12-24T12:00:00+00:00",
    )
    assert partial["status"] == "partial"
    assert partial["scan_counts"]["symbols_requested"] == 5
    assert partial["scan_counts"]["symbols_scanned_successfully"] == 1
    assert partial["scan_counts"]["symbols_failed"] == 4
    assert len(partial["errors"]) == 4
    assert partial["scan_counts"]["symbols_with_verified_recent_trade"] == 0
    assert partial["scan_counts"]["fallback_symbols"] == 1
    assert partial["last_successful_scan_at"] == partial["generated_at"]
    assert partial["last_complete_scan_at"] is None
    assert partial["sources"] == ["bybit"]
    assert unavailable["status"] == "unavailable"
    assert unavailable["last_successful_scan_at"] is None
    assert unavailable["last_complete_scan_at"] is None
    assert unavailable["scan_counts"]["symbols_failed"] == 5


def test_duplicate_or_unknown_symbols_cannot_fake_complete_coverage():
    reports = [_report("BTCUSDT") for _ in publisher.SYMBOLS]
    reports[-1] = _report("UNKNOWNUSDT")
    snapshot = publisher.build_snapshot(reports, [], "2026-12-24T12:00:00+00:00")
    assert snapshot["status"] == "partial"
    assert snapshot["scan_counts"]["symbols_scanned_successfully"] == 1
    assert snapshot["scan_counts"]["symbols_failed"] == 4


def test_retry_after_delta_seconds_and_http_date():
    assert publisher._parse_retry_after("12") == 12
    fixed_now = datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc)
    future = format_datetime(datetime(2026, 12, 25, 12, 0, 20, tzinfo=timezone.utc), usegmt=True)
    assert publisher._parse_retry_after(future, fixed_now) == 20
    assert publisher._parse_retry_after("invalid", fixed_now) is None


def test_retry_after_longer_than_bound_prevents_early_retry(monkeypatch):
    monkeypatch.setattr(publisher, "MAX_RETRY_DELAY_SECONDS", 10)
    assert publisher._retry_delay(1, "60") is None


def test_http_503_preserves_json_body_and_retry_after(monkeypatch):
    calls = []
    body = json.dumps({"detail": {"binance": {"upstream_status": 503}, "bybit": {"upstream_status": 429}}}).encode()

    def fail(*args, **kwargs):
        calls.append(True)
        error = HTTPError("https://example.invalid", 503, "Unavailable", {"Retry-After": "7"}, BytesIO(body))
        raise error

    monkeypatch.setattr(publisher, "urlopen", fail)
    sleeps = []
    monkeypatch.setattr(publisher.time, "sleep", sleeps.append)
    with pytest.raises(publisher.ResearchFetchError) as caught:
        publisher.fetch_summary("https://example.invalid", "BTCUSDT")
    failure = caught.value
    assert failure.http_status == 503
    assert failure.retry_after == "7"
    assert failure.response_body["detail"]["bybit"]["upstream_status"] == 429
    assert failure.retryable is True
    assert failure.attempts == publisher.ATTEMPTS
    assert len(calls) == publisher.ATTEMPTS
    assert len(sleeps) == publisher.ATTEMPTS - 1


@pytest.mark.parametrize("status_code", [403, 418, 451])
def test_permanent_access_or_ip_restriction_is_not_retried(monkeypatch, status_code):
    error = HTTPError(
        "https://example.invalid", status_code, "Restricted",
        {"Retry-After": "90"}, BytesIO(b'{"error":"restricted"}'),
    )
    monkeypatch.setattr(publisher, "urlopen", lambda *a, **k: (_ for _ in ()).throw(error))
    sleeps = []
    monkeypatch.setattr(publisher.time, "sleep", sleeps.append)
    with pytest.raises(publisher.ResearchFetchError) as caught:
        publisher.fetch_summary("https://example.invalid", "BTCUSDT")
    assert caught.value.http_status == status_code
    assert caught.value.retry_after == "90"
    assert caught.value.retryable is False
    assert caught.value.attempts == 1
    assert sleeps == []


def test_http_500_is_retried_with_bounded_backoff(monkeypatch):
    calls = []

    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def read(self): return json.dumps(_valid_api_report()).encode("utf-8")

    def fail_once_then_succeed(*args, **kwargs):
        calls.append(True)
        if len(calls) == 1:
            raise HTTPError(
                "https://example.invalid", 500, "Internal Server Error",
                {}, BytesIO(b'{"error":"temporary upstream failure"}'),
            )
        return Response()

    monkeypatch.setattr(publisher, "urlopen", fail_once_then_succeed)
    sleeps = []
    monkeypatch.setattr(publisher.time, "sleep", sleeps.append)
    report = publisher.fetch_summary("https://example.invalid", "BTCUSDT")
    assert report["report_type"] == "market_research_summary"
    assert len(calls) == 2
    assert len(sleeps) == 1
    assert 1 <= sleeps[0] <= 1.5


def test_invalid_json_is_not_retried(monkeypatch):
    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def read(self): return b"not-json"
    monkeypatch.setattr(publisher, "urlopen", lambda *a, **k: Response())
    with pytest.raises(publisher.ResearchFetchError, match="malformed JSON"):
        publisher.fetch_summary("https://example.invalid", "BTCUSDT")


def test_publish_keeps_latest_and_only_last_24_history_entries(tmp_path):
    out = tmp_path / "research"
    for hour in range(publisher.HISTORY_LIMIT + 3):
        stamp = datetime(2026, 12, 1, tzinfo=timezone.utc).replace(hour=hour % 24).isoformat()
        reports = [_report(symbol, generated_at=stamp) for symbol in publisher.SYMBOLS]
        publisher.publish(publisher.build_snapshot(reports, [], stamp), out)
    latest = json.loads((out / "latest.json").read_text())
    history = json.loads((out / "history.json").read_text())
    assert latest["report_type"] == "hourly_market_research"
    assert len(history["reports"]) == publisher.HISTORY_LIMIT
    assert history["reports"][-1]["generated_at"] == latest["generated_at"]
    assert history["reports"][-1]["symbols_completed"] == 5
    assert history["reports"][-1]["symbols_with_verified_recent_trade"] == 5
    assert history["reports"][-1]["symbols_with_unverified_freshness"] == 0
    assert history["reports"][-1]["fallback_symbols"] == 0


def test_last_successful_report_survives_an_unavailable_attempt(tmp_path):
    out = tmp_path / "research"
    stamp = "2026-12-25T12:00:00+00:00"
    complete = publisher.build_snapshot(
        [_report(symbol, generated_at=stamp) for symbol in publisher.SYMBOLS], [], stamp,
    )
    publisher.publish(complete, out)
    known_good = (out / "last-successful.json").read_text()
    unavailable = publisher.build_snapshot(
        [], [{"symbol": symbol, "error": "HTTP 503"} for symbol in publisher.SYMBOLS],
        "2026-12-25T13:00:00+00:00",
    )
    publisher.publish(unavailable, out)
    latest = json.loads((out / "latest.json").read_text())
    preserved = json.loads((out / "last-successful.json").read_text())
    assert latest["status"] == "unavailable"
    assert preserved["status"] == "completed"
    assert (out / "last-successful.json").read_text() == known_good


def _valid_api_report(symbol="BTCUSDT"):
    stamp = "2026-12-25T11:59:59.999000+00:00"
    return {
        "report_type": "market_research_summary",
        "request": {
            "symbol": symbol, "exchange": "binance", "timeframe": "1h",
            "requested_candles": publisher.CANDLE_LIMIT, "fallback_used": False,
        },
        "candle_window": {
            "exchange": "binance", "symbol": symbol, "timeframe": "1h",
            "candle_count": publisher.CANDLE_LIMIT, "analysis_candle_count": 99,
            "completed_candles_only": True,
            "latest_completed_candle_close_time": stamp,
            "latest_completed_candle_age_ms": 1,
            "completion_time_reference": "exchange_server_time",
            "completion_time_timestamp": "2026-12-25T12:00:00+00:00",
            "fallback": {"used": False, "from": None, "reason": None},
        },
        "technical_analysis": {"candle_count": 99},
        "data_quality": {"recent_trade_live_verified": False},
    }


def test_publisher_accepts_complete_server_time_verified_summary(monkeypatch):
    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def read(self): return json.dumps(_valid_api_report()).encode("utf-8")

    monkeypatch.setattr(publisher, "urlopen", lambda *a, **k: Response())
    report = publisher.fetch_summary("https://example.invalid", "BTCUSDT")
    assert report["candle_window"]["completion_time_reference"] == "exchange_server_time"


def test_publisher_rejects_stale_completed_candle_summary(monkeypatch):
    payload = _valid_api_report()
    payload["candle_window"]["latest_completed_candle_age_ms"] = 4_000_000

    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def read(self): return json.dumps(payload).encode("utf-8")

    monkeypatch.setattr(publisher, "urlopen", lambda *a, **k: Response())
    with pytest.raises(publisher.ResearchFetchError, match="stale or future-dated"):
        publisher.fetch_summary("https://example.invalid", "BTCUSDT")


def test_stale_or_mismatched_trade_prevents_completed_scan():
    reports = [_report(symbol, generated_at="2026-12-25T12:00:00+00:00") for symbol in publisher.SYMBOLS]
    reports[0]["market_observation"]["freshness"]["age_ms"] = 31_000
    reports[1]["market_observation"]["exchange"] = "bybit"
    snapshot = publisher.build_snapshot(reports, [], "2026-12-25T12:00:00+00:00")
    assert snapshot["status"] == "partial"
    assert snapshot["scan_counts"]["symbols_scanned_successfully"] == 5
    assert snapshot["scan_counts"]["symbols_failed"] == 0
    assert snapshot["scan_counts"]["symbols_with_verified_recent_trade"] == 3
    assert snapshot["scan_counts"]["symbols_with_unverified_freshness"] == 2
    assert len(snapshot["freshness_warnings"]) == 2
    assert snapshot["last_successful_scan_at"] == snapshot["generated_at"]
    assert snapshot["last_complete_scan_at"] is None


def test_rate_limit_http_error_retries_after_retry_after(monkeypatch):
    calls = []

    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def read(self): return json.dumps(_valid_api_report()).encode("utf-8")

    def fail_once_then_succeed(*args, **kwargs):
        calls.append(True)
        if len(calls) == 1:
            raise HTTPError(
                "https://example.invalid", 429, "Too Many Requests",
                {"Retry-After": "20"}, BytesIO(b'{"error":"rate limited"}'),
            )
        return Response()

    monkeypatch.setattr(publisher, "urlopen", fail_once_then_succeed)
    sleeps = []
    monkeypatch.setattr(publisher.time, "sleep", sleeps.append)
    report = publisher.fetch_summary("https://example.invalid", "BTCUSDT")
    assert report["report_type"] == "market_research_summary"
    assert len(calls) == 2
    assert len(sleeps) == 1
    assert 20 <= sleeps[0] <= 20.5


def test_rate_limit_http_error_does_not_retry_before_long_retry_after(monkeypatch):
    calls = []

    def fail(*args, **kwargs):
        calls.append(True)
        raise HTTPError(
            "https://example.invalid", 429, "Too Many Requests",
            {"Retry-After": "60"}, BytesIO(b'{"error":"rate limited"}'),
        )

    monkeypatch.setattr(publisher, "urlopen", fail)
    sleeps = []
    monkeypatch.setattr(publisher.time, "sleep", sleeps.append)
    with pytest.raises(publisher.ResearchFetchError) as caught:
        publisher.fetch_summary("https://example.invalid", "BTCUSDT")
    assert caught.value.http_status == 429
    assert caught.value.retry_after == "60"
    assert caught.value.retryable is True
    assert caught.value.attempts == 1
    assert calls == [True]
    assert sleeps == []


def test_verified_bybit_trade_can_complete_same_venue_scan():
    reports = [
        _report(symbol, exchange="bybit", verified=True)
        for symbol in publisher.SYMBOLS
    ]
    snapshot = publisher.build_snapshot(
        reports, [], "2026-12-24T12:00:00+00:00",
    )
    assert snapshot["status"] == "completed"
    assert snapshot["sources"] == ["bybit"]
    assert snapshot["scan_counts"]["symbols_with_verified_recent_trade"] == 5


def test_run_recovers_newest_success_timestamps_from_history_when_all_symbols_fail(tmp_path, monkeypatch):
    previous_partial = "2026-12-25T15:00:00+00:00"
    previous_complete = "2026-12-25T14:00:00+00:00"
    newer_history_complete = "2026-12-25T18:00:00+00:00"
    previous_successful_report = {
        "status": "completed",
        "generated_at": previous_complete,
        "last_complete_scan_at": previous_complete,
    }
    (tmp_path / "latest.json").write_text(json.dumps({
        "status": "partial",
        "generated_at": "2026-12-25T15:30:00+00:00",
        "last_successful_scan_at": previous_partial,
        "last_complete_scan_at": previous_complete,
        "scan_counts": {"symbols_scanned_successfully": 3},
    }), encoding="utf-8")
    (tmp_path / "history.json").write_text(json.dumps({
        "reports": [
            {
                "generated_at": "2026-12-25T18:00:00+00:00",
                "status": "completed", "symbols_completed": 5,
            },
            {
                "generated_at": previous_partial,
                "status": "partial", "symbols_completed": 3,
            },
        ],
    }), encoding="utf-8")
    last_good_path = tmp_path / "last-successful.json"
    last_good_path.write_text(json.dumps(previous_successful_report), encoding="utf-8")

    def unavailable(base_url, symbol):
        raise publisher.ResearchFetchError(
            "Research API unavailable.", http_status=503,
            response_body={"error": "upstream unavailable"},
            retryable=True, attempts=publisher.ATTEMPTS,
        )

    monkeypatch.setattr(publisher, "fetch_summary", unavailable)
    snapshot = publisher.run("https://example.invalid", tmp_path)

    assert snapshot["status"] == "unavailable"
    assert snapshot["last_attempted_at"] == snapshot["generated_at"]
    # The completed history record is newer than latest.json and last-good.json.
    # Recover the newest verified timestamps, independent of history list ordering.
    assert snapshot["last_successful_scan_at"] == newer_history_complete
    assert snapshot["last_complete_scan_at"] == newer_history_complete
    assert snapshot["last_successful_fresh_scan_at"] == newer_history_complete
    assert snapshot["scan_counts"]["symbols_requested"] == 5
    assert snapshot["scan_counts"]["symbols_scanned_successfully"] == 0
    assert snapshot["scan_counts"]["symbols_failed"] == 5
    assert json.loads(last_good_path.read_text(encoding="utf-8")) == previous_successful_report
    latest = json.loads((tmp_path / "latest.json").read_text(encoding="utf-8"))
    assert latest["status"] == "unavailable"
    assert latest["last_successful_scan_at"] == newer_history_complete
    assert latest["last_complete_scan_at"] == newer_history_complete


def test_publisher_rejects_fallback_flag_that_disagrees_with_actual_venue(monkeypatch):
    payload = _valid_api_report()
    payload["request"]["fallback_used"] = True
    payload["candle_window"]["fallback"] = {
        "used": True, "from": "binance", "reason": "primary candle failure",
    }

    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def read(self): return json.dumps(payload).encode("utf-8")

    monkeypatch.setattr(publisher, "urlopen", lambda *a, **k: Response())
    with pytest.raises(publisher.ResearchFetchError, match="fallback provenance"):
        publisher.fetch_summary("https://example.invalid", "BTCUSDT")


def test_publisher_rejects_partial_completed_candle_coverage(monkeypatch):
    payload = _valid_api_report()
    payload["candle_window"]["analysis_candle_count"] = 98
    payload["technical_analysis"]["candle_count"] = 98

    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def read(self): return json.dumps(payload).encode("utf-8")

    monkeypatch.setattr(publisher, "urlopen", lambda *a, **k: Response())
    with pytest.raises(publisher.ResearchFetchError, match="incomplete candle coverage"):
        publisher.fetch_summary("https://example.invalid", "BTCUSDT")


def test_publisher_rejects_indicator_sample_count_mismatch(monkeypatch):
    payload = _valid_api_report()
    payload["technical_analysis"]["candle_count"] = 98

    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def read(self): return json.dumps(payload).encode("utf-8")

    monkeypatch.setattr(publisher, "urlopen", lambda *a, **k: Response())
    with pytest.raises(publisher.ResearchFetchError, match="mismatched indicator sample"):
        publisher.fetch_summary("https://example.invalid", "BTCUSDT")


def test_publisher_accepts_consistent_bybit_fallback_provenance(monkeypatch):
    payload = _valid_api_report()
    payload["request"]["exchange"] = "bybit"
    payload["request"]["fallback_used"] = True
    payload["candle_window"].update({
        "exchange": "bybit",
        "source_timestamp": "2026-12-25T12:00:00+00:00",
        "source_timestamp_ms": 1798200000000,
        "source_age_ms": 1000,
        "fallback": {"used": True, "from": "binance", "reason": "transient failure"},
    })
    payload["candle_window"].pop("completion_time_reference")
    payload["candle_window"].pop("completion_time_timestamp")

    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def read(self): return json.dumps(payload).encode("utf-8")

    monkeypatch.setattr(publisher, "urlopen", lambda *a, **k: Response())
    report = publisher.fetch_summary("https://example.invalid", "BTCUSDT")
    assert report["request"]["fallback_used"] is True
    assert report["candle_window"]["exchange"] == "bybit"


def test_publisher_cli_help_imports_when_invoked_by_path_outside_repo(tmp_path):
    import subprocess
    import sys
    from pathlib import Path

    script = Path(__file__).resolve().parents[1] / "scripts" / "publish_hourly_research.py"
    result = subprocess.run(
        [sys.executable, str(script), "--help"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "--base-url" in result.stdout
    assert "--output-dir" in result.stdout
