# Volatility and breakout scanners

## Endpoints

- `GET /api/v1/scanners/volatility?timeframe=1h&limit=10`
- `GET /api/v1/scanners/breakouts?timeframe=4h&limit=10`

Supported timeframes: `1h`, `4h`, `1d`. The requested universe is bounded to 5–20 high-volume eligible Binance Spot USDT pairs. The universe excludes selected stablecoin bases and leveraged-token suffixes. Results are cached for 60 seconds.

## Volatility methodology

- Uses completed Binance Spot OHLCV candles only.
- `atr_pct` = ATR(14) / latest completed close × 100.
- `realized_volatility_pct_per_candle` is the standard deviation of completed-candle log returns, per candle. It is not annualized.
- Volatility regime (high/normal/low) is a relative quartile ranking within the current scan universe, not an absolute forecast.
- The response includes ATR, realized volatility, momentum, trend, volume ratio, source, receipt time and last completed candle time.

## Breakout methodology

- Uses the latest completed close against the prior 20 completed candles, excluding the latest candle from the range.
- Bullish breakout: latest close above prior 20-candle high.
- Bearish breakout: latest close below prior 20-candle low.
- Confirmation requires the current completed candle volume to be at least 1.5× the average volume of the previous 20 completed candles, RSI alignment, MACD histogram alignment and EMA20 trend alignment.
- A range break without all confirmations is labelled unconfirmed. No break is labelled `no_breakout`.
- These are scanner classifications, not entry instructions, trading signals or guarantees.

## Data integrity

Each row retains the Binance Spot source identity, timeframe, data status, received time and last completed candle timestamp. If one symbol fails, the endpoint returns the remaining results with a partial status and an explicit error list. Incomplete candles are excluded from both calculations and the displayed last-candle timestamp.
