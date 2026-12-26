# Coin vs Bitcoin Intelligence

## Endpoint

`GET /api/v1/coin-comparison/{coin_id}/bitcoin?interval=1h`

The path identifier is a numeric CoinLore asset ID. Supported requested timeframes are `5m`, `15m`, `1h`, `4h`, `1d`, `7d` and `30d`. The last two are lookback horizons calculated from completed daily candles; they are not exchange-native 7-day or 30-day candle intervals.

## Coverage and identity safety

The first implementation intentionally supports only the exact CoinLore identities Bitcoin (BTC), Ethereum (ETH), BNB, XRP and Solana (SOL), paired against their Binance Spot USDT markets. The API checks the selected numeric provider ID, exact provider name and symbol, and uniqueness of the symbol in the provider search result before using the explicitly supported pair mapping. It separately verifies the Bitcoin provider identity. Ambiguous tickers, unsupported assets and missing mappings return an explicit error; the API does not construct a pair from an arbitrary ticker.

Both market legs are fetched from Binance Spot using the same interval and server-time reference. Bybit, Coinbase, CoinLore and CoinPaprika candles/quotes are not blended into this comparison. This endpoint does not yet provide a cross-provider fallback.

## Time alignment and calculations

Only completed candles are considered. Coin and BTC observations are joined by exact UTC candle `open_time`; unmatched timestamps are dropped. Duplicate timestamps, non-positive prices and invalid volumes are excluded or rejected. Correlation uses synchronized log returns and is withheld below 20 paired return observations. The response provides separate correlation samples for 1h, 24h, 7d and 30d horizons where the selected candle interval covers the full horizon and contains at least 20 paired returns; shorter or unsupported samples are explicitly marked insufficient.

For a horizon that fits the selected candle interval:

`relative_return = (1 + coin_return) / (1 + BTC_return) - 1`

A positive value means the coin outperformed BTC over that same interval, a negative value means it underperformed, and zero means similar return. A USD/USDT price gain alone is not outperformance.

The relative-strength score is a deterministic 0–100 weighted evidence index, not a probability of profit or a backtested win rate. It combines relative return (25%), trend direction (15%), the fraction of synchronized periods in which the coin beat BTC (15%), each asset's latest quote-volume candle versus its own 20-candle average (10%), same-source RSI momentum difference (15%), a neutral correlation contribution (10%) and a volatility-difference penalty (10%). RSI is calculated with the existing Wilder-smoothed indicator over the same completed Binance candle series. The score is withheld unless the latest candle is fresh, at least 20 synchronized returns exist and the selected interval has a valid comparison horizon. Classifications are STRONGER THAN BTC (55+), WEAKER THAN BTC (45 or lower), and NEUTRAL between those boundaries.

Correlation interpretation: high positive values indicate movement with BTC; low values indicate more independent movement; negative values indicate opposite movement. A small sample is labelled insufficient, never zero correlation.

## Freshness and limitations

The API derives each latest source timestamp from the completed candle close boundary and separately preserves each adapter receipt time. Freshness limits are three candle intervals, with a 36-hour maximum for daily candles. Stale observations may be returned for diagnosis, but the score is withheld and the status is marked stale.

The API caches each numeric asset/timeframe comparison for 15 seconds using the existing process-local TTL cache. Render restarts clear this cache. Binance candles are historical OHLCV observations, not latest-trade verification. CoinLore's aggregated quote sections remain separately attributed in the coin drawer and are not substituted for Binance candle prices. The initial market-status panel still contains aggregated CoinLore metrics; this comparison workspace uses venue-native USDT candle data.

RSI is not currently emitted by the comparison endpoint; the UI must show it as unavailable rather than infer it from a different source or timeframe. Pair coverage is deliberately narrow. 30-day hourly returns may be unavailable when the 500-candle venue limit does not cover the requested horizon. No order execution or automated trading is included.

## Tests

`pytest -q tests/test_coin_comparison.py` covers relative returns, correlation, timestamp intersection, stale and insufficient data, invalid prices, duplicate candles, venue/timeframe mismatch, identity ambiguity, provider failures, response schema, score bounds and frontend unavailable-state hooks.
