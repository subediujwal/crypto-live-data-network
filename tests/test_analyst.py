from datetime import datetime, timedelta, timezone

from app.analysis.analyst import TIMEFRAMES, build_analyst_report


GENERATED = "2026-12-25T12:00:00+00:00"
SOURCE_MS = int((datetime.fromisoformat(GENERATED) - timedelta(minutes=1)).timestamp() * 1000)


def _timeframes(*, trend="bullish", missing_indicators=False):
    rows = []
    for timeframe in TIMEFRAMES:
        analysis = {
            "sample_size": 250,
            "completed_candles_only": True,
            "trend": trend,
            "rsi_14": None if missing_indicators else (62.0 if trend == "bullish" else 38.0),
            "macd_histogram": None if missing_indicators else (1.25 if trend == "bullish" else -1.25),
            "breakout": None if missing_indicators else trend,
            "market_structure": None if missing_indicators else (
                "higher_highs_higher_lows" if trend == "bullish" else "lower_highs_lower_lows"
            ),
            "atr_14": 10.0,
            "support_levels": [95.0],
            "resistance_levels": [105.0],
        }
        rows.append({
            "timeframe": timeframe,
            "exchange": "binance",
            "symbol": "BTCUSDT",
            "data_status": "historical_ohlcv",
            "source": "Binance Spot OHLCV",
            "source_url": "https://data-api.binance.vision/api/v3/klines",
            "source_timestamp": SOURCE_MS,
            "source_timestamp_semantics": "last_completed_candle_close_time_ms",
            "latest_completed_candle_close_time": SOURCE_MS,
            "completed_candles_only": True,
            "completion_time_reference": "exchange_server_time",
            "candle_continuity": "verified",
            "received_at": GENERATED,
            "analysis_candle_count": 250,
            "analysis": analysis,
        })
    return rows


def _trade(exchange, quote, price, *, event="2026-12-25T11:59:59+00:00", received=GENERATED):
    return {
        "exchange": exchange,
        "symbol": "BTC" + quote,
        "price": str(price),
        "quote_currency": quote,
        "data_status": "verified_recent_trade",
        "live_verified": True,
        "source_timestamp": event,
        "received_at": received,
    }


def test_report_uses_same_quote_currency_and_separates_candle_coverage_from_trade_freshness():
    report = build_analyst_report(
        "BTCUSDT", _timeframes(),
        [_trade("binance", "USDT", 100), _trade("bybit", "USDT", 100.1)],
        generated_at=GENERATED,
    )
    assert report["research_status"] == "conditional_scenarios"
    assert report["current_market"]["source"] == "binance"
    assert report["current_market"]["quote_currency"] == "USDT"
    assert report["data_quality"]["status"] == "complete"
    assert report["data_quality"]["candle_coverage_status"] == "complete"
    assert report["data_quality"]["reference_trade_status"] == "fresh"
    assert report["data_quality"]["venue_spread_status"] == "event_time_aligned"
    assert report["data_quality"]["venue_spread_pct"] > 0
    assert report["current_market"]["live_verified"] is True
    assert all(item["data_status"] == "historical_ohlcv" for item in report["timeframes"])
    assert report["data_quality"]["status"] != "verified"


def test_report_does_not_use_usd_reference_with_usdt_candle_levels():
    report = build_analyst_report(
        "BTCUSDT", _timeframes(),
        [_trade("coinbase", "USD", 100)],
        generated_at=GENERATED,
    )
    assert report["current_market"]["price"] is None
    assert report["current_market"]["source"] is None
    assert report["research_status"] == "no_opportunity"
    assert report["scenarios"]["bullish"] is None
    assert any("same quote currency" in reason for reason in report["no_opportunity_reasons"])


def test_report_prefers_quote_compatible_venue_over_higher_priority_wrong_quote():
    report = build_analyst_report(
        "BTCUSDT", _timeframes(),
        [_trade("coinbase", "USD", 100), _trade("bybit", "USDT", 100.2)],
        generated_at=GENERATED,
    )
    assert report["current_market"]["source"] == "bybit"
    assert report["current_market"]["quote_currency"] == "USDT"


