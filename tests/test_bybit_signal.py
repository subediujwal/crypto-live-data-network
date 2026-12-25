from datetime import datetime, timedelta, timezone

from app.analysis.bybit_signal import build_bybit_signal_report, TIMEFRAMES, INTERVAL_MS


def _iso(value):
    return value.isoformat()


def _market(symbol, interval, now):
    step = INTERVAL_MS[interval]
    now_ms = int(now.timestamp() * 1000)
    latest_open_ms = (now_ms // step) * step - step
    candles = []
    for index in range(60):
        open_ms = latest_open_ms - (59-index) * step
        opened = datetime.fromtimestamp(open_ms / 1000, timezone.utc)
        closed = opened + timedelta(milliseconds=step)
        base = 100 + index * 0.2 + (index % 5) * 0.08
        candles.append({
            "open_time": _iso(opened), "close_time": _iso(closed),
            "open": str(base - 0.05), "high": str(base + 0.4),
            "low": str(base - 0.4), "close": str(base),
            "volume": "10", "is_closed": closed <= now,
        })
    return {
        "exchange": "bybit", "category": "spot", "symbol": symbol,
        "timeframe": interval, "source": "Bybit Spot OHLCV",
        "source_url": "https://api.bybit.com/v5/market/kline",
        "source_timestamp": _iso(now), "source_timestamp_ms": int(now.timestamp() * 1000), "source_age_ms": 0,
        "received_at": _iso(now), "candles": candles,
    }


def _trade(symbol, now):
    event = now - timedelta(seconds=2)
    return {
        "exchange": "bybit", "category": "spot", "symbol": symbol,
        "price": "112", "source": "Bybit Spot recent public trade",
        "source_url": "https://api.bybit.com/v5/market/recent-trade",
        "source_timestamp": _iso(event), "received_at": _iso(now),
        "data_status": "verified_recent_trade", "live_verified": True,
    }


def test_bybit_report_uses_exactly_1h_4h_6h_and_same_venue_trade():
    now = datetime.now(timezone.utc)
    symbol = "BTCUSDT"
    markets = {tf: _market(symbol, tf, now) for tf in TIMEFRAMES}
    report = build_bybit_signal_report(symbol, markets, _trade(symbol, now), _iso(now))
    assert report["timeframes_used"] == ["1h", "4h", "6h"]
    assert [row["timeframe"] for row in report["timeframes"]] == ["1h", "4h", "6h"]
    assert all(row["exchange"] == "bybit" and row["data_status"] == "available" for row in report["timeframes"])
    assert report["current_market"]["live_verified"] is True
    assert report["execution_enabled"] is False


def test_missing_six_hour_window_forces_hold():
    now = datetime.now(timezone.utc)
    symbol = "BTCUSDT"
    markets = {tf: _market(symbol, tf, now) for tf in TIMEFRAMES if tf != "6h"}
    report = build_bybit_signal_report(symbol, markets, _trade(symbol, now), _iso(now))
    assert report["signal"] == "HOLD"
    assert report["data_quality"]["candle_coverage"] == "incomplete"
    assert report["timeframes"][2]["data_status"] == "unavailable"


def test_wrong_venue_trade_forces_hold():
    now = datetime.now(timezone.utc)
    symbol = "BTCUSDT"
    markets = {tf: _market(symbol, tf, now) for tf in TIMEFRAMES}
    trade = {**_trade(symbol, now), "exchange": "binance"}
    report = build_bybit_signal_report(symbol, markets, trade, _iso(now))
    assert report["signal"] == "HOLD"
    assert report["current_market"]["live_verified"] is False


def test_stale_bybit_trade_forces_hold():
    now = datetime.now(timezone.utc)
    symbol = "BTCUSDT"
    markets = {tf: _market(symbol, tf, now) for tf in TIMEFRAMES}
    trade = _trade(symbol, now)
    trade["source_timestamp"] = _iso(now - timedelta(minutes=2))
    report = build_bybit_signal_report(symbol, markets, trade, _iso(now))
    assert report["signal"] == "HOLD"
    assert report["current_market"]["live_verified"] is False

def test_stale_candle_response_receipt_forces_hold_even_when_server_time_matches():
    now = datetime.now(timezone.utc)
    symbol = "BTCUSDT"
    old_received_at = now - timedelta(minutes=2)
    # The exchange timestamp and receipt timestamp agree, but the entire
    # response is old relative to this report. It must not be treated as live.
    markets = {
        tf: _market(symbol, tf, old_received_at)
        for tf in TIMEFRAMES
    }
    report = build_bybit_signal_report(symbol, markets, _trade(symbol, now), _iso(now))
    assert report["signal"] == "HOLD"
    assert report["data_quality"]["candle_coverage"] == "incomplete"
    assert all(row["data_status"] == "unavailable" for row in report["timeframes"])
    assert all("receipt is stale" in row["error"] for row in report["timeframes"])



def test_wrong_venue_or_symbol_candle_forces_hold():
    now = datetime.now(timezone.utc)
    symbol = "BTCUSDT"
    markets = {tf: _market(symbol, tf, now) for tf in TIMEFRAMES}
    markets["4h"]["exchange"] = "binance"
    report = build_bybit_signal_report(symbol, markets, _trade(symbol, now), _iso(now))
    assert report["signal"] == "HOLD"
    assert report["timeframes"][1]["data_status"] == "unavailable"

    markets = {tf: _market(symbol, tf, now) for tf in TIMEFRAMES}
    markets["6h"]["symbol"] = "ETHUSDT"
    report = build_bybit_signal_report(symbol, markets, _trade(symbol, now), _iso(now))
    assert report["signal"] == "HOLD"
    assert report["timeframes"][2]["data_status"] == "unavailable"


def test_wrong_timeframe_and_non_spot_candle_force_hold():
    now = datetime.now(timezone.utc)
    symbol = "BTCUSDT"
    markets = {tf: _market(symbol, tf, now) for tf in TIMEFRAMES}
    markets["1h"]["timeframe"] = "15m"
    markets["4h"]["category"] = "linear"
    report = build_bybit_signal_report(symbol, markets, _trade(symbol, now), _iso(now))
    assert report["signal"] == "HOLD"
    assert report["timeframes"][0]["data_status"] == "unavailable"
    assert report["timeframes"][1]["data_status"] == "unavailable"


def test_candle_gap_and_finality_mismatch_force_hold():
    now = datetime.now(timezone.utc)
    symbol = "BTCUSDT"
    markets = {tf: _market(symbol, tf, now) for tf in TIMEFRAMES}
    for interval in ("1h", "4h", "6h"):
        row = markets[interval]["candles"][20]
        opened = datetime.fromisoformat(row["open_time"]) + timedelta(milliseconds=INTERVAL_MS[interval])
        closed = datetime.fromisoformat(row["close_time"]) + timedelta(milliseconds=INTERVAL_MS[interval])
        row["open_time"], row["close_time"] = _iso(opened), _iso(closed)
    report = build_bybit_signal_report(symbol, markets, _trade(symbol, now), _iso(now))
    assert report["signal"] == "HOLD"
    assert report["data_quality"]["candle_coverage"] == "incomplete"

    markets = {tf: _market(symbol, tf, now) for tf in TIMEFRAMES}
    markets["4h"]["candles"][-1]["is_closed"] = False
    report = build_bybit_signal_report(symbol, markets, _trade(symbol, now), _iso(now))
    assert report["signal"] == "HOLD"
    assert report["timeframes"][1]["data_status"] == "unavailable"


def test_invalid_ohlcv_values_force_hold():
    now = datetime.now(timezone.utc)
    symbol = "BTCUSDT"
    markets = {tf: _market(symbol, tf, now) for tf in TIMEFRAMES}
    markets["1h"]["candles"][10]["high"] = "1"
    markets["4h"]["candles"][10]["volume"] = "NaN"
    markets["6h"]["candles"][10]["open"] = True
    report = build_bybit_signal_report(symbol, markets, _trade(symbol, now), _iso(now))
    assert report["signal"] == "HOLD"
    assert all(row["data_status"] == "unavailable" for row in report["timeframes"])


def test_server_timestamp_mismatch_and_missing_clock_force_hold():
    now = datetime.now(timezone.utc)
    symbol = "BTCUSDT"
    markets = {tf: _market(symbol, tf, now) for tf in TIMEFRAMES}
    markets["1h"]["source_timestamp_ms"] += 10_000
    markets["4h"]["source_age_ms"] = 90_000
    markets["6h"].pop("source_timestamp")
    report = build_bybit_signal_report(symbol, markets, _trade(symbol, now), _iso(now))
    assert report["signal"] == "HOLD"
    assert all(row["data_status"] == "unavailable" for row in report["timeframes"])


def test_wrong_symbol_future_and_invalid_price_trade_force_hold():
    now = datetime.now(timezone.utc)
    symbol = "BTCUSDT"
    markets = {tf: _market(symbol, tf, now) for tf in TIMEFRAMES}
    for changes in (
        {"symbol": "ETHUSDT"},
        {"source_timestamp": _iso(now + timedelta(minutes=1))},
        {"price": "NaN"},
        {"price": True},
        {"category": "linear"},
    ):
        trade = {**_trade(symbol, now), **changes}
        report = build_bybit_signal_report(symbol, markets, trade, _iso(now))
        assert report["signal"] == "HOLD"
        assert report["current_market"]["live_verified"] is False


def test_trade_event_receipt_skew_and_future_receipt_force_hold():
    now = datetime.now(timezone.utc)
    symbol = "BTCUSDT"
    markets = {tf: _market(symbol, tf, now) for tf in TIMEFRAMES}
    trade = _trade(symbol, now)
    trade["received_at"] = _iso(now - timedelta(minutes=1))
    report = build_bybit_signal_report(symbol, markets, trade, _iso(now))
    assert report["signal"] == "HOLD"
    assert report["current_market"]["live_verified"] is False

    trade = _trade(symbol, now)
    trade["received_at"] = _iso(now + timedelta(seconds=20))
    report = build_bybit_signal_report(symbol, markets, trade, _iso(now))
    assert report["signal"] == "HOLD"
    assert report["current_market"]["live_verified"] is False
