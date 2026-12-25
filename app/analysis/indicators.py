"""Dependency-free indicators operating on chronological OHLCV candles."""
from __future__ import annotations

from math import isfinite, log
from statistics import pstdev


def _values(values, minimum=1):
    result = []
    for value in values:
        if value is None or isinstance(value, bool):
            raise ValueError("Indicator inputs must contain finite numeric observations.")
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("Indicator inputs must contain finite numeric observations.") from exc
        if not isfinite(number):
            raise ValueError("Indicator inputs must contain finite numeric observations.")
        result.append(number)
    if len(result) < minimum:
        raise ValueError(f"At least {minimum} finite observations are required.")
    return result


def sma(values, period):
    data = _values(values, period)
    if period < 1:
        raise ValueError("period must be positive")
    return [sum(data[i-period+1:i+1]) / period for i in range(period-1, len(data))]


def ema(values, period):
    data = _values(values, period)
    if period < 1:
        raise ValueError("period must be positive")
    alpha = 2 / (period + 1)
    current = sum(data[:period]) / period
    out = [current]
    for value in data[period:]:
        current = alpha * value + (1 - alpha) * current
        out.append(current)
    return out


def rsi(values, period=14):
    data = _values(values, period + 1)
    gains = [max(data[i] - data[i-1], 0.0) for i in range(1, len(data))]
    losses = [max(data[i-1] - data[i], 0.0) for i in range(1, len(data))]
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    out = [100.0 if avg_loss == 0 and avg_gain > 0 else 50.0 if avg_loss == 0 else 100 - 100/(1+avg_gain/avg_loss)]
    for gain, loss in zip(gains[period:], losses[period:]):
        avg_gain = (avg_gain * (period - 1) + gain) / period
        avg_loss = (avg_loss * (period - 1) + loss) / period
        out.append(100.0 if avg_loss == 0 and avg_gain > 0 else 50.0 if avg_loss == 0 else 100 - 100/(1+avg_gain/avg_loss))
    return out


def macd(values, fast=12, slow=26, signal=9):
    data = _values(values, slow + signal - 1)
    if not 0 < fast < slow or signal < 1:
        raise ValueError("MACD periods must satisfy 0 < fast < slow and signal >= 1.")
    fast_line = ema(data, fast)
    slow_line = ema(data, slow)
    offset = slow - fast
    line = [fast_line[offset+i] - slow_line[i] for i in range(len(slow_line))]
    signal_line = ema(line, signal)
    start = signal - 1
    return {"macd": line[start:], "signal": signal_line, "histogram": [a-b for a,b in zip(line[start:], signal_line)]}


def bollinger(values, period=20, deviations=2.0):
    data = _values(values, period)
    if period < 1 or deviations <= 0:
        raise ValueError("period and deviations must be positive")
    middle = sma(data, period)
    upper, lower = [], []
    for i, mean in enumerate(middle):
        window = data[i:i+period]
        variance = sum((x-mean)**2 for x in window) / period
        width = deviations * variance**0.5
        upper.append(mean + width)
        lower.append(mean - width)
    return {"middle": middle, "upper": upper, "lower": lower}


def atr(highs, lows, closes, period=14):
    high, low, close = _values(highs, period), _values(lows, period), _values(closes, period+1)
    if len(high) != len(low) or len(high) != len(close):
        raise ValueError("high, low, and close arrays must have equal lengths.")
    true_ranges = [max(high[i]-low[i], abs(high[i]-close[i-1]), abs(low[i]-close[i-1])) for i in range(1, len(close))]
    if len(true_ranges) < period:
        raise ValueError("Not enough observations for ATR.")
    current = sum(true_ranges[:period]) / period
    out = [current]
    for tr in true_ranges[period:]:
        current = (current*(period-1)+tr)/period
        out.append(current)
    return out


def vwap(highs, lows, closes, volumes):
    high, low, close, volume = map(_values, (highs, lows, closes, volumes))
    if not (len(high) == len(low) == len(close) == len(volume)):
        raise ValueError("OHLCV arrays must have equal lengths.")
    denominator = sum(volume)
    if denominator <= 0:
        raise ValueError("VWAP requires positive total volume.")
    return sum(((h+l+c)/3)*v for h,l,c,v in zip(high,low,close,volume)) / denominator


