from datetime import datetime, timezone

import pytest

from app import main
from app.analysis.analyst import _normalize_timeframes
from app.analysis.candles import continuity_error, ohlc_error


INTERVAL_MS = 15 * 60 * 1000


def _make_market(symbol, server_time_ms, *, count=60, gap_at=None, boolean_volume_at=None):
    current_bucket = server_time_ms // INTERVAL_MS
    first_open = (current_bucket - count) * INTERVAL_MS
    received_at = datetime.now(timezone.utc).isoformat()
    candles = []
    for index in range(count):
        if gap_at is not None and index >= gap_at:
            open_ms = first_open + (index + 1) * INTERVAL_MS
        else:
            open_ms = first_open + index * INTERVAL_MS
        close_ms = open_ms + INTERVAL_MS - 1
        price = 100.0 + index
        volume = 10.0 + index
        if boolean_volume_at == index:
            volume = True
        candles.append({
            "open_time": datetime.fromtimestamp(open_ms / 1000, timezone.utc).isoformat(),
            "close_time": datetime.fromtimestamp(close_ms / 1000, timezone.utc).isoformat(),
            "open": price,
            "high": price + 2,
            "low": price - 1,
            "close": price + 1,
            "volume": volume,
            "is_closed": close_ms < server_time_ms,
        })
    return {
        "exchange": "binance",
        "symbol": symbol,
        "timeframe": "15m",
        "source": "Binance Spot public REST API",
        "source_url": "https://example.invalid/binance/klines",
        "data_status": "timestamped_candles",
        "received_at": received_at,
        "candles": candles,
    }


def test_analyst_payload_uses_exchange_server_time_and_never_local_clock(monkeypatch):
    symbol = "AUDITUSDT"
    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    market = _make_market(symbol, now_ms)
    calls = []

    def fake_klines(request_symbol, interval, limit, *, server_time_ms=None):
        calls.append((request_symbol, interval, limit, server_time_ms))
        return market

    monkeypatch.setattr(main.binance_adapter, "get_klines", fake_klines)
    payload, cache_status, _cache_age = main._get_binance_analysis_payload(
        symbol, "15m", 60, server_time_ms=now_ms
    )
    assert calls == [(symbol, "15m", 60, now_ms)]
    assert cache_status in ("fresh", "cached")
    assert payload["market"]["completion_time_reference"] == "exchange_server_time"
    assert payload["market"]["last_completed_candle_close_time_ms"] <= now_ms
    assert payload["analysis"]["completed_candles_only"] is True


