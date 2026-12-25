import json
import threading
import time
from datetime import datetime, timezone, timedelta
from urllib.parse import urlparse, parse_qs

import pytest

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


def test_futures_scalping_snapshot_uses_only_server_time_closed_short_candles_and_public_data():
    now = int(datetime.now(timezone.utc).timestamp() * 1000) - 5_000
    calls = []

    def klines(interval):
        step = {"1m": 60_000, "5m": 300_000, "15m": 900_000}[interval]
        start = now - 100 * step
        rows = []
        for index in range(100):
            open_ms = start + index * step
            price = 100 + index * 0.01
            rows.append([open_ms, str(price), str(price + 0.1), str(price - 0.1),
                         str(price + 0.05), "100", open_ms + step - 1,
                         "10000", 10, "60", "6000", "0"])
        return rows

    payloads = {
        "/fapi/v1/time": {"serverTime": now},
        "/fapi/v1/premiumIndex": {"symbol": "BTCUSDT", "markPrice": "101",
            "indexPrice": "100", "lastFundingRate": "0.0001",
            "nextFundingTime": now + 1000, "time": now},
        "/fapi/v1/openInterest": {"symbol": "BTCUSDT", "openInterest": "100", "time": now},
        "/fapi/v1/depth": {"lastUpdateId": 1, "E": now, "T": now,
            "bids": [["100", "2"]], "asks": [["100.02", "3"]]},
        "/fapi/v1/trades": [{"id": 1, "price": "100.01", "qty": "2", "time": now - 1000}],
    }

    def http_get(url, timeout):
        calls.append(url)
        parsed = urlparse(url)
        if parsed.path == "/fapi/v1/klines":
            interval = parse_qs(parsed.query)["interval"][0]
            return json.dumps(klines(interval)).encode()
        return json.dumps(payloads[parsed.path]).encode()

    result = BinanceFuturesResearchAdapter(http_get=http_get).get_scalping_research("btcusdt")
    assert result["research_type"] == "binance_usdm_futures_scalping_evidence"
    assert result["exchange"] == "binance_futures"
    assert result["symbol"] == "BTCUSDT"
    assert result["endpoint_attempt_count"] == 8
    assert len(calls) == 8
    assert {row["timeframe"] for row in result["timeframes"]} == {"1m", "5m", "15m"}
    assert all(row["status"] == "available" for row in result["timeframes"])
    assert all(row["finality_reference"] == "binance_server_time" for row in result["timeframes"])
    assert all(len(row["candles"]) == 100 for row in result["timeframes"])
    assert result["recent_trade"]["price"] == "100.01"
    assert result["order_book"]["spread_bps"] > 0
    assert result["mark_funding"]["mark_price"] == "101"
    assert result["open_interest"]["exchange"] == "binance_futures"
    assert result["open_interest"]["symbol"] == "BTCUSDT"


def test_futures_scalping_snapshot_does_not_use_mark_price_as_server_time_fallback():
    payloads = {
        "/fapi/v1/time": [],
        "/fapi/v1/premiumIndex": {"symbol": "BTCUSDT", "markPrice": "101",
            "indexPrice": "100", "lastFundingRate": "0.0001",
            "nextFundingTime": 0, "time": int(datetime.now(timezone.utc).timestamp() * 1000)},
        "/fapi/v1/openInterest": {"symbol": "BTCUSDT", "openInterest": "100",
            "time": int(datetime.now(timezone.utc).timestamp() * 1000)},
        "/fapi/v1/depth": {"lastUpdateId": 1, "E": 0, "T": 0, "bids": [], "asks": []},
        "/fapi/v1/trades": [],
    }

    def http_get(url, timeout):
        parsed = urlparse(url)
        if parsed.path == "/fapi/v1/klines":
            return json.dumps([]).encode()
        return json.dumps(payloads[parsed.path]).encode()

    result = BinanceFuturesResearchAdapter(http_get=http_get).get_scalping_research("BTCUSDT")
    assert result["server_time"]["status"] == "unavailable"
    assert result["endpoint_attempt_count"] == len(calls) == 1
    assert all(row["status"] == "unavailable" for row in result["timeframes"])
    assert result["provider_errors"]
    assert result["provider_errors"][0]["component"] == "server_time"
    assert all(row["finality_reference"] is None for row in result["timeframes"])


