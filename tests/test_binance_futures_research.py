import json
import threading
import time
from datetime import datetime, timezone, timedelta
from urllib.parse import urlparse, parse_qs

import pytest

from app.scan_jobs import ScanJobStore
from app.exchanges.binance_futures_research import (
    BinanceFuturesResearchAdapter,
    BinanceFuturesResearchError,
)


def fixture_payloads():
    now = int(datetime.now(timezone.utc).timestamp() * 1000) - 2_000
    return now, {
        "/fapi/v1/time": {"serverTime": now},
        "/fapi/v1/premiumIndex": {
            "symbol": "BTCUSDT", "markPrice": "101", "indexPrice": "100",
            "lastFundingRate": "0.0002", "nextFundingTime": now + 8 * 60 * 60 * 1000,
            "time": now,
        },
        "/fapi/v1/fundingRate": [
            {"symbol": "BTCUSDT", "fundingRate": "0.0001", "fundingTime": now - 16 * 60 * 60 * 1000},
            {"symbol": "BTCUSDT", "fundingRate": "0.0002", "fundingTime": now - 8 * 60 * 60 * 1000},
        ],
        "/fapi/v1/openInterest": {"symbol": "BTCUSDT", "openInterest": "1000", "time": now},
        "/futures/data/openInterestHist": [
            {"symbol": "BTCUSDT", "sumOpenInterest": "10", "sumOpenInterestValue": "100", "timestamp": now - 2 * 60 * 60 * 1000},
            {"symbol": "BTCUSDT", "sumOpenInterest": "11", "sumOpenInterestValue": "110", "timestamp": now - 60 * 60 * 1000},
        ],
        "/futures/data/takerlongshortRatio": [
            {"buySellRatio": "1.5", "buyVol": "60", "sellVol": "40", "timestamp": now - 60 * 60 * 1000},
        ],
        "/futures/data/globalLongShortAccountRatio": [
            {"symbol": "BTCUSDT", "longShortRatio": "1.2", "longAccount": "0.55",
             "shortAccount": "0.45", "timestamp": now - 60 * 60 * 1000},
        ],
        "/fapi/v1/depth": {
            "lastUpdateId": 123, "E": now, "T": now,
            "bids": [["100", "2"], ["99", "3"]],
            "asks": [["101", "1"], ["102", "4"]],
        },
    }


def make_candles(now):
    def row(open_ms, close_ms, open_, high, low, close):
        return [open_ms, str(open_), str(high), str(low), str(close), "10",
                close_ms, "1000", 20, "6", "600", "0"]
    return [
        row(now - 4 * 60 * 60 * 1000, now - 3 * 60 * 60 * 1000, 98, 101, 97, 100),
        row(now - 3 * 60 * 60 * 1000, now - 2 * 60 * 60 * 1000, 100, 103, 99, 102),
        row(now - 2 * 60 * 60 * 1000, now - 60 * 60 * 1000, 102, 104, 101, 103),
        row(now, now + 60 * 60 * 1000, 103, 105, 102, 104),  # still forming
    ]


def test_futures_research_uses_public_usdm_endpoints_and_derives_descriptive_features():
    now, payloads = fixture_payloads()
    payloads["/fapi/v1/klines"] = make_candles(now)
    calls = []

    def http_get(url, timeout):
        calls.append(url)
        path = urlparse(url).path
        return json.dumps(payloads[path]).encode()

    adapter = BinanceFuturesResearchAdapter(http_get=http_get)
    result = adapter.get_research("btcusdt", interval="1h", limit=100)

    assert result["exchange"] == "binance_futures"
    assert result["symbol"] == "BTCUSDT"
    assert result["contract_type"] == "USD-M perpetual market data"
    assert result["live_verified"] is False
    assert result["trading_enabled"] is False
    assert len(calls) == 9
    assert all("/fapi/" in url or "/futures/data/" in url for url in calls)

    assert result["sections"]["candles"]["closed_candle_count"] == 3
    assert result["sections"]["candles"]["status"] == "available"
    features = result["derived_features"]
    assert features["mark_index_basis_pct"] == pytest.approx(1.0)
    assert features["open_interest_value_change_pct"] == pytest.approx(10.0)
    assert features["taker_flow_imbalance"] == pytest.approx(0.2)
    assert features["global_longShortRatio"] == pytest.approx(1.2)
    assert features["spread_bps"] > 0
    assert "funding_zscore" in features
    assert "realized_volatility_pct_per_candle" in features
    assert result["coverage"]["total"] == 9
    assert "top-trader" in " ".join(result["limitations"]).lower()


