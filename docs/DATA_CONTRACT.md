# Market Data Contract

The API returns venue-specific records. Planned sources or features are not represented as active until integrated and tested.

## Provenance
| Field | Meaning |
|---|---|
| `exchange` | Venue identifier |
| `symbol` | Venue-native pair/product identifier |
| `source` / `source_url` | API/feed source |
| `source_timestamp` | Source event time, only when actually supplied |
| `received_at` | Local service receipt time |
| `timeframe` | Candle interval or granularity |
| `data_status` | Explicit state such as unverified or timestamped_candles |
| `live_verified` | True only after event freshness and validation rules pass |

## Binance
- Price: `GET /api/v1/prices/{symbol}`. The ticker response has no source event timestamp, so the response remains `unverified`.
- Candles: `GET /api/v1/candles/{symbol}?interval=1m&limit=100`. UTC open/close times are candle boundaries in the exchange payload. They are not latest-trade timestamps.
- Supported intervals follow Binance Spot klines; limit is 1–500.

## Recent trades and freshness
- Binance: `GET /api/v1/last-trade/binance/{symbol}` uses the public recent-trades endpoint and its millisecond trade-event timestamp.
- Coinbase: `GET /api/v1/last-trade/coinbase/{product_id}` uses the public market-trades endpoint and its ISO-8601 trade-event timestamp.
- Both return the latest trade price, event timestamp, service receipt time, age in milliseconds, and `live_verified` status. The default freshness threshold is 30 seconds; an event more than five seconds in the future is not accepted as verified. Stale events remain available but are labelled stale.
- A successful HTTP response or recent receipt time alone does not establish freshness; the exchange event timestamp is compared with service receipt time.

## Coinbase
- Candles: `GET /api/v1/candles/coinbase/{product_id}?granularity=ONE_MINUTE&start={unix_seconds}&end={unix_seconds}`.
- Native product example: `BTC-USD`.
- Supported granularities: ONE_MINUTE, FIVE_MINUTE, FIFTEEN_MINUTE, THIRTY_MINUTE, ONE_HOUR, TWO_HOUR, FOUR_HOUR, SIX_HOUR, ONE_DAY.
- Maximum requested window is 350 buckets. `start` identifies each candle's bucket opening timestamp in Unix seconds; the close boundary is calculated from granularity. Neither represents latest-trade event time.


## Dashboard primary market-data path
- BTC/ETH overview prices call `GET /api/v1/last-trade/coinbase/BTC-USD?max_age_seconds=30` and the corresponding `ETH-USD` product route. The dashboard displays the actual Coinbase USD product, returned price, `source_timestamp`, `received_at`, `freshness.age_ms`, `data_status`, and `live_verified` status.
- `LIVE-VERIFIED` is displayed only when the API returns `live_verified=true`. A stale response is explicitly marked `STALE`; a missing/error response clears the previous price and shows `UNAVAILABLE`.
- The chart defaults to Coinbase. A BTCUSDT or ETHUSDT UI selection maps to Coinbase's native BTC-USD or ETH-USD product. The title and source note disclose the actual venue-native USD product; it is not represented as a USDT quote.
- Coinbase candles return bucket `open_time` and calculated `close_time`, plus service `received_at`. These bucket timestamps are not latest-trade event timestamps, and candle responses remain `live_verified=false`. The chart is an OHLCV snapshot that refreshes in latest-window mode; the separate recent-trade cards provide event-time verification.
- The technical-analysis workspace continues to call Binance Spot endpoints and must remain explicitly identified as Binance-derived. It is not silently switched to Coinbase by the chart provider selector.

## Analysis
`GET /api/v1/analysis/binance/{symbol}?interval=1h&limit=100` returns indicators and methodology for the exact candle window used. It is descriptive, not predictive or a trading recommendation.

## Status and aggregates
Receipt time is ingestion metadata. Missing event timestamps remain null. Current responses do not claim live verification. Cross-exchange aggregation is not implemented; future aggregates must disclose method, included/excluded venues, time alignment, sample size and calculation time.

