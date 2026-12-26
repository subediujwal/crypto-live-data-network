# Binance USD-M Futures Scanner Architecture

## Data flow
1. Read Binance USD-M server time and validate clock skew.
2. Read `/fapi/v1/exchangeInfo`; retain only TRADING/PERPETUAL/USDT markets with valid base/symbol identity.
3. Read `/fapi/v1/ticker/24hr`; require unique, finite quote volume and last price, plus a recent ticker close timestamp.
4. Rank eligible symbols by 24-hour quote volume; select at most 100 (default 50).
5. Fetch 200 completed klines for 15m, 1h and 4h with bounded concurrency.
6. Validate timestamp alignment, finality, OHLCV integrity, duplicate/gap detection, minimum history and freshness.
7. Reuse repository indicators for EMA, RSI, MACD, ATR, breakout/structure, support/resistance and relative volume.
8. Calculate BTC-relative excess return from exactly aligned 200-candle completed windows for each timeframe when BTCUSDT is present in the selected scan; no extra provider requests are made.
9. BUY/SELL requires all three completed timeframes to agree, score >=90, relative volume >=0.8 on each interval, and no opposing breakout/EMA conflict. BTC-relative strength is displayed as informational evidence and is not currently a signal gate. Otherwise WAIT, INSUFFICIENT_DATA or UNAVAILABLE.

## Controls
- Three concurrent kline requests maximum.
- 90-second scan work budget.
- Shared API budgets: two whole-market scans per five-minute window; six owner-authenticated detail-candle requests per minute.
- 60-second process-local cache, keyed by requested scan limit; last-success timestamp is also process-local.
- Existing Futures adapter timeout and cooldown; no provider rotation.
- BTC-relative strength is available only when the BTCUSDT benchmark is present and all three candle windows match exactly; otherwise it is explicitly unavailable/partial.
- No per-symbol funding/OI enrichment in the first pass.
- Synchronous process-local execution only; no durable queue or persistent cache.
- **Disabled by default:** `BINANCE_FUTURES_DATA_ACCESS_ENABLED=false` and `BINANCE_FUTURES_SCANNER_ENABLED=false`. Enabling both flags requires written Binance data-hosting permission and owner Basic authentication (`APP_ACCESS_PASSWORD` >=16 characters; optional `APP_ACCESS_USERNAME`). No secret values are committed.

## Signal contract
- BUY/SELL: 15m/1h/4h agree, evidence score >=90, each timeframe relative volume >=0.8, and no opposing breakout/EMA conflict.
- WAIT: valid candles exist but alignment, score, volume or breakout consistency is insufficient.
- INSUFFICIENT_DATA: one or more required timeframe bundles fail candle validation.
- UNAVAILABLE: required provider data cannot be obtained.

Scores are heuristic evidence rankings, not win probabilities. No entries, stops or targets are produced in this first pass.

## Data licence gate
Binance API Market Data Terms v1.0 (4 December 2026) apply to public data and derived indicators. Clause 4.3 restricts hosting derivative feeds; clause 4.5 requires attribution and CC BY-NC-SA 4.0 for redistributed derivative work; clause 7.2 forbids rate-limit circumvention. Do not enable hosted scanner output without written clearance. Official terms: https://bin.bnbstatic.com/static/cms/cg08ou2ak0tn7mcplvfg/file/357e770240217327e18cb0709bffb5012253c00efaa7b52eb96add4d2fdb99c9.pdf


### REST API vs historical archive scope
Binance's official Vision FAQ distinguishes historical `data.binance.vision` archives from live public REST/WebSocket market data and states that public API data is governed by the separate API Market Data Terms. Do not assume the Vision archive FAQ's personal-trading or processor provisions automatically apply to REST API use. The current scanner is owner-authenticated and disabled by default, but whether this Render-hosted private endpoint qualifies as permitted personal processing under the API terms is not resolved here. Obtain written clarification before enabling it. FAQ: https://github.com/binance/binance-public-data/blob/master/FAQ.md


## Internal Futures detail view
- Scanner cards link to `/futures/{symbol}`, a dedicated page separate from the Spot/CoinLore detail drawer.
- `GET /api/v1/futures/{symbol}/candles?interval=15m|1h|4h` returns 200 validated completed OHLCV candles for a currently eligible TRADING USDT perpetual.
- The detail endpoint reuses the scanner's server-time, metadata/ticker identity and candle validation routines and serializes with the scanner lock so the shared provider cooldown is respected.
- Detail responses require both Futures flags plus owner Basic authentication, receive `Cache-Control: no-store`, and share a process-wide budget of six requests per minute. No Spot or alternate-provider fallback is allowed.
- The detail API also returns the repository's candle-derived EMA20/EMA50, RSI14, MACD histogram, ATR, breakout, structure and support/resistance metrics. The page overlays EMA20/EMA50 on the candle chart.
- The chart's last completed candle close is explicitly not represented as a live latest-trade price. The page remains unavailable while the data-use permission gate is closed.