def test_futures_research_does_not_count_un_timestamped_sections_as_complete():
    now, payloads = fixture_payloads()
    payloads["/fapi/v1/klines"] = make_candles(now)
    payloads["/fapi/v1/premiumIndex"].pop("time")

    def http_get(url, timeout):
        return json.dumps(payloads[urlparse(url).path]).encode()

    result = BinanceFuturesResearchAdapter(http_get=http_get).get_research("BTCUSDT")
    assert result["sections"]["mark_funding"]["status"] == "timestamp_unavailable"
    assert result["research_status"] == "partial"
    assert result["coverage"]["available"] + result["coverage"]["stale"] + result["coverage"]["unavailable"] == result["coverage"]["total"]


def test_futures_research_cache_prevents_repeat_provider_requests():
    now, payloads = fixture_payloads()
    payloads["/fapi/v1/klines"] = make_candles(now)
    calls = []

    def http_get(url, timeout):
        calls.append(url)
        return json.dumps(payloads[urlparse(url).path]).encode()

    adapter = BinanceFuturesResearchAdapter(http_get=http_get)
    first = adapter.get_research("BTCUSDT")
    second = adapter.get_research("BTCUSDT")
    assert len(calls) == 9
    assert first["cache_status"] == "fresh"
    assert second["cache_status"] == "cached"
    assert second["cache_age_seconds"] >= 0


def test_parallel_requests_for_same_contract_share_one_refresh():
    now, payloads = fixture_payloads()
    payloads["/fapi/v1/klines"] = make_candles(now)
    calls = []
    calls_lock = threading.Lock()

    def http_get(url, timeout):
        with calls_lock:
            calls.append(url)
        time.sleep(0.002)
        return json.dumps(payloads[urlparse(url).path]).encode()

    adapter = BinanceFuturesResearchAdapter(http_get=http_get)
    start = threading.Barrier(2)
    results = []

    def worker():
        start.wait()
        results.append(adapter.get_research("BTCUSDT"))

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=5)

    assert all(not thread.is_alive() for thread in threads)
    assert len(calls) == 9
    assert len(results) == 2
    assert {item["cache_status"] for item in results} == {"fresh", "cached"}


def test_futures_research_rejects_invalid_symbol_interval_and_limit():
    adapter = BinanceFuturesResearchAdapter(http_get=lambda *_: b"{}")
    with pytest.raises(ValueError):
        adapter.get_research("BTC/USDT")
    with pytest.raises(ValueError):
        adapter.get_research("BTCUSDT", interval="2m")
    with pytest.raises(ValueError):
        adapter.get_research("BTCUSDT", limit=10)


def test_futures_research_honors_rate_limit_cooldown_without_retry_storm():
    calls = []

    def http_get(url, timeout):
        calls.append(url)
        raise BinanceFuturesResearchError(
            "rate limited", status_code=429, retry_after="120"
        )

    adapter = BinanceFuturesResearchAdapter(http_get=http_get)
    result = adapter.get_research("BTCUSDT")
    assert len(calls) == 1
    assert result["research_status"] == "unavailable"
    assert result["sections"]["server_time"]["status"] == "unavailable"
    assert result["sections"]["candles"]["error"]["upstream_status"] == 429


def test_futures_research_stops_request_burst_after_upstream_503():
    calls = []

    def http_get(url, timeout):
        calls.append(url)
        raise BinanceFuturesResearchError("upstream unavailable", status_code=503)

    result = BinanceFuturesResearchAdapter(http_get=http_get).get_research("BTCUSDT")
    assert len(calls) == 1
    assert result["research_status"] == "unavailable"
    assert result["sections"]["server_time"]["error"]["upstream_status"] == 503
    assert result["sections"]["server_time"]["error"]["retry_after"] == "5"


def test_futures_research_never_treats_unclosed_or_timestamp_missing_candles_as_closed():
    now, payloads = fixture_payloads()
    payloads["/fapi/v1/klines"] = make_candles(now)

    def http_get(url, timeout):
        path = urlparse(url).path
        return json.dumps(payloads[path]).encode()

    adapter = BinanceFuturesResearchAdapter(http_get=http_get)
    result = adapter.get_research("BTCUSDT")
    candles = result["sections"]["candles"]["data"]
    assert len(candles) == 3
    assert all(row["close_time_ms"] < now for row in candles)