## AI research summary
`GET /api/v1/research/summary/{symbol}?interval=1h&limit=100` returns a versioned (`schema_version=1.0`) on-demand JSON snapshot containing:
- Request parameters and report generation time.
- Latest public trade observation, source event time, receipt time, and freshness.
- The exact candle window, source, timestamps, and candle count.
- Deterministic technical analysis results and methodology.
- Separate trade and candle verification statuses.
- Explicit limitations and no trading recommendation.

The summary is not persisted. A verified recent trade does not make the historical candle window `live_verified`.

## Multi-timeframe analysis
`GET /api/v1/analysis/multi-timeframe/{symbol}?limit=100` independently fetches and analyzes Binance 15m, 1h, 4h, 6h and 1d candles. Each timeframe has its own source, receipt timestamp, candle count and verification status. A failed timeframe is reported as unavailable while successful timeframes are retained; if all fail, the endpoint returns 503 with per-timeframe errors. This is not a synchronized cross-timeframe snapshot.

## Rolling 24-hour statistics
`GET /api/v1/stats/24h/binance/{symbol}` returns the Binance rolling 24-hour price change, percentage change, weighted average, open/high/low/last prices, base volume, quote volume, trade count and rolling-window boundaries. The response is `rolling_24h_statistics_unverified`; the window boundaries and local receipt timestamp do not prove the latest trade event time. Do not conflate the 24-hour statistics response with the independently verified recent-trade endpoint.


## Global asset directory
`GET /api/v1/coins?search={term}&page={n}&limit={n}` serves a searchable CoinGecko asset catalogue. The asset list comes from `/coins/list`; market metadata for the selected page is fetched from `/coins/markets` in batches of up to 50 IDs. The response includes `price_usd`, `change_24h_pct`, `market_cap_usd`, `volume_24h_usd`, `market_cap_rank`, `image_url`, `source_timestamp`, `received_at`, `cache_age_seconds`, `data_status` and `live_verified=false`.

CoinGecko market values are aggregated provider observations, not exchange-specific trades. A missing market row or missing numeric field remains null; the API and UI do not replace it with zero. Image URLs are accepted only from the provider's HTTPS coin-image hosts; the UI uses a symbol/name fallback if the image is missing or fails to load. The asset catalogue is cached for up to 24 hours and page market observations for up to 60 seconds within the running process. Cache age is returned explicitly. The free Demo API key and its request limits/quota apply.

The directory response also returns `catalogue_cache_age_seconds` and per-coin `cache_age_seconds`. These refer to this process's in-memory cache ages, not the provider event timestamp; consumers should retain both fields and must not interpret cache age as market-event age.


## Historical Binance candle windows
`GET /api/v1/candles/{symbol}` accepts optional `start_time_ms` and `end_time_ms` Unix millisecond boundaries. They are passed to Binance as `startTime` and `endTime`. Values must be non-negative integers; when both are supplied, end must be greater than start. `limit` remains bounded to 1–500. Historical candle responses remain OHLCV observations and are not latest-trade verification.


## Global market snapshot
`GET /api/v1/market/global` returns CoinGecko `/global` aggregated statistics: `market_cap_usd`, `volume_24h_usd`, `btc_dominance_pct`, `eth_dominance_pct`, `market_cap_change_24h_pct`, active cryptocurrency/market counts, optional fear-and-greed value/sentiment, provider `source_timestamp`, service `received_at`, and `cache_age_seconds`. The snapshot is cached for up to 60 seconds in process memory. `live_verified` is always false because these are aggregated global statistics, not venue-specific trades. Missing fields remain null.


## Market rankings
`GET /api/v1/market/rankings` returns `top_volume`, `top_gainers` and `top_losers` lists derived from one cached `/coins/markets` response ordered by market cap, first 100 assets only. Gain/loss lists require a non-null 24h percentage with the appropriate sign; volume leaders require non-null volume. The response includes `universe_scope`, `universe_count`, provider source timestamp, service receipt timestamp, cache age and `live_verified=false`. These lists are not the provider's global top-gainers endpoint and must not be described as covering every coin.


