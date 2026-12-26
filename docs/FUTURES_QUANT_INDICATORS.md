# USD-M Futures quantitative indicator definitions

This module computes deterministic descriptive indicators only. It emits no BUY/SELL/WAIT recommendation and refuses calculation unless the upstream candle-quality report has status valid.

## Formulas and parameters
- EMA(12), EMA(26): recursive EMA with alpha = 2/(period+1), seeded by the simple average of the first period closes.
- RSI(14): Wilder-smoothed average gains and losses over close-to-close changes. Gain-only returns 100, loss-only returns 0, and a fully flat series returns 50.
- MACD(12,26,9): EMA(12) minus EMA(26); signal is a 9-period EMA of available MACD values, using an SMA seed; histogram is line minus signal.
- ATR(14): true range = max(high-low, abs(high-prev_close), abs(low-prev_close)); first bar uses high-low. Wilder smoothing is seeded by the mean of the first 14 true ranges.
- Relative volume: latest completed candle volume divided by the arithmetic mean of the preceding 20 completed candle volumes. Current candle is excluded from baseline. A zero baseline returns null.
- BTC-relative strength: symbol and BTC close-to-close percentage returns over the same configurable lookback (default 20 bars), compared as percentage-point difference. Both series must have valid independent candle-quality reports and identical open-time windows.

At least 35 contiguous quality-validated candles are required to initialize the MACD signal. The module does not sort, repair, or fill data.

## Output and limitations
Latest and previous values are returned for trend/momentum indicators; no thresholds or directional recommendations are imposed. BTC comparison reports insufficient_data, unaligned, or invalid_data when applicable. Values are descriptive and are not a validated trading edge. No API route, scheduler, backtest, provider enablement, live exchange request, merge or deployment is included.