def test_section_receipt_timestamp_is_captured_after_upstream_response():
    completed_at = []

    def delayed_response(path, params=None):
        time.sleep(0.02)
        completed_at.append(datetime.now(timezone.utc))
        return {"time": int(completed_at[0].timestamp() * 1000)}, "https://fapi.binance.com" + path

    adapter = BinanceFuturesResearchAdapter(http_get=lambda *_: b"{}")
    adapter._get_json = delayed_response
    section = adapter._section(
        "mark_funding", "/fapi/v1/premiumIndex",
        expected_type=dict, max_age_ms=30_000,
    )

    received_at = datetime.fromisoformat(section["received_at"])
    assert received_at >= completed_at[0]
    assert section["freshness"]["status"] == "fresh"


def test_futures_research_marks_malformed_kline_json_unavailable():
    now, payloads = fixture_payloads()

    def http_get(url, timeout):
        path = urlparse(url).path
        if path == "/fapi/v1/klines":
            return b"{malformed"
        return json.dumps(payloads[path]).encode()

    result = BinanceFuturesResearchAdapter(http_get=http_get).get_research("BTCUSDT")

    assert result["sections"]["candles"]["status"] == "unavailable"
    assert "malformed JSON" in result["sections"]["candles"]["error"]["message"]
    assert result["research_status"] == "partial"


def test_futures_research_marks_wrong_server_time_shape_unavailable_without_guessing():
    now, payloads = fixture_payloads()
    payloads["/fapi/v1/time"] = []
    payloads["/fapi/v1/klines"] = make_candles(now)

    def http_get(url, timeout):
        return json.dumps(payloads[urlparse(url).path]).encode()

    result = BinanceFuturesResearchAdapter(http_get=http_get).get_research("BTCUSDT")

    assert result["sections"]["server_time"]["status"] == "unavailable"
    assert "invalid server_time response shape" in result["sections"]["server_time"]["error"]["message"]
    # A fresh premiumIndex timestamp is an explicit exchange-time fallback.
    assert result["sections"]["candles"]["status"] == "available"
    assert result["sections"]["candles"]["finality_reference"] == "mark_funding_time_fallback"


def test_futures_research_stops_all_sections_after_http_451_without_retrying():
    calls = []

    def restricted_http_get(url, timeout):
        calls.append(url)
        raise BinanceFuturesResearchError("region restricted", status_code=451)

    result = BinanceFuturesResearchAdapter(http_get=restricted_http_get).get_research("BTCUSDT")

    assert len(calls) == 1
    assert result["research_status"] == "unavailable"
    assert result["coverage"]["unavailable"] == result["coverage"]["total"]
    assert all(
        section["error"]["upstream_status"] == 451
        for section in result["sections"].values()
    )


def test_futures_cache_hit_recalculates_freshness_and_coverage():
    adapter = BinanceFuturesResearchAdapter(http_get=lambda *_: b"{}")
    now = datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc)
    report = {
        "sections": {
            "server_time": {
                "status": "available", "source_timestamp": (now - timedelta(seconds=20)).isoformat(),
                "freshness": {"status": "fresh", "age_ms": 0, "max_age_ms": 15_000},
            },
            "mark_funding": {
                "status": "available", "source_timestamp": (now - timedelta(seconds=10)).isoformat(),
                "freshness": {"status": "fresh", "age_ms": 0, "max_age_ms": 30_000},
            },
            "candles": {
                "status": "available", "source_timestamp": (now - timedelta(hours=1)).isoformat(),
                "freshness": {"status": "fresh", "age_ms": 0, "max_age_ms": 7_200_000},
            },
            "unavailable": {
                "status": "unavailable", "source_timestamp": None,
                "freshness": {"status": "unavailable", "age_ms": None, "max_age_ms": 30_000},
            },
        },
    }
    refreshed = adapter._refresh_cached_report(report, now)
    assert refreshed["sections"]["server_time"]["status"] == "stale"
    assert refreshed["sections"]["mark_funding"]["status"] == "available"
    assert refreshed["sections"]["candles"]["status"] == "available"
    assert refreshed["sections"]["unavailable"]["status"] == "unavailable"
    assert refreshed["coverage"] == {"available": 2, "stale": 1, "unavailable": 1, "total": 4}
    assert refreshed["research_status"] == "partial"
    assert report["sections"]["server_time"]["status"] == "available"