def test_futures_scalping_candidate_universe_ranks_only_fresh_tradable_usdt_perpetuals():
    now = int(datetime.now(timezone.utc).timestamp() * 1000) - 2_000
    calls = []
    exchange_info = {"symbols": [
        {"symbol": "BTCUSDT", "status": "TRADING", "contractType": "PERPETUAL", "baseAsset": "BTC", "quoteAsset": "USDT"},
        {"symbol": "ETHUSDT", "status": "TRADING", "contractType": "PERPETUAL", "baseAsset": "ETH", "quoteAsset": "USDT"},
        {"symbol": "USDCUSDT", "status": "TRADING", "contractType": "PERPETUAL", "baseAsset": "USDC", "quoteAsset": "USDT"},
        {"symbol": "OLDUSDT", "status": "TRADING", "contractType": "PERPETUAL", "baseAsset": "OLD", "quoteAsset": "USDT"},
        {"symbol": "CLOSEDUSDT", "status": "SETTLING", "contractType": "PERPETUAL", "baseAsset": "CLOSED", "quoteAsset": "USDT"},
    ]}
    tickers = [
        {"symbol": "BTCUSDT", "quoteVolume": "100000000", "lastPrice": "100", "priceChangePercent": "2.5", "closeTime": now},
        {"symbol": "ETHUSDT", "quoteVolume": "50000000", "lastPrice": "50", "priceChangePercent": "-1.2", "closeTime": now},
        {"symbol": "USDCUSDT", "quoteVolume": "200000000", "lastPrice": "1", "priceChangePercent": "0.01", "closeTime": now},
        {"symbol": "OLDUSDT", "quoteVolume": "70000000", "lastPrice": "2", "priceChangePercent": "8", "closeTime": now - 120_000},
        {"symbol": "CLOSEDUSDT", "quoteVolume": "90000000", "lastPrice": "3", "priceChangePercent": "4", "closeTime": now},
    ]

    def http_get(url, timeout):
        calls.append(url)
        path = urlparse(url).path
        if path.endswith("/time"):
            return json.dumps({"serverTime": now}).encode()
        return json.dumps(exchange_info if path.endswith("exchangeInfo") else tickers).encode()

    adapter = BinanceFuturesResearchAdapter(http_get=http_get)
    result = adapter.get_scalping_candidates(limit=2)
    assert len(calls) == 3
    assert result["server_time"] is not None
    assert result["research_type"] == "binance_usdm_futures_scalping_candidate_universe"
    assert [row["symbol"] for row in result["candidates"]] == ["BTCUSDT", "ETHUSDT"]
    assert result["candidates"][0]["quote_volume_24h"] == 100_000_000
    assert all(row["data_status"] == "fresh_24h_ticker" and row["live_verified"] is False for row in result["candidates"])
    assert result["stale_or_invalid_tickers_excluded"] == 1


def test_futures_scalping_candidate_universe_is_cached_and_validates_limit():
    calls = []

    def http_get(url, timeout):
        calls.append(url)
        path = urlparse(url).path
        if path.endswith("exchangeInfo"):
            return json.dumps({"symbols": []}).encode()
        if path.endswith("ticker/24hr"):
            return json.dumps([]).encode()
        return json.dumps({"serverTime": int(datetime.now(timezone.utc).timestamp() * 1000)}).encode()

    adapter = BinanceFuturesResearchAdapter(http_get=http_get)
    first = adapter.get_scalping_candidates(limit=5)
    second = adapter.get_scalping_candidates(limit=5)
    assert len(calls) == 3
    assert first["cache_status"] == "fresh"
    assert second["cache_status"] == "cached"
    with pytest.raises(ValueError):
        adapter.get_scalping_candidates(limit=21)
    with pytest.raises(ValueError):
        adapter.get_scalping_candidates(min_quote_volume=True)