def test_analyst_cache_reclassifies_forming_candle_against_each_new_server_time(monkeypatch):
    symbol = "CACHEDUSDT"
    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    last_open = (now_ms // INTERVAL_MS) * INTERVAL_MS
    last_close = last_open + INTERVAL_MS - 1
    first_clock = last_close - 100
    second_clock = last_close + 100

    prior = _make_market(symbol, first_clock, count=60)
    prior["received_at"] = datetime.fromtimestamp(first_clock / 1000, timezone.utc).isoformat()
    forming = {
        "open_time": datetime.fromtimestamp(last_open / 1000, timezone.utc).isoformat(),
        "close_time": datetime.fromtimestamp(last_close / 1000, timezone.utc).isoformat(),
        "open": 200.0, "high": 202.0, "low": 199.0, "close": 201.0,
        "volume": 25.0, "is_closed": False,
    }
    prior["candles"].append(forming)
    calls = []
    monkeypatch.setattr(
        main.binance_adapter, "get_klines",
        lambda request_symbol, interval, limit, *, server_time_ms=None:
            calls.append(server_time_ms) or prior,
    )

    first, _status1, _age1 = main._get_binance_analysis_payload(
        symbol, "15m", 61, server_time_ms=first_clock
    )
    second, status2, _age2 = main._get_binance_analysis_payload(
        symbol, "15m", 61, server_time_ms=second_clock
    )
    assert first["analysis"]["sample_size"] == 60
    assert second["analysis"]["sample_size"] == 61
    assert status2 == "cached"
    assert len(calls) == 1


def test_analyst_payload_fails_closed_on_gapped_or_boolean_ohlcv(monkeypatch):
    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    gapped = _make_market("GAPUSDT", now_ms, gap_at=25)
    monkeypatch.setattr(main.binance_adapter, "get_klines", lambda *args, **kwargs: gapped)
    with pytest.raises(main.ExchangeDataError, match="continuity"):
        main._get_binance_analysis_payload("GAPUSDT", "15m", 60, server_time_ms=now_ms)

    boolean = _make_market("BOOLUSDT", now_ms, boolean_volume_at=10)
    monkeypatch.setattr(main.binance_adapter, "get_klines", lambda *args, **kwargs: boolean)
    with pytest.raises(main.ExchangeDataError, match="boolean"):
        main._get_binance_analysis_payload("BOOLUSDT", "15m", 60, server_time_ms=now_ms)


def test_analyst_timeframe_is_unavailable_when_binance_server_time_is_restricted(monkeypatch):
    calls = []

    def restricted_clock():
        raise main.ExchangeDataError("Binance region restricted", status_code=451, retry_after="60")

    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", restricted_clock)
    monkeypatch.setattr(
        main.binance_adapter, "get_klines",
        lambda *args, **kwargs: calls.append(args) or {},
    )
    row = main._load_analyst_timeframe("BTCUSDT", "15m")
    assert row["data_status"] == "unavailable"
    assert row["upstream_status"] == 451
    assert row["retry_after"] == "60"
    assert calls == []


def test_report_normalizer_rejects_timeframe_without_exchange_clock_metadata():
    # A technically large indicator sample is insufficient without verified
    # venue, symbol, completed-candle and exchange-clock provenance.
    now = "2026-12-25T12:00:00+00:00"
    row = {
        "timeframe": "15m",
        "exchange": "binance",
        "symbol": "BTCUSDT",
        "data_status": "historical_ohlcv",
        "source": "Binance Spot public REST API",
        "received_at": now,
        "source_timestamp": 1_798_195_199_000,
        "latest_completed_candle_close_time": 1_798_195_199_000,
        "completion_time_reference": None,
        "completion_time_timestamp": None,
        "completed_candles_only": True,
        "analysis": {"sample_size": 60, "completed_candles_only": True},
    }
    normalized, successful, missing, duplicates, warnings = _normalize_timeframes([row], "BTCUSDT")
    assert successful == []
    assert "15m" in missing
    assert any("exchange-server-time" in warning for warning in warnings)

def test_analyst_timeframe_fetches_exchange_clock_before_binance_candles(monkeypatch):
    symbol = "CLOCKUSDT"
    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    market = _make_market(symbol, now_ms)
    clock_calls = []
    candle_calls = []
    monkeypatch.setattr(
        main.binance_adapter, "get_server_time_ms",
        lambda: clock_calls.append(True) or now_ms,
    )

    def fake_klines(request_symbol, interval, limit, *, server_time_ms=None):
        candle_calls.append((request_symbol, interval, server_time_ms))
        return market

    monkeypatch.setattr(main.binance_adapter, "get_klines", fake_klines)
    row = main._load_analyst_timeframe(symbol, "15m")
    assert row["data_status"] == "historical_ohlcv"
    assert row["completion_time_reference"] == "exchange_server_time"
    assert row["completed_candles_only"] is True
    assert row["source_timestamp"] == row["latest_completed_candle_close_time"]
    assert len(clock_calls) == 1
    assert candle_calls == [(symbol, "15m", now_ms)]

def test_analyst_report_rejects_indicator_sample_count_mismatch():
    from app.analysis.analyst import _normalize_timeframes

    generated = "2026-12-25T12:00:00+00:00"
    server_time_ms = int(datetime.fromisoformat(generated).timestamp() * 1000)
    source_time_ms = server_time_ms - 1_000
    row = {
        "timeframe": "15m",
        "exchange": "binance",
        "symbol": "BTCUSDT",
        "data_status": "historical_ohlcv",
        "source": "Binance Spot public REST API",
        "source_url": "https://example.invalid/binance/klines",
        "received_at": generated,
        "source_timestamp": source_time_ms,
        "latest_completed_candle_close_time": source_time_ms,
        "completion_time_reference": "exchange_server_time",
        "completion_time_timestamp": generated,
        "source_age_ms": 1_000,
        "receipt_age_ms": 0,
        "completed_candles_only": True,
        "analysis_candle_count": 59,
        "analysis": {"sample_size": 60, "completed_candles_only": True},
    }
    normalized, successful, missing, duplicates, warnings = _normalize_timeframes([row], "BTCUSDT")
    assert successful == []
    assert "15m" in missing
    assert any("sample count" in warning.lower() for warning in warnings)
    assert normalized[0]["analysis"] is None
