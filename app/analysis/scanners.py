"""Cross-sectional volatility and breakout scanners using completed Spot candles."""
from __future__ import annotations

from math import ceil

from app.analysis.indicators import analyze_candles


SUPPORTED_SCAN_TIMEFRAMES = {"1h", "4h", "1d"}


def _completed(candles):
    if not isinstance(candles, list):
        return []
    if any(isinstance(row, dict) and "is_closed" in row for row in candles):
        return [row for row in candles if isinstance(row, dict) and row.get("is_closed") is True]
    return [row for row in candles if isinstance(row, dict)]


def _market_fields(symbol, market, analysis, timeframe):
    candles = _completed(market.get("candles", []))
    last_candle = candles[-1] if candles else {}
    return {
        "symbol": symbol,
        "exchange": market.get("exchange", "binance"),
        "source": market.get("source"),
        "source_url": market.get("source_url"),
        "timeframe": timeframe,
        "data_status": market.get("data_status", "unknown"),
        "received_at": market.get("received_at"),
        "last_completed_candle_time": last_candle.get("close_time") or last_candle.get("open_time"),
        "completed_candles": analysis["sample_size"],
        "latest_close": analysis["latest_close"],
        "rsi_14": analysis["rsi_14"],
        "trend": analysis["trend"],
        "volume_ratio_20": analysis["volume_ratio_20"],
    }


def build_volatility_item(symbol, market, timeframe):
    analysis = analyze_candles(market.get("candles", []))
    latest = analysis["latest_close"]
    atr_value = analysis["atr_14"]
    if latest <= 0 or atr_value < 0:
        raise ValueError("Volatility requires a positive latest close and non-negative ATR.")
    item = _market_fields(symbol, market, analysis, timeframe)
    item.update({
        "atr_14": atr_value,
        "atr_pct": atr_value / latest * 100,
        "realized_volatility_pct_per_candle": analysis["realized_volatility_pct_per_candle"],
        "momentum_5_candles_pct": analysis["momentum_pct"]["5_candles"],
        "momentum_20_candles_pct": analysis["momentum_pct"]["20_candles"],
        "volatility_regime": "unranked",
        "methodology": "ATR percentage is ATR(14) divided by the latest completed close. Realized volatility is standard deviation of completed-candle log returns, per candle, not annualized.",
    })
    return item


def rank_volatility_items(items):
    ranked = sorted(items, key=lambda item: item["atr_pct"], reverse=True)
    count = len(ranked)
    high_count = ceil(count * 0.25)
    low_start = max(high_count, count - ceil(count * 0.25))
    for index, item in enumerate(ranked):
        item["volatility_rank"] = index + 1
        item["volatility_regime"] = (
            "high" if index < high_count else
            "low" if index >= low_start else "normal"
        )
    return ranked


def build_breakout_item(symbol, market, timeframe):
    candles = _completed(market.get("candles", []))
    analysis = analyze_candles(candles)
    if len(candles) < 21:
        raise ValueError("At least 21 completed candles are required for a 20-candle breakout range.")
    prior = candles[-21:-1]
    prior_high = max(float(row["high"]) for row in prior)
    prior_low = min(float(row["low"]) for row in prior)
    latest_close = analysis["latest_close"]
    breakout = analysis["breakout"]
    prior_volume_average = sum(float(row["volume"]) for row in candles[-21:-1]) / 20
    volume_ratio = float(candles[-1]["volume"]) / prior_volume_average if prior_volume_average > 0 else None
    rsi_value = analysis["rsi_14"]
    histogram = analysis["macd_histogram"]
    if breakout == "bullish":
        distance = (latest_close / prior_high - 1) * 100
        direction = "bullish"
        confirmed = (
            volume_ratio is not None and volume_ratio >= 1.5
            and rsi_value >= 55 and histogram > 0 and analysis["trend"] == "bullish"
        )
    elif breakout == "bearish":
        distance = (latest_close / prior_low - 1) * 100
        direction = "bearish"
        confirmed = (
            volume_ratio is not None and volume_ratio >= 1.5
            and rsi_value <= 45 and histogram < 0 and analysis["trend"] == "bearish"
        )
    else:
        distance = None
        direction = "neutral"
        confirmed = False
    status = (
        f"confirmed_{direction}_breakout" if confirmed else
        f"unconfirmed_{direction}_breakout" if direction in ("bullish", "bearish") else
        "no_breakout"
    )
    item = _market_fields(symbol, market, analysis, timeframe)
    item.update({
        "status": status,
        "direction": direction,
        "breakout_level": prior_high if direction == "bullish" else prior_low if direction == "bearish" else None,
        "distance_from_level_pct": distance,
        "breakout_volume_ratio_20": volume_ratio,
        "volume_confirmation": volume_ratio is not None and volume_ratio >= 1.5,
        "momentum_confirmation": (rsi_value >= 55 and histogram > 0) if direction == "bullish" else (rsi_value <= 45 and histogram < 0) if direction == "bearish" else False,
        "trend_confirmation": analysis["trend"] == direction if direction != "neutral" else False,
        "rsi_14": rsi_value,
        "macd_histogram": histogram,
        "prior_range_high": prior_high,
        "prior_range_low": prior_low,
        "methodology": "Breakout compares the latest completed close against the prior 20 completed candles, excluding the latest candle. Confirmation requires at least 1.5x the prior 20-candle average volume, RSI alignment, MACD histogram alignment and EMA20 trend alignment. This is a research scan, not an entry or trading signal.",
    })
    return item
