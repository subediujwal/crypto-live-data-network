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
        base = 100 + index * 0.048 + (index % 5) * 0.112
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
        "price": "103.4", "source": "Bybit Spot recent public trade",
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
    assert report["signal"] == "HOLD"
    assert report["research_status"] == "potential_setup_awaiting_confirmation"
    assert report["signal_direction"] == "bullish"
    assert report["scenarios"]["bullish"]["status"] == "potential_setup_awaiting_confirmation"
    assert report["historical_validation"]["status"] == "not_performed"
    assert "conditional and inactive until" not in " ".join(report["limitations"])
    assert report["scenarios"]["bullish"]["evidence_strength"]["label"] == "strong"
    assert "not a probability" in report["scenarios"]["bullish"]["evidence_strength"]["meaning"]
    assert report["execution_enabled"] is False


def test_missing_six_hour_window_forces_hold():
    now = datetime.now(timezone.utc)
    symbol = "BTCUSDT"
    markets = {tf: _market(symbol, tf, now) for tf in TIMEFRAMES if tf != "6h"}
    report = build_bybit_signal_report(symbol, markets, _trade(symbol, now), _iso(now))
    assert report["signal"] == "HOLD"
    assert report["data_quality"]["candle_coverage"] == "incomplete"
    assert report["timeframes"][2]["data_status"] == "unavailable"
    assert report["research_status"] == "insufficient_data"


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


def test_actionable_setup_requires_completed_4h_breakout_and_current_trade_above_trigger():
    now = datetime.now(timezone.utc)
    symbol = "BTCUSDT"
    markets = {tf: _market(symbol, tf, now) for tf in TIMEFRAMES}
    candles = markets["4h"]["candles"]
    trigger = max(float(candle["high"]) for candle in candles[-21:-1])
    last = candles[-1]
    last["open"] = str(trigger - 0.05)
    last["low"] = str(trigger - 0.4)
    last["close"] = str(trigger + 0.1)
    last["high"] = str(trigger + 0.4)
    trade = _trade(symbol, now)
    trade["price"] = str(trigger + 0.2)

    report = build_bybit_signal_report(symbol, markets, trade, _iso(now))

    assert report["signal"] == "BUY"
    assert report["research_status"] == "verified_actionable_setup"
    assert report["scenarios"]["bullish"]["activation_evidence"]["confirmed"] is True
    assert report["historical_validation"]["status"] == "not_performed"


def test_valid_but_misaligned_timeframes_are_classified_as_no_trade():
    now = datetime.now(timezone.utc)
    symbol = "BTCUSDT"
    markets = {tf: _market(symbol, tf, now) for tf in TIMEFRAMES}
    for index, candle in enumerate(markets["6h"]["candles"]):
        base = 200 - index * 0.048 - (index % 5) * 0.112
        candle["open"] = str(base + 0.05)
        candle["high"] = str(base + 0.4)
        candle["low"] = str(base - 0.4)
        candle["close"] = str(base)

    report = build_bybit_signal_report(symbol, markets, _trade(symbol, now), _iso(now))

    assert report["data_quality"]["candle_coverage"] == "complete"
    assert report["signal"] == "HOLD"
    assert report["research_status"] == "no_trade"


def test_bearish_potential_setup_remains_hold_until_completed_4h_breakdown():
    now = datetime.now(timezone.utc)
    symbol = "BTCUSDT"
    markets = {}
    for timeframe in TIMEFRAMES:
        market = _market(symbol, timeframe, now)
        for index, candle in enumerate(market["candles"]):
            base = 200 - index * 0.048 - (index % 5) * 0.112
            candle["open"] = str(base + 0.05)
            candle["high"] = str(base + 0.4)
            candle["low"] = str(base - 0.4)
            candle["close"] = str(base)
        markets[timeframe] = market
    trade = _trade(symbol, now)
    trade["price"] = "196.6"

    report = build_bybit_signal_report(symbol, markets, trade, _iso(now))

    assert report["signal"] == "HOLD"
    assert report["research_status"] == "potential_setup_awaiting_confirmation"
    assert report["signal_direction"] == "bearish"


def test_bearish_actionable_setup_requires_completed_4h_breakdown_and_trade_below_trigger():
    now = datetime.now(timezone.utc)
    symbol = "BTCUSDT"
    markets = {}
    for timeframe in TIMEFRAMES:
        market = _market(symbol, timeframe, now)
        for index, candle in enumerate(market["candles"]):
            base = 200 - index * 0.048 - (index % 5) * 0.112
            candle["open"] = str(base + 0.05)
            candle["high"] = str(base + 0.4)
            candle["low"] = str(base - 0.4)
            candle["close"] = str(base)
        markets[timeframe] = market
    candles = markets["4h"]["candles"]
    trigger = min(float(candle["low"]) for candle in candles[-21:-1])
    last = candles[-1]
    last["open"] = str(trigger + 0.05)
    last["high"] = str(trigger + 0.4)
    last["close"] = str(trigger - 0.1)
    last["low"] = str(trigger - 0.4)
    trade = _trade(symbol, now)
    trade["price"] = str(trigger - 0.2)

    report = build_bybit_signal_report(symbol, markets, trade, _iso(now))

    assert report["signal"] == "SELL"
    assert report["research_status"] == "verified_actionable_setup"
    assert report["scenarios"]["bearish"]["activation_evidence"]["confirmed"] is True
