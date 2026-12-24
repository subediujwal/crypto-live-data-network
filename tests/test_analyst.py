from app.analysis.analyst import build_analyst_report


def _timeframe_rows(count=5, trend="bullish"):
    analysis = {
        "trend": trend,
        "rsi_14": 62.0 if trend == "bullish" else 38.0,
        "macd_histogram": 1.25 if trend == "bullish" else -1.25,
        "breakout": trend,
        "market_structure": "higher_highs_higher_lows" if trend == "bullish" else "lower_highs_lower_lows",
        "atr_14": 10.0,
        "support_levels": [95.0],
        "resistance_levels": [105.0],
        "sample_size": 250,
    }
    return [
        {"timeframe": timeframe, "analysis": analysis, "analysis_candle_count": 250,
         "data_status": "historical_ohlcv", "source": "binance", "received_at": "2026-12-24T12:00:00+00:00"}
        for timeframe in ("15m", "1h", "4h", "6h", "1d")[:count]
    ]


def _exchanges():
    return [
        {"exchange":"binance","symbol":"BTCUSDT","price":"100","quote_currency":"USDT",
         "data_status":"verified_recent_trade","live_verified":True,"source_timestamp":"2026-12-24T12:00:00+00:00"},
        {"exchange":"coinbase","symbol":"BTC-USD","price":"100.1","quote_currency":"USD",
         "data_status":"verified_recent_trade","live_verified":True,"source_timestamp":"2026-12-24T12:00:01+00:00"},
        {"exchange":"bybit","symbol":"BTCUSDT","price":"100.2","quote_currency":"USDT",
         "data_status":"exchange_ticker_snapshot_unverified","live_verified":False},
        {"exchange":"kraken","symbol":"XBTUSD","price":"100.0","quote_currency":"USD",
         "data_status":"exchange_ticker_snapshot_unverified","live_verified":False},
    ]


def test_analyst_report_builds_conditional_scenarios_with_transparent_confidence():
    report = build_analyst_report("btcusdt", _timeframe_rows(), _exchanges())
    assert report["symbol"] == "BTCUSDT"
    assert report["research_status"] == "conditional_scenarios"
    assert report["research_bias"] == "bullish_research_bias"
    assert report["current_market"]["price"] == 100.0
    assert report["current_market"]["source"] == "binance"
    assert report["current_market"]["live_verified"] is True
    assert report["data_quality"]["status"] == "verified"
    assert report["data_quality"]["successful_timeframes"] == 5
    assert report["scenarios"]["bullish"]["entry_reference_range"]["trigger"] == 105.0
    assert report["scenarios"]["bullish"]["invalidation_level"] == 95.0
    assert report["scenarios"]["bullish"]["risk_reward"]["target_1"] == 1.5
    assert report["scenarios"]["bearish"]["direction"] == "bearish"
    assert report["scenarios"]["bullish"]["confidence"]["score"] > report["scenarios"]["bearish"]["confidence"]["score"]
    assert report["confidence_methodology"]["is_probability"] is False
    assert report["is_trading_signal"] is False
    assert report["execution_enabled"] is False


def test_analyst_withholds_scenarios_without_fresh_verified_reference_price():
    exchanges = [
        {"exchange":"binance","symbol":"BTCUSDT","price":"100","quote_currency":"USDT",
         "data_status":"stale_trade","live_verified":False}
    ]
    report = build_analyst_report("BTCUSDT", _timeframe_rows(), exchanges)
    assert report["research_status"] == "no_opportunity"
    assert report["research_bias"] == "insufficient_data"
    assert report["scenarios"]["bullish"] is None
    assert report["scenarios"]["bearish"] is None
    assert any("fresh verified" in reason for reason in report["no_opportunity_reasons"])


def test_analyst_degrades_when_too_few_timeframes_are_available():
    report = build_analyst_report("BTCUSDT", _timeframe_rows(2), _exchanges())
    assert report["data_quality"]["status"] == "degraded"
    assert report["research_status"] == "no_opportunity"
    assert report["scenarios"]["bullish"] is None


def test_analyst_preserves_unverified_exchange_tickers_without_counting_them_as_verified():
    report = build_analyst_report("BTCUSDT", _timeframe_rows(), _exchanges()[2:])
    assert report["data_quality"]["verified_recent_trade_venues"] == 0
    assert report["current_market"]["live_verified"] is False
    assert report["scenarios"]["bullish"] is None


def test_analyst_does_not_compute_spread_between_usd_and_usdt_quotes():
    report = build_analyst_report("BTCUSDT", _timeframe_rows(), _exchanges())
    assert report["data_quality"]["verified_recent_trade_venues"] == 2
    assert report["data_quality"]["comparable_verified_venues"] == 1
    assert report["data_quality"]["venue_spread_pct"] is None


def test_analyst_computes_spread_only_for_matching_quote_currencies():
    exchanges = _exchanges()
    exchanges[1]["quote_currency"] = "USDT"
    report = build_analyst_report("BTCUSDT", _timeframe_rows(), exchanges)
    assert report["data_quality"]["comparable_verified_venues"] == 2
    assert report["data_quality"]["venue_spread_pct"] > 0