def test_cross_venue_spread_is_withheld_when_event_times_exceed_skew_window():
    report = build_analyst_report(
        "BTCUSDT", _timeframes(),
        [
            _trade("binance", "USDT", 100, event="2026-12-25T11:59:50+00:00"),
            _trade("bybit", "USDT", 100.1, event="2026-12-25T11:59:59+00:00"),
        ],
        generated_at=GENERATED,
        max_event_skew_seconds=5,
    )
    assert report["current_market"]["live_verified"] is True
    assert report["data_quality"]["venue_spread_pct"] is None
    assert report["data_quality"]["venue_spread_status"] == "event_time_skew_exceeded"
    assert report["scenarios"]["bullish"]["confidence"]["components"]["verified_exchange_agreement_points"] == 0


def test_duplicate_timeframes_are_excluded_and_do_not_inflate_confidence():
    rows = _timeframes()
    rows.append(dict(rows[0]))
    report = build_analyst_report(
        "BTCUSDT", rows, [_trade("binance", "USDT", 100)], generated_at=GENERATED
    )
    assert report["data_quality"]["successful_timeframes"] == 4
    assert report["data_quality"]["duplicate_timeframes"] == ["15m"]
    assert report["data_quality"]["missing_timeframes"] == ["15m"]
    assert report["data_quality"]["status"] == "partial"
    assert report["scenarios"]["bullish"]["confidence"]["score"] <= 100


def test_missing_indicators_are_unknown_not_negative_directional_votes():
    report = build_analyst_report(
        "BTCUSDT", _timeframes(missing_indicators=True),
        [_trade("binance", "USDT", 100)], generated_at=GENERATED,
    )
    confidence = report["scenarios"]["bullish"]["confidence"]
    assert confidence["components"]["momentum_confirmation_points"] == 0
    assert confidence["components"]["structure_confirmation_points"] == 0
    assert confidence["component_coverage"]["momentum_observations"] == 0
    assert confidence["component_coverage"]["structure_observations"] == 0


def test_stale_or_malformed_recent_trade_is_not_eligible_for_scenarios():
    stale = _trade(
        "binance", "USDT", 100,
        event="2026-12-25T11:58:00+00:00",
        received=GENERATED,
    )
    report = build_analyst_report("BTCUSDT", _timeframes(), [stale], generated_at=GENERATED)
    assert report["data_quality"]["reference_trade_status"] == "unavailable"
    assert report["current_market"]["live_verified"] is False
    assert report["scenarios"]["bullish"] is None


def test_unknown_timeframe_rows_are_ignored_and_reported_as_warnings():
    rows = _timeframes()
    rows.append({"timeframe": "2h", "analysis": {"sample_size": 250}})
    report = build_analyst_report(
        "BTCUSDT", rows, [_trade("binance", "USDT", 100)], generated_at=GENERATED
    )
    assert report["data_quality"]["status"] == "complete"
    assert any("Unsupported timeframe" in warning for warning in report["data_quality"]["warnings"])


def test_non_finite_trade_prices_and_invalid_timestamps_are_rejected():
    invalid = _trade("binance", "USDT", float("nan"))
    invalid["source_timestamp"] = "not-a-timestamp"
    report = build_analyst_report("BTCUSDT", _timeframes(), [invalid], generated_at=GENERATED)
    assert report["current_market"]["price"] is None
    assert report["research_status"] == "no_opportunity"


def test_report_rejects_naive_generated_time_and_invalid_skew_configuration():
    rows = _timeframes()
    trades = [_trade("binance", "USDT", 100)]
    try:
        build_analyst_report("BTCUSDT", rows, trades, generated_at="2026-12-25T12:00:00")
    except ValueError as exc:
        assert "timezone-aware" in str(exc)
    else:
        raise AssertionError("Naive generated_at must be rejected.")

    try:
        build_analyst_report("BTCUSDT", rows, trades, generated_at=GENERATED, max_event_skew_seconds=float("inf"))
    except ValueError as exc:
        assert "finite positive" in str(exc)
    else:
        raise AssertionError("Infinite event skew must be rejected.")


def test_trade_for_a_different_base_asset_is_not_used_as_reference_or_spread():
    wrong_asset = _trade("bybit", "USDT", 100.1)
    wrong_asset["symbol"] = "ETHUSDT"
    report = build_analyst_report(
        "BTCUSDT", _timeframes(),
        [_trade("binance", "USDT", 100), wrong_asset],
        generated_at=GENERATED,
    )
    assert report["current_market"]["source"] == "binance"
    assert report["data_quality"]["quote_compatible_recent_trade_venues"] == 1
    assert report["data_quality"]["venue_spread_pct"] is None