def test_futures_candles_reject_stale_premium_index_time_fallback():
    now, payloads = fixture_payloads()
    payloads["/fapi/v1/time"] = []
    payloads["/fapi/v1/premiumIndex"]["time"] = now - 60_000
    payloads["/fapi/v1/klines"] = make_candles(now)

    def http_get(url, timeout):
        return json.dumps(payloads[urlparse(url).path]).encode()

    result = BinanceFuturesResearchAdapter(http_get=http_get).get_research("BTCUSDT")
    assert result["sections"]["server_time"]["status"] == "unavailable"
    assert result["sections"]["mark_funding"]["status"] == "stale"
    assert result["sections"]["candles"]["status"] == "unavailable"
    assert result["sections"]["candles"]["finality_reference"] is None


def test_futures_error_section_keeps_exact_query_in_source_url():
    now, payloads = fixture_payloads()
    payloads["/fapi/v1/klines"] = make_candles(now)

    def http_get(url, timeout):
        path = urlparse(url).path
        if path == "/fapi/v1/premiumIndex":
            raise BinanceFuturesResearchError("provider unavailable", status_code=503, retry_after="5")
        return json.dumps(payloads[path]).encode()

    result = BinanceFuturesResearchAdapter(http_get=http_get).get_research("BTCUSDT")
    section = result["sections"]["mark_funding"]
    assert section["status"] == "unavailable"
    assert section["source_url"].endswith("/fapi/v1/premiumIndex?symbol=BTCUSDT")
    assert section["error"]["upstream_status"] == 503


def test_provider_418_cooldown_is_persisted_and_reloaded_by_new_adapter(tmp_path):
    store = ScanJobStore(str(tmp_path / "provider-cooldown.sqlite3"))
    calls = []

    def blocked_http(url, timeout):
        calls.append(url)
        raise BinanceFuturesResearchError("Binance HTTP 418", status_code=418)

    first = BinanceFuturesResearchAdapter(http_get=blocked_http)
    first.configure_cooldown_store(store)
    with pytest.raises(BinanceFuturesResearchError) as blocked:
        first._get_json("/fapi/v1/time")
    assert blocked.value.status_code == 418
    assert len(calls) == 1

    persisted = store.get_provider_cooldown("binance_futures")
    assert persisted is not None
    assert persisted["status_code"] == 418
    assert persisted["cooldown_until_ms"] > int(time.time() * 1000)

    restarted_calls = []

    def should_not_call_exchange(url, timeout):
        restarted_calls.append(url)
        return b'{"serverTime": 1234567890000}'

    restarted = BinanceFuturesResearchAdapter(http_get=should_not_call_exchange)
    restarted.configure_cooldown_store(ScanJobStore(str(tmp_path / "provider-cooldown.sqlite3")))
    with pytest.raises(BinanceFuturesResearchError) as paused:
        restarted._get_json("/fapi/v1/time")

    assert paused.value.status_code == 418
    assert int(paused.value.retry_after) >= 1
    assert restarted_calls == []


def test_expired_persisted_provider_cooldown_is_cleared_before_request(tmp_path):
    store = ScanJobStore(str(tmp_path / "expired-provider-cooldown.sqlite3"))
    store.set_provider_cooldown(
        "binance_futures",
        int(time.time() * 1000) - 1,
        418,
        "expired ban",
    )
    calls = []

    def http_get(url, timeout):
        calls.append(url)
        return b'{"serverTime": 1234567890000}'

    adapter = BinanceFuturesResearchAdapter(http_get=http_get)
    adapter.configure_cooldown_store(store)
    payload, _ = adapter._get_json("/fapi/v1/time")

    assert payload["serverTime"] == 1234567890000
    assert len(calls) == 1
    assert store.get_provider_cooldown("binance_futures") is None


def test_provider_cooldown_store_failure_fails_closed():
    class BrokenCooldownStore:
        def get_provider_cooldown(self, provider):
            raise RuntimeError("database unavailable")

    calls = []
    adapter = BinanceFuturesResearchAdapter(
        http_get=lambda url, timeout: calls.append(url) or b'{"ok": true}'
    )
    adapter.configure_cooldown_store(BrokenCooldownStore())

    with pytest.raises(BinanceFuturesResearchError) as error:
        adapter._get_json("/fapi/v1/time")

    assert error.value.status_code == 503
    assert calls == []
