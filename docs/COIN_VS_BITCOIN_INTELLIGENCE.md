# Coin vs Bitcoin Intelligence

## Endpoint

`GET /api/v1/coin-comparison/{coin_id}/bitcoin?interval=1h`

The path identifier is a numeric CoinLore asset ID. Supported requested timeframes are `5m`, `15m`, `1h`, `4h`, `1d`, `7d` and `30d`. The last two are lookback horizons calculated from completed daily candles; they are not exchange-native 7-day or 30-day candle intervals.

## Coverage and identity safety

The first implementation intentionally supports only the exact CoinLore identities Bitcoin (BTC), Ethereum (ETH), BNB, XRP and Solana (SOL), paired against their Binance Spot USDT markets. The API accepts only an exact numeric CoinLore ID or exact CoinPaprika slug present in the shared allowlist (`docs/COIN_IDENTITY_MAPPING.md`). It verifies the CoinLore profile's numeric ID, canonical name and symbol, then confirms the exact numeric ID through CoinLore's ID lookup. Bitcoin is independently verified by numeric ID 90. It does not use the capped 20-result ticker search as an identity oracle and never constructs a pair by appending `USDT` to an arbitrary ticker.

Both market legs are fetched from Binance Spot using the same interval and server-time reference. Bybit, Coinbase, CoinLore and CoinPaprika candles/quotes are not blended into this comparison. This endpoint does not yet provide a cross-provider fallback.

## Time alignment and calculations

Only completed candles are considered. Coin and BTC observations are joined by exact UTC candle `open_time`; unmatched timestamps are dropped. Duplicate timestamps, non-positive prices and invalid volumes are excluded or rejected. Correlation uses synchronized log returns and is withheld below 20 paired return observations. Relative-return and correlation status are independent. A point-to-point relative return is available when the selected interval can represent the horizon and the complete lookback exists; Pearson correlation additionally requires at least 20 paired log returns. A horizon shorter than the candle interval is `unavailable_for_interval`; a complete interval is missing history when fewer than the required returns exist (`insufficient_history`); a complete but sub-20 Pearson sample is `insufficient_sample`. For example, 7d on daily candles can report a simple 7d relative return with seven daily returns while its correlation remains `insufficient_sample`; 7d on hourly candles with only 40 hourly returns is `insufficient_history`; 1h on 4h or 1d candles is `unavailable_for_interval`.

For a horizon that fits the selected candle interval:

`relative_return = (1 + coin_return) / (1 + BTC_return) - 1`

A positive value means the coin outperformed BTC over that same interval, a negative value means it underperformed, and zero means similar return. A USD/USDT price gain alone is not outperformance.

The relative-strength score is a deterministic 0–100 weighted evidence index, not a probability of profit or a backtested win rate. It combines relative return (25%), trend direction (15%), the fraction of synchronized periods in which the coin beat BTC (15%), each asset's latest quote-volume candle versus its own 20-candle average (10%), same-source RSI momentum difference (15%), a neutral correlation contribution (10%) and a volatility-difference penalty (10%). RSI is calculated with the existing Wilder-smoothed indicator over the same completed Binance candle series. The score is withheld unless the latest candle is fresh, at least 20 synchronized returns exist and the selected interval has a valid comparison horizon. Classifications are STRONGER THAN BTC (55+), WEAKER THAN BTC (45 or lower), and NEUTRAL between those boundaries.

Correlation interpretation: high positive values indicate movement with BTC; low values indicate more independent movement; negative values indicate opposite movement. A small sample is labelled insufficient, never zero correlation.

## Freshness and limitations

The API derives each latest source timestamp from the completed candle close boundary and separately preserves each adapter receipt time. Freshness limits are three candle intervals, with a 36-hour maximum for daily candles. Stale observations may be returned for diagnosis, but the score is withheld and the status is marked stale.

The API caches each numeric asset/timeframe comparison for 15 seconds using the existing process-local TTL cache. Render restarts clear this cache. Binance candles are historical OHLCV observations, not latest-trade verification. CoinLore's aggregated quote sections remain separately attributed in the coin drawer and are not substituted for Binance candle prices. The initial market-status panel still contains aggregated CoinLore metrics; this comparison workspace uses venue-native USDT candle data.

The endpoint emits same-series Wilder RSI (period 14) for both legs when sufficient fresh matched candle data exists; the drawer displays it alongside returns, trends and per-candle volatility. It must remain unavailable when the calculation is not supported by the current data. Pair coverage is deliberately narrow. 30-day hourly returns may be unavailable when the 500-candle venue limit does not cover the requested horizon. No order execution or automated trading is included.

## Tests

`pytest -q tests/test_coin_comparison.py` covers relative returns, correlation, timestamp intersection, stale and insufficient data, invalid prices, duplicate candles, venue/timeframe mismatch, identity ambiguity, provider failures, response schema, score bounds and frontend unavailable-state hooks.