def test_futures_scalping_candidate_cache_refreshes_instead_of_returning_partial_stale_list():
    calls = []
    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)

    def http_get(url, timeout):
        calls.append(url)
        path = urlparse(url).path
        if path.endswith("exchangeInfo"):
            payload = {"symbols": [
                {"symbol": "BTCUSDT", "status": "TRADING", "contractType": "PERPETUAL", "baseAsset": "BTC", "quoteAsset": "USDT"},
                {"symbol": "ETHUSDT", "status": "TRADING", "contractType": "PERPETUAL", "baseAsset": "ETH", "quoteAsset": "USDT"},
            ]}
        elif path.endswith("ticker/24hr"):
            payload = [{
                "symbol": "ETHUSDT", "quoteVolume": "50000000", "lastPrice": "100",
                "priceChangePercent": "1.5", "closeTime": now_ms,
            }]
        else:
            payload = {"serverTime": now_ms}
        return json.dumps(payload).encode()

    adapter = BinanceFuturesResearchAdapter(http_get=http_get)
    old = (datetime.now(timezone.utc) - timedelta(minutes=2)).isoformat()
    adapter._cache[("FUTURES_SCALPING_CANDIDATES", "USDT:10000000", 5)] = (time.monotonic(), {
        "server_time": datetime.now(timezone.utc).isoformat(),
        "candidates": [{"symbol": "BTCUSDT", "source_timestamp": old, "source_age_ms": 0}],
        "returned_candidates": 1, "stale_or_invalid_tickers_excluded": 0,
    })

    report = adapter.get_scalping_candidates(limit=5)
    assert report["cache_status"] == "fresh"
    assert [row["symbol"] for row in report["candidates"]] == ["ETHUSDT"]
    assert report["returned_candidates"] == 1
    assert len(calls) == 3


def test_futures_scalping_candidate_cache_refreshes_when_cached_server_time_is_invalid():
    calls = []
    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)

    def http_get(url, timeout):
        calls.append(url)
        path = urlparse(url).path
        payload = {"symbols": []} if path.endswith("exchangeInfo") else (
            [] if path.endswith("ticker/24hr") else {"serverTime": now_ms}
        )
        return json.dumps(payload).encode()

    adapter = BinanceFuturesResearchAdapter(http_get=http_get)
    adapter._cache[("FUTURES_SCALPING_CANDIDATES", "USDT:10000000", 5)] = (time.monotonic(), {
        "server_time": "not-a-timestamp", "candidates": [],
        "returned_candidates": 0, "stale_or_invalid_tickers_excluded": 0,
    })

    report = adapter.get_scalping_candidates(limit=5)
    assert report["cache_status"] == "fresh"
    assert len(calls) == 3


def test_futures_scalping_candidate_cache_refreshes_when_candidate_container_is_malformed():
    calls = []
    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)

    def http_get(url, timeout):
        calls.append(url)
        path = urlparse(url).path
        if path.endswith("exchangeInfo"):
            payload = {"symbols": [
                {"symbol": "BTCUSDT", "status": "TRADING", "contractType": "PERPETUAL", "baseAsset": "BTC", "quoteAsset": "USDT"},
                {"symbol": "ETHUSDT", "status": "TRADING", "contractType": "PERPETUAL", "baseAsset": "ETH", "quoteAsset": "USDT"},
            ]}
        elif path.endswith("ticker/24hr"):
            payload = [{
                "symbol": "ETHUSDT", "quoteVolume": "50000000", "lastPrice": "100",
                "priceChangePercent": "1.5", "closeTime": now_ms,
            }]
        else:
            payload = {"serverTime": now_ms}
        return json.dumps(payload).encode()

    adapter = BinanceFuturesResearchAdapter(http_get=http_get)
    adapter._cache[("FUTURES_SCALPING_CANDIDATES", "USDT:10000000", 5)] = (time.monotonic(), {
        "server_time": datetime.now(timezone.utc).isoformat(),
        "candidates": None,
        "returned_candidates": 0, "stale_or_invalid_tickers_excluded": 0,
    })

    report = adapter.get_scalping_candidates(limit=5)
    assert report["cache_status"] == "fresh"
    assert [row["symbol"] for row in report["candidates"]] == ["ETHUSDT"]
    assert report["returned_candidates"] == 1
    assert len(calls) == 3


def test_futures_scalping_candidate_universe_stops_if_server_time_is_unavailable():
    calls = []

    def http_get(url, timeout):
        calls.append(url)
        path = urlparse(url).path
        if path.endswith("exchangeInfo"):
            return json.dumps({"symbols": []}).encode()
        if path.endswith("ticker/24hr"):
            return json.dumps([]).encode()
        return json.dumps({"notServerTime": 1}).encode()

    adapter = BinanceFuturesResearchAdapter(http_get=http_get)
    with pytest.raises(BinanceFuturesResearchError):
        adapter.get_scalping_candidates(limit=5)
    assert len(calls) == 3
    assert urlparse(calls[-1]).path == "/fapi/v1/time"