## Technical-analysis moving averages and volume
The shared analysis result includes `ema_9`, `ema_20`, `ema_50`, `ema_200`, `sma_20`, `sma_50`, `sma_200`, `volume_20_avg` and `volume_ratio_20`. 200-period averages remain null unless at least 200 completed candles are available. Single-timeframe and five-timeframe analysis endpoints default to 250 fetched candles (subject to the 500 maximum), and the response distinguishes fetched candles from completed candles used for calculations. All moving averages use completed candles only when the source provides `is_closed`.


## AI analyst research report
`GET /api/v1/analyst/{symbol}` returns a deterministic report documented in [AI_API.md](AI_API.md). The endpoint requires five independent Binance candle windows and available verified recent-trade data from Binance or Coinbase to produce conditional scenarios. If fewer than three windows succeed, no fresh verified reference price exists, or ATR is unavailable, scenarios are null and no-opportunity reasons are returned. Exchange comparisons retain venue and quote currency; spread is calculated only within matching quote currencies. Confidence scores are evidence weights, not probabilities. `is_trading_signal` and `execution_enabled` are always false.


## Four-hour research signals
Signal records use `signal_type=four_hour_research_signal`, a stable `signal_id`, `symbol`, `direction` (bullish, bearish, neutral or no_opportunity), `generated_at`, `expires_at`, `confidence_score`, entry reference range, invalidation, targets, risk/reward, source report timestamp, data quality, timeframes, and an `outcome` object. `is_trading_signal` and `execution_enabled` are always false.

The cycle evaluates active records against completed Binance 4h candles. If a candle touches both invalidation and a target, the result is `ambiguous_intrabar`; the system does not guess which occurred first. Outcomes are target_1_hit, target_2_hit, invalidated, ambiguous_intrabar, pending or expired_unresolved. Win rate includes only decisive target/stop outcomes; ambiguous and unresolved records are excluded. Confidence is an evidence score, not a win probability.

Durable records are versioned JSON files on the private `signals/archive` Git branch, with an aggregated `performance.json`. The website reads this branch using a read-only `GITHUB_ARCHIVE_TOKEN` secret. The scheduled workflow writes using GitHub Actions' repository-scoped `GITHUB_TOKEN`; it does not need an exchange key or database. If the token is not configured in Render, API history/performance fall back to local SQLite and explicitly report `durable=false`.


## Four-hour research signals

The signal pipeline is research-only. It never places orders and always sets `is_trading_signal=false` and `execution_enabled=false`.

### API endpoints
- `GET /api/v1/signals/health` reports archive reachability, local fallback status and schedule configuration. A configured token alone is not proof of archive reachability.
- `GET /api/v1/signals/history?days=30&limit=50&symbol=BTCUSDT&status=active` returns recent scan runs and flattened signal records from the private archive. If the GitHub token is absent, it returns the local SQLite fallback with `durable=false` and `data_status=archive_not_configured`.
- `GET /api/v1/signals/runs?days=30&limit=30` returns scan-run summaries.
- `GET /api/v1/signals/performance` returns outcome counts, decisive win rate and average R-multiple. A win/loss is counted only for target hits or invalidation; ambiguous OHLC outcomes and unresolved records are excluded.

### Generation and evaluation
The GitHub Actions workflow scans five high-volume eligible Binance Spot USDT pairs nominally every four hours. Each report uses the five analyst timeframes (15m, 1h, 4h, 6h and 1d), fresh verified Binance/Coinbase recent-trade references where available, and explicit no-opportunity states. The scan universe is limited to the selected Binance Spot USDT pairs; it is not a global market scan.

A directional record is research-only and expires after four hours. Activation requires a completed 4h candle close strictly above the bullish trigger or strictly below the bearish trigger; a high/low wick alone does not activate it. The activation candle itself is not used to count a target or stop because its intrabar movement occurred before close confirmation. Evaluation begins on later completed 4h candles. If stop and target are both touched in the same later OHLC candle, the result is `ambiguous_intrabar` because OHLC data cannot establish intrabar order. R-multiples are calculated from the actual entry, target and invalidation levels.