def analyze_candles(candles):
    if not isinstance(candles, list):
        raise ValueError("Candles must be supplied as a list.")
    # When a source supplies candle-finality metadata, exclude the still-forming
    # bucket from reproducible indicators. Sources without this field retain
    # their existing contract and must disclose their own timestamp semantics.
    if any(not isinstance(candle, dict) for candle in candles):
        raise ValueError("Every candle must be a mapping.")
    completed_only = any("is_closed" in candle for candle in candles)
    if completed_only:
        if any("is_closed" not in candle or not isinstance(candle["is_closed"], bool) for candle in candles):
            raise ValueError("Candle finality metadata must be present and boolean for every candle.")
        candles = [candle for candle in candles if candle["is_closed"]]
    # MACD(12, 26, 9) needs 34 closes after its signal line is seeded.
    # Enforce that true minimum after incomplete candles have been removed.
    if len(candles) < 34:
        raise ValueError("At least 34 completed candles are required for the analysis summary.")
    required = ("open", "high", "low", "close", "volume")
    if any(not isinstance(candle, dict) or any(field not in candle for field in required) for candle in candles):
        raise ValueError("Every candle must contain complete OHLCV fields.")
    opens = _values([c["open"] for c in candles], 34)
    highs = _values([c["high"] for c in candles], 34)
    lows = _values([c["low"] for c in candles], 34)
    closes = _values([c["close"] for c in candles], 34)
    volumes = _values([c["volume"] for c in candles], 34)
    for opened, high, low, close, volume in zip(opens, highs, lows, closes, volumes):
        if min(opened, high, low, close) <= 0 or volume < 0:
            raise ValueError("OHLC prices must be positive and volume must be non-negative.")
        if high < max(opened, low, close) or low > min(opened, high, close):
            raise ValueError("Candle OHLC bounds are inconsistent.")
    latest = closes[-1]
    rsi_values = rsi(closes, 14)
    macd_values = macd(closes)
    ema20 = ema(closes, 20)[-1]
    ema50 = ema(closes, min(50, len(closes)))[-1] if len(closes) >= 50 else None
    band = bollinger(closes, 20)
    atr_values = atr(highs, lows, closes, 14)
    returns = [log(closes[i] / closes[i-1]) for i in range(1, len(closes)) if closes[i] > 0 and closes[i-1] > 0]
    realized_volatility_pct = pstdev(returns) * 100 if len(returns) > 1 else 0.0
    momentum_5_pct = (closes[-1] / closes[-6] - 1) * 100
    momentum_20_pct = (closes[-1] / closes[-21] - 1) * 100
    pivot_highs = [highs[i] for i in range(1, len(highs)-1) if highs[i] > highs[i-1] and highs[i] >= highs[i+1]]
    pivot_lows = [lows[i] for i in range(1, len(lows)-1) if lows[i] < lows[i-1] and lows[i] <= lows[i+1]]
    supports = sorted({round(v, 8) for v in pivot_lows if v < latest}, reverse=True)[:3]
    resistances = sorted({round(v, 8) for v in pivot_highs if v > latest})[:3]
    if not supports:
        supports = [min(lows)]
    if not resistances:
        resistances = [max(highs)]
    prior_high = max(highs[-21:-1])
    prior_low = min(lows[-21:-1])
    breakout = "bullish" if latest > prior_high else "bearish" if latest < prior_low else "none"
    if len(pivot_highs) >= 2 and len(pivot_lows) >= 2:
        structure = ("higher_highs_higher_lows" if pivot_highs[-1] > pivot_highs[-2] and pivot_lows[-1] > pivot_lows[-2]
                     else "lower_highs_lower_lows" if pivot_highs[-1] < pivot_highs[-2] and pivot_lows[-1] < pivot_lows[-2]
                     else "mixed")
    else:
        structure = "insufficient_pivots"
    return {
        "sample_size": len(candles), "latest_close": latest,
        "rsi_14": rsi_values[-1], "macd": macd_values["macd"][-1],
        "macd_signal": macd_values["signal"][-1],
        "macd_histogram": macd_values["histogram"][-1],
        "ema_20": ema20, "ema_50": ema50,
        "bollinger_20": {"lower": band["lower"][-1], "middle": band["middle"][-1], "upper": band["upper"][-1]},
        "atr_14": atr_values[-1],
        "vwap_window": vwap(highs, lows, closes, volumes),
        "trend": "bullish" if latest > ema20 else "bearish" if latest < ema20 else "neutral",
        "momentum_pct": {"5_candles": momentum_5_pct, "20_candles": momentum_20_pct},
        "realized_volatility_pct_per_candle": realized_volatility_pct,
        "support_levels": supports, "resistance_levels": resistances,
        "breakout": breakout, "market_structure": structure,
        "candle_count": len(candles),
        "completed_candles_only": completed_only,
        "methodology": "RSI and ATR use Wilder smoothing; EMA is seeded with an initial SMA; Bollinger uses population standard deviation; VWAP is volume-weighted typical price over the supplied candle window. Realized volatility is the population standard deviation of log returns per candle (not annualized). Support/resistance use local pivot extrema; breakout compares the latest close with the prior 20-candle range. When candle finality metadata is supplied, incomplete candles are excluded.",
    }