def test_futures_scalping_snapshot_stops_followup_requests_after_provider_restriction():
    calls = []

    def http_get(url, timeout):
        calls.append(url)
        if urlparse(url).path == "/fapi/v1/time":
            raise BinanceFuturesResearchError("region restricted", status_code=451)
        raise AssertionError("No upstream request should follow a provider restriction.")

    adapter = BinanceFuturesResearchAdapter(http_get=http_get)
    result = adapter.get_scalping_research("BTCUSDT")

    assert len(calls) == 1
    assert urlparse(calls[0]).path == "/fapi/v1/time"
    assert result["server_time"]["status"] == "unavailable"
    assert all(row["status"] == "unavailable" for row in result["timeframes"])
    assert result["provider_errors"]
    assert all(error["upstream_status"] == 451 for error in result["provider_errors"])


def test_futures_scalping_snapshot_stops_after_restriction_on_later_endpoint():
    calls = []
    server_time = int(datetime.now(timezone.utc).timestamp() * 1000)

    def http_get(url, timeout):
        calls.append(url)
        path = urlparse(url).path
        if path == "/fapi/v1/time":
            return json.dumps({"serverTime": server_time}).encode()
        if path == "/fapi/v1/premiumIndex":
            raise BinanceFuturesResearchError("access forbidden", status_code=403)
        raise AssertionError("No upstream request should follow a provider restriction.")

    adapter = BinanceFuturesResearchAdapter(http_get=http_get)
    result = adapter.get_scalping_research("BTCUSDT")

    assert [urlparse(url).path for url in calls] == [
        "/fapi/v1/time", "/fapi/v1/premiumIndex",
    ]
    assert result["endpoint_attempt_count"] == len(calls) == 2
    assert all(row["status"] == "unavailable" for row in result["timeframes"])
    assert len(result["provider_errors"]) == 1
    assert result["provider_errors"][0]["component"] == "mark_funding"
    assert result["provider_errors"][0]["upstream_status"] == 403


@pytest.mark.parametrize("value", [True, False])
def test_futures_adapter_finite_rejects_boolean_values(value):
    assert BinanceFuturesResearchAdapter._finite(value) is None


@pytest.mark.parametrize("field", ["lastPrice", "priceChangePercent"])
def test_futures_scalping_candidate_universe_rejects_boolean_market_numbers(field):
    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000) - 2_000
    exchange_info = {"symbols": [{
        "symbol": "BTCUSDT", "status": "TRADING", "contractType": "PERPETUAL",
        "baseAsset": "BTC", "quoteAsset": "USDT",
    }]}
    ticker = {
        "symbol": "BTCUSDT", "quoteVolume": "50000000",
        "lastPrice": "100", "priceChangePercent": "1.5",
        "closeTime": now_ms,
    }
    ticker[field] = True

    def http_get(url, timeout):
        path = urlparse(url).path
        if path.endswith("/exchangeInfo"):
            payload = exchange_info
        elif path.endswith("/ticker/24hr"):
            payload = [ticker]
        else:
            payload = {"serverTime": now_ms}
        return json.dumps(payload).encode()

    result = BinanceFuturesResearchAdapter(http_get=http_get).get_scalping_candidates(limit=5)
    assert result["candidates"] == []
    assert result["stale_or_invalid_tickers_excluded"] == 1



def test_futures_scalping_endpoint_attempt_count_excludes_shared_cooldown_rejections():
    calls = []

    def http_get(url, timeout):
        calls.append(url)
        raise BinanceFuturesResearchError("temporary upstream failure", status_code=503)

    result = BinanceFuturesResearchAdapter(http_get=http_get).get_scalping_research("BTCUSDT")

    # The first actual request receives HTTP 503 and activates the adapter cooldown.
    # Later logical endpoint lookups are rejected locally and must not inflate this count.
    assert len(calls) == 1
    assert result["endpoint_attempt_count"] == len(calls)
    assert result["signal"] if "signal" in result else result["research_type"] == "binance_usdm_futures_scalping_evidence"