def test_trade_that_was_fresh_at_receipt_but_stale_at_report_time_is_rejected():
    delayed = _trade(
        "binance", "USDT", 100,
        event="2026-12-25T11:59:00+00:00",
        received="2026-12-25T11:59:01+00:00",
    )
    report = build_analyst_report(
        "BTCUSDT", _timeframes(), [delayed], generated_at=GENERATED
    )
    assert report["current_market"]["price"] is None
    assert report["data_quality"]["reference_trade_status"] == "unavailable"


def test_reference_trade_selection_prefers_newest_compatible_event():
    report = build_analyst_report(
        "BTCUSDT", _timeframes(),
        [
            _trade("binance", "USDT", 100, event="2026-12-25T11:59:35+00:00"),
            _trade("bybit", "USDT", 100.2, event="2026-12-25T11:59:58+00:00"),
        ],
        generated_at=GENERATED,
    )
    assert report["current_market"]["source"] == "bybit"
    assert report["data_quality"]["venue_spread_status"] == "event_time_skew_exceeded"


def test_future_dated_trade_event_is_not_eligible():
    future = _trade(
        "binance", "USDT", 100,
        event="2026-12-25T12:00:10+00:00",
        received=GENERATED,
    )
    report = build_analyst_report(
        "BTCUSDT", _timeframes(), [future], generated_at=GENERATED
    )
    assert report["current_market"]["price"] is None
    assert report["data_quality"]["reference_trade_status"] == "unavailable"


def test_timeframe_summary_preserves_candle_source_and_event_receipt_timestamps():
    report = build_analyst_report(
        "BTCUSDT", _timeframes(),
        [_trade("binance", "USDT", 100)],
        generated_at=GENERATED,
    )
    row = report["timeframes"][0]
    assert row["exchange"] == "binance"
    assert row["source"] == "Binance Spot OHLCV"
    assert row["source_url"] == "https://data-api.binance.vision/api/v3/klines"
    assert row["source_timestamp"] == SOURCE_MS
    assert row["latest_completed_candle_close_time"] == SOURCE_MS
    assert row["source_timestamp_semantics"] == "last_completed_candle_close_time_ms"
    assert row["received_at"] == GENERATED
    assert row["completed_candles_only"] is True
    assert report["data_quality"]["source_identity_preserved"] is True
    assert report["data_quality"]["source_timestamp_coverage"] == "complete"


def test_missing_candle_source_timestamp_is_reported_as_partial_provenance():
    rows = _timeframes()
    rows[0]["source_timestamp"] = None
    rows[0]["latest_completed_candle_close_time"] = None
    report = build_analyst_report(
        "BTCUSDT", rows,
        [_trade("binance", "USDT", 100)],
        generated_at=GENERATED,
    )
    assert report["data_quality"]["source_timestamp_coverage"] == "partial"
    assert report["data_quality"]["source_timestamped_timeframes"] == 4


def test_analyst_scenarios_require_server_time_verified_contiguous_4h_data():
    rows = _timeframes()
    four_hour = next(row for row in rows if row["timeframe"] == "4h")
    four_hour["completion_time_reference"] = "local_receipt_time"

    report = build_analyst_report(
        "BTCUSDT", rows, [_trade("binance", "USDT", 100)], generated_at=GENERATED
    )

    assert report["research_status"] == "no_opportunity"
    assert report["scenarios"] == {"bullish": None, "bearish": None}
    assert "4h" in report["data_quality"]["missing_timeframes"]
    assert any("verified against Binance server time" in reason for reason in report["no_opportunity_reasons"])


def test_analyst_rejects_candle_evidence_for_a_different_symbol():
    rows = _timeframes()
    rows[0]["symbol"] = "ETHUSDT"

    report = build_analyst_report(
        "BTCUSDT", rows, [_trade("binance", "USDT", 100)], generated_at=GENERATED
    )

    assert "15m" in report["data_quality"]["missing_timeframes"]
    assert report["timeframes"][0]["data_status"] == "unavailable"
