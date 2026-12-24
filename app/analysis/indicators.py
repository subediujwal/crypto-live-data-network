"""Dependency-free indicators operating on chronological OHLCV candles."""
from __future__ import annotations

from math import isfinite, log
from statistics import pstdev


def _values(values, minimum=1):
    result = [float(v) for v in values]
    if len(result) < minimum or any(not isfinite(v) for v in result):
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
    # Binance supplies an explicit is_closed flag. If present, only completed
    # candles are eligible for indicators; never mix a moving candle into a
    # reproducible analysis snapshot. Sources without this field retain their
    # existing contract and must document their own candle-finality semantics.
    if any(isinstance(candle, dict) and "is_closed" in candle for candle in candles):
        candles = [candle for candle in candles if isinstance(candle, dict) and candle.get("is_closed") is True]
    if len(candles) < 30:
        raise ValueError("At least 30 completed candles are required for the analysis summary.")
    closes = _values([c["close"] for c in candles], 30)
    highs = [float(c["high"]) for c in candles]
    lows = [float(c["low"]) for c in candles]
    volumes = [float(c["volume"]) for c in candles]
    latest = closes[-1]
    rsi_values = rsi(closes, 14)
    macd_values = macd(closes)
    ema9 = ema(closes, 9)[-1]
    ema20 = ema(closes, 20)[-1]
    ema50 = ema(closes, 50)[-1] if len(closes) >= 50 else None
    ema200 = ema(closes, 200)[-1] if len(closes) >= 200 else None
    sma20 = sma(closes, 20)[-1]
    sma50 = sma(closes, 50)[-1] if len(closes) >= 50 else None
    sma200 = sma(closes, 200)[-1] if len(closes) >= 200 else None
    volume_avg_20 = sum(volumes[-20:]) / 20
    volume_ratio_20 = volumes[-1] / volume_avg_20 if volume_avg_20 > 0 else None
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
        "ema_9": ema9, "ema_20": ema20, "ema_50": ema50, "ema_200": ema200,
        "sma_20": sma20, "sma_50": sma50, "sma_200": sma200,
        "volume_20_avg": volume_avg_20, "volume_ratio_20": volume_ratio_20,
        "bollinger_20": {"lower": band["lower"][-1], "middle": band["middle"][-1], "upper": band["upper"][-1]},
        "atr_14": atr_values[-1],
        "vwap_window": vwap(highs, lows, closes, volumes),
        "trend": "bullish" if latest > ema20 else "bearish" if latest < ema20 else "neutral",
        "momentum_pct": {"5_candles": momentum_5_pct, "20_candles": momentum_20_pct},
        "realized_volatility_pct_per_candle": realized_volatility_pct,
        "support_levels": supports, "resistance_levels": resistances,
        "breakout": breakout, "market_structure": structure,
        "methodology": "RSI and ATR use Wilder smoothing; EMA is seeded with an initial SMA; Bollinger uses population standard deviation; VWAP is volume-weighted typical price over the supplied candle window. Realized volatility is the population standard deviation of log returns per candle (not annualized). Support/resistance use local pivot extrema; breakout compares the latest close with the prior 20-candle range.",
    }