### Archive and operational status
The scheduled workflow writes versioned JSON runs and a performance summary to the separate private `signals/archive` Git branch using the workflow's repository-scoped token. The Render API reads it with a fine-grained token having read-only Contents permission (`GITHUB_ARCHIVE_TOKEN`). Local SQLite is a fallback only and is always reported as non-durable.

Scheduled runs are disabled by default. The workflow must first be present on the default branch; only then can the repository variable `SIGNALS_SCHEDULE_ENABLED=true` enable scheduled execution. The Render read-only token must also be configured before the API can read the private archive. A configured workflow file or token is not proof that a scheduled scan has run; verify workflow-run history and archive reachability separately.


## USDⓈ-M Futures
`GET /api/v1/futures/{symbol}` returns separate objects for `mark_price`, `funding_history`, `open_interest`, `open_interest_history` and `basis_history`. Current mark/index and current open interest carry freshness state; historical funding/OI/basis records are never labelled live. Open-interest history is restricted to the latest 30 days and may have gaps. Mark price is not Spot last price. Current OI contract quantity is distinct from historical OI value. See [FUTURES_API.md](FUTURES_API.md).


## Binance USDⓈ-M Futures
`GET /api/v1/futures/{symbol}` returns five independent components: mark/index price, funding history, current open interest, historical open interest and perpetual basis. The venue is always identified as Binance USDⓈ-M Futures and is never blended with Spot data.

- Current mark price and current open interest are marked verified only when the upstream matching-engine timestamp is within 30 seconds. A successful HTTP response or recent receipt time alone is insufficient.
- Funding history, historical open interest and basis are historical event series and are never labelled live.
- Current open-interest contract quantity and historical open-interest notional value are distinct measures.
- Historical open-interest coverage is limited to the latest 30 days and may contain gaps.
- The endpoint returns partial component data if one upstream metric fails; the overall quality state reports the number of successful components.
- Top-trader long/short ratios and complete public liquidation history are not provided. The former requires an API key; the latter is not available from the discontinued legacy all-market REST endpoint. No private account or trading endpoint is used.
- See [FUTURES_API.md](FUTURES_API.md) for the endpoint-level field reference.


## Volatility and breakout scans
`GET /api/v1/scanners/volatility` returns ATR(14)/close percentage, per-candle realized volatility, relative volatility rank, momentum and source/freshness fields. `GET /api/v1/scanners/breakouts` compares the latest completed close to the prior 20 completed candles; confirmation requires volume at least 1.5× the prior 20-candle average, RSI/MACD alignment and EMA20 trend alignment. These outputs are research classifications, not trading signals. See [SCANNERS.md](SCANNERS.md).


## Chart venue selection
The chart selector supports Binance Spot native pairs and Coinbase USD products. Binance requests use GET /api/v1/candles/{symbol}?interval=...&limit=...; Coinbase requests use GET /api/v1/candles/coinbase/{product_id}?granularity=...&start=...&end=.... Coinbase supports the chart's 15m, 1h, 4h, 6h and 1d windows as well as 1m/5m. Requests are capped at 349 buckets to respect the adapter's 350-candle maximum window. If the input pair is USDT-quoted (for example BTCUSDT), the UI maps its base asset to the Coinbase USD product (BTC-USD), displays the actual product and warns that the quote markets are not identical. Coinbase data must not be presented as a USDT-quoted observation. Both venues' OHLCV windows remain historical and live_verified=false.


## Stablecoin monitor
`GET /api/v1/stablecoins/monitor` returns available Binance Spot pairs for selected stablecoin bases quoted in USDT. `peg_deviation_bps_vs_usdt` measures deviation from 1 USDT, not 1 USD. Each row includes 24h ticker source time, receipt time, freshness, quote volume, 24h change and a threshold label. The response explicitly sets `global_supply_included=false`.
