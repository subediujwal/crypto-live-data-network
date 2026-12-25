# Market Data Contract

The API returns venue-specific records. Planned sources or features are not represented as active until integrated and tested.

## Top 100 by market capitalization
- `GET /api/v1/coins/top-market-cap` uses CoinPaprika's keyless USD ticker endpoint as the primary source and normalizes 100 rows by reported USD market capitalization.
- If CoinPaprika raises a provider/data error, the API attempts a first-page CoinLore global catalogue fallback. The fallback is explicitly labelled with `fallback_for=CoinPaprika Top 100`, `fallback_reason`, its own source, and `aggregated_fallback_not_exchange_specific`; it can contain fewer than 100 rows. If both providers fail, the endpoint returns an explicit unavailable response.
- CoinPaprika rows preserve provider identity/rank, USD price, market cap, 24-hour volume/change, provider `last_updated` converted to UTC, and service `received_at`. Missing quote fields remain null and are recorded in `missing_fields`.
- Both primary and fallback data are aggregated provider observations, not exchange-specific trades, proof of tradability, or executable liquidity. Both remain `live_verified=false`.
- CoinPaprika successful responses are cached in-process for 300 seconds. The fallback CoinLore catalogue and its batched quote data use separate provider caches. Expired cache is not silently presented as fresh.
- CoinPaprika's keyless free endpoint is subject to the provider's published request limits, refresh cadence, personal-use terms and attribution requirement. Verify current terms before commercial use.

## Global asset directory and search
- `GET /api/v1/coins?page=1&limit=50` uses CoinLore API v2 `/assets/` for the lightweight global asset list (ID, name, symbol, slug and provider rank). The list is cached in-process for 24 hours. It is provider metadata; a listing is not proof of an active market.
- The selected page's USD quotes are fetched in one batched CoinLore `/ticker/` request for up to 100 IDs and cached per asset for 60 seconds. Quote fields retain CoinLore's `meta.synced_at` as `source_timestamp` and the local response time as `received_at`.
- `GET /api/v1/coins?search={term}` uses CoinLore `/search/?q={term}&include=market`. The provider returns up to 20 matches; the API reports `search_limited=true` and one result page rather than implying that the count is exhaustive.
- If the quote endpoint is unavailable or rate-limited, the directory metadata remains available with null price fields and an explicit `price_error`; missing prices are never changed to zero. Search/quote data is aggregated and always `live_verified=false`.
- The directory and search are keyless. Requests share CoinLore's global serialized request gate, approximately one request per second, and honor the provider's Retry-After cooldown.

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


## Production dashboard market-data path
- BTC/ETH overview prices call Coinbase recent-trade routes: /api/v1/last-trade/coinbase/BTC-USD?max_age_seconds=30 and the corresponding ETH-USD route. Cards display source_timestamp, received_at, freshness.age_ms, data_status and live_verified. Stale observations are marked STALE; request failures clear the old price and show UNAVAILABLE.
- The dashboard maps BTCUSDT/ETHUSDT UI selections to Coinbase native BTC-USD/ETH-USD chart products. The displayed chart title identifies the Coinbase product and USD quote; it must not be described as a USDT venue pair.
- Coinbase candle responses contain OHLCV, open_time, calculated close_time and service received_at. They remain live_verified=false because candle bucket times are not latest-trade event timestamps. The latest chart window refreshes every 30 seconds while visible; refresh requests do not overlap and outdated responses are discarded/queued.
- Technical analysis remains on Binance Spot and is not silently switched by the chart source. Binance failures must remain visible as degraded analysis, not be substituted with Coinbase data without a separate source label.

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
`GET /api/v1/analysis/multi-timeframe/{symbol}?limit=100` independently fetches and analyzes Binance 1h, 4h and 1d candles. Each timeframe has its own source, receipt timestamp, candle count and verification status. A failed timeframe is reported as unavailable while successful timeframes are retained; if all fail, the endpoint returns 503 with per-timeframe errors. This is not a synchronized cross-timeframe snapshot.

## Project purpose and non-commercial scope

Owner-confirmed purpose (2026-12-25): this project is non-commercial. It exists to provide ChatGPT with timely, source-attributed cryptocurrency market data so that analysis and research can use fresher evidence and avoid unsupported assumptions. It is not intended to sell data, provide a paid customer feed, execute trades, or operate as a commercial data-redistribution service. The owner has not authorized subscriptions or spending; use genuinely free sources and disclose limits.

This purpose does not make every provider's terms automatically permissive. Distinguish private/internal AI research use from data displayed or redistributed to the public. Confirm the intended exposure and each source's licence before enabling or claiming public redistribution rights. Treat exchange-origin data, aggregator-derived rankings, reference rates, and analytics as separate source classes with independent attribution, freshness, and licensing rules.

## Provider licensing and public display gate

Provider API availability and attribution do not by themselves establish permission to redistribute provider data on a public website. The current published terms require review before public exposure:

- CoinPaprika Free is described as personal use only; its pricing page says showing data to customers or redistributing it requires Enterprise. API terms require prominent `Powered by CoinPaprika` attribution. References: https://coinpaprika.com/api/pricing and https://coinpaprika.com/terms-api.
- CoinLore API v2 docs describe the API as free with attribution, but the published Terms of Use state that copying, redistributing or commercial use of its content is prohibited without express written consent. References: https://api.coinlore.net/api/v2/docs/ and https://dev.coinlore.com/terms-of-use.

Coin Metrics Community API is a possible non-commercial candidate for selected asset/network/reference-rate metrics: its API docs describe free community data under a Creative Commons licence, and its public data archive identifies CC BY-NC 4.0. Coverage is metric- and asset-specific, the community tier is rate-limited, and it is not a drop-in replacement for a full market-cap ranking or live exchange candles. Use it only after confirming the site is non-commercial and checking the exact metric's community availability. References: https://github.com/coinmetrics/product-docs/blob/master/docs/access-our-data/api/README.md ; https://github.com/coinmetrics/data/blob/master/LICENSE.

Do not infer that attribution alone authorizes public redistribution. No paid provider plan is authorized. Obtain written permission for the actual public-display use case or replace the provider with a source whose licence clearly permits it. Until then, mark the affected public-data sections as a release/licensing blocker; do not claim provider licensing is cleared.

## Global Coin Search and provider identity

The browser's Global Coin Search sends text queries to CoinLore v2 `/search/?q=...`, which supports names, symbols, slugs and token contract addresses and returns up to 20 provider-ranked matches. Numeric CoinLore provider-ID lookup through `/price/?ids={id}&include=market_cap,volume_24h,change_24h` was implemented and merged in PR #86 (merge commit `dd95723f86477ec732d48e53777a7cb34afffdb1`). Unknown IDs and zero-result text queries return an empty result set; the UI must not fabricate a match or map an ambiguous ticker to a single asset.

Official provider reference: https://dev.coinlore.com/cryptocurrency-data-api (Search and Simple prices sections). Provider text-search and exact-ID behavior are distinct and must remain separately tested.

## Conditional Binance Spot market signal

`GET /api/v1/analysis/signal/{symbol}` returns an on-demand, conditional BUY/SELL/HOLD research report. It has a shared process-local budget of 6 requests per 60 seconds. Candle analysis is cached for 15 seconds; the recent Binance trade is fetched on every request.

A directional scenario requires all 1h, 4h and 1d candle rows to match the requested Binance Spot symbol, contain sufficient completed candles, and preserve source/receipt timestamps. The signal route fetches Binance Spot server time from `/api/v3/time` (briefly cached for five seconds) and classifies candle completion against that reference. Each row exposes `completion_time_reference` and `completion_time_timestamp`. If server time is unavailable, the candle adapter labels the local-clock reference explicitly and the signal builder returns HOLD; local-clock completion is not eligible for BUY/SELL.

The server-time plus three-candle bundle has a 12-second aggregate deadline. The remaining time is passed to each Binance/Bybit provider request; no new interval request is started after expiry. Completed rows are retained, expired rows are marked unavailable with `deadline_exceeded=true`, and a bundle with no completed timeframe returns 503. The latest-trade observation is refreshed after the candle bundle and is not included in this candle-collection deadline.

HTTP 403, 418, 429 and 451 responses are treated as access/rate restrictions, not transient failures. The signal route stops further Binance requests, does not try Bybit as a substitute, and returns HOLD with the upstream status and retry information. Binance Spot uses a five-minute default shared cooldown for 403/451 when no longer Retry-After is supplied. The Futures adapter likewise stops subsequent section requests after 403/451 and preserves explicit unavailable section states.

A separate fresh Binance recent-trade event for the same pair is mandatory. Bybit fallback candles, mixed venues, stale candles/trades, timestamp inconsistencies, insufficient samples or conflicting evidence produce HOLD/no opportunity. Evidence scores are weights, not probabilities or win rates. Scenarios are conditional research only; there are no account endpoints, order placement or automated trading.

## Rolling 24-hour statistics
`GET /api/v1/stats/24h/binance/{symbol}` returns the Binance rolling 24-hour price change, percentage change, weighted average, open/high/low/last prices, base volume, quote volume, trade count and rolling-window boundaries. The response is `rolling_24h_statistics_unverified`; the window boundaries and local receipt timestamp do not prove the latest trade event time. Do not conflate the 24-hour statistics response with the independently verified recent-trade endpoint.


## Top-100 market-cap rankings
`GET /api/v1/coins/top-market-cap` uses the keyless CoinPaprika Free API endpoint `GET https://api.coinpaprika.com/v1/tickers?quotes=USD`. The adapter filters invalid/missing USD market-cap rows, sorts by the provider's reported USD market capitalization descending, and returns exactly 100 rows. Each row includes the provider identity, normalized rank, USD price, market capitalization, 24h volume/change, provider `last_updated` converted to UTC, service `received_at`, `data_status=aggregated_market_data`, and `live_verified=false`. This is aggregated cross-market data, not a venue-native trade or executable liquidity.

The free CoinPaprika tier requires no key or registration, covers up to 2,000 assets, allows 20,000 requests/month per IP and currently publishes updates within 10 minutes. The adapter cache and dashboard poll interval are five minutes; that local interval is not a provider freshness guarantee. Use each row's source_timestamp to assess actual age. Free API use is limited to personal use and requires visible “Powered by CoinPaprika” attribution. Check the provider's current terms and quotas before any commercial use. On provider failure or incomplete data, the API returns unavailable; it never substitutes expired rankings as current. The global coin search/catalogue is now backed by CoinLore's keyless `/assets/`, `/search/` and batched `/ticker/` endpoints; it does not require a CoinGecko Demo API key.


## Browser-readable AI snapshot bridge

`GET /assistant/market/{symbol}?interval=15m&limit=100` renders the existing `/api/v1/research/summary/{symbol}` payload as uncached HTML. The complete JSON is visible in a `pre` block and also embedded as `application/json`. This is a transport/readability compatibility layer, not a second market-data source. It preserves Binance venue identity, event time, receipt time, freshness status, candle timestamp semantics, and the existing warning that candles are not latest-trade verified. Responses send `Cache-Control: no-store` and `X-Robots-Tag: noindex`.

This bridge is intended to test whether browser-based AI clients can retrieve the same on-demand snapshot when their web reader cannot expose a raw JSON endpoint. It does not itself grant ChatGPT a persistent custom connector or guarantee that every browser reader can access the Render host. Verify the deployed URL with a real browser/web retrieval before claiming the bridge works.


## Top 10,000 by market capitalization
- `GET /api/v1/coins/top-market-cap-10000` returns exactly 10,000 CoinLore listings in the provider's documented market-cap order, fetched as 100 sequential 100-row pages. `market_cap_rank` is the one-based position in that ordered result; the raw nullable provider `rank` is preserved separately as `provider_rank`. The legacy `/api/v1/coins/top-market-cap-1000` path remains as a compatibility alias and now returns the same 10,000-row snapshot.
- Each row contains provider ID, name, symbol, rank, USD price, USD market cap, 24-hour volume/change, provider quote timestamp, and service receipt timestamp.
- The response is aggregated and always `live_verified=false`; it is not a venue-native trade, executable liquidity, or a Binance/Coinbase/Bybit/Kraken listing assertion.
- The adapter uses CoinLore's keyless `/api/v2/tickers/` API; no credentials are required. It preserves provider `meta.synced_at` per row and service receipt time, validates continuous ranks 1–10,000, unique IDs, pagination continuity, and descending known market-cap values, and caches for five minutes.
- Since the 100 pages are fetched sequentially, the provider can update between page requests. The response therefore includes `provider_page_timestamps`, `collection_started_at`, `collection_finished_at`, and `provider_timestamp_consistency` (`consistent_provider_snapshot`, `mixed_provider_snapshots`, or `incomplete_provider_timestamps`). The legacy top-level `provider_timestamp` is the first page's timestamp only; it must not be interpreted as a timestamp for every page.
- Successful results are cached for 300 seconds and the dashboard polls every five minutes. CoinLore recommends approximately one request per second, caching, and polling no more frequently than source data changes; the adapter fetches 100 100-row pages sequentially per cache miss; a cold refresh can therefore take roughly 100 seconds at the documented fair-use pacing. The API response is cached in process for 300 seconds; Render instance restarts or sleep can clear this memory cache.
- The dashboard uses `GET /api/v1/coins/top-market-cap-10000/status` to start/check a process-local background refresh and polls it every three seconds while the first snapshot is being built. Status reports completed pages; the complete `snapshot` is returned only after all 10,000 rows pass validation. `POST /api/v1/coins/top-market-cap-10000/refresh` explicitly retries a failed refresh. This avoids holding the dashboard's initial HTTP request open for the full ~100-second collection. The original snapshot endpoint remains synchronous for compatibility/API consumers.
- Background refresh state and cache are process-local. A Render restart/sleep can interrupt an in-flight refresh and clear cached data; the next dashboard request starts a new full refresh. No partial snapshot or stale fallback is served as current.
- CMC's published commercial terms limit the license to one registered product, with end users using the product for personal, non-commercial purposes; data may appear only as part of the product, not as a standalone data feed. Prominent attribution is required. The owner must register/accept the current terms for the website before enabling public data display.

## Hourly published research

The dashboard consumes `docs/research/latest.json`, `last-successful.json` and `history.json`, generated by `scripts/publish_hourly_research.py` from `GET /api/v1/research/summary/{symbol}?interval=1h&limit=100`. Coverage is BTCUSDT, ETHUSDT, BNBUSDT, XRPUSDT and SOLUSDT; Binance Spot is primary and Bybit Spot is a separately attributed fallback. Each report preserves its actual candle venue and any recent trade must come from that same venue. The collector validates exchange-clock candle finality, continuity, freshness and completed-candle-only indicator provenance before publishing. A top-level status is `completed`, `partial` or `unavailable`; individual failed symbols are listed in `errors`. The history file retains the latest 24 run summaries.

A report's generation timestamp is not an exchange event timestamp. Recent trades can be live-verified only through the API's event-time freshness test. OHLCV candles and all indicators calculated from them remain historical context with `live_verified=false`. The frontend labels this distinction and marks old reports as overdue/stale. The scheduled workflow is best-effort, not a guarantee of exactly-on-the-hour publication.

## Publication availability caveat

The hourly JSON files are written into a private GitHub repository; browser clients must never read a raw private-repository URL or receive the GitHub token. The draft same-origin API proxy reads only the approved report/history paths through a server-side fine-grained `GITHUB_RESEARCH_READ_TOKEN` with Contents: read access, validates their schemas, and returns report JSON without exposing the token or other repository contents. This proxy remains draft-only until owner-approved merge and verification that the Render environment contains the correctly scoped token.


## Top 10,000 coin research profiles
- GET /api/v1/coin-research/{coin_id} returns the available CoinLore profile for one numeric provider asset ID. The website links each ranked Top 10,000 row to a shareable /asset/{coin_id}?rank={rank} page and provides previous/next navigation by market-cap rank from 1 through 10,000.
- Eleven independently reported sections are requested: ticker quote, project profile, trading markets, liquidity, social statistics, daily OHLCV history (up to the provider's 365-day endpoint limit), 24-hour intraday history, multi-period sparklines, technical indicators, historical performance, and model forecast.
- Each section preserves the provider's raw response, service receipt timestamp, provider timestamp when supplied, cache state, and explicit available/unavailable/not-requested status. Missing fields are not inferred. HTTP 429 or 503 stops further calls in that profile request; Retry-After is preserved and honored for subsequent requests, including both seconds and HTTP-date forms.
- All CoinLore calls share a serialized process-local request gate with approximately one request per second pacing. Per-asset sections are cached in process with field-specific TTLs (60 seconds to 24 hours). Render restarts/sleep clear this cache.
- Profiles are loaded on demand when a user opens an asset, not bulk-prefetched for all 10,000 assets. This respects provider pacing and avoids an unbounded 90,000-request crawl. Every ranked asset has a profile route; source coverage varies by coin and must not be represented as complete when provider sections are absent.
- Aggregated quote/market data is not exchange-specific latest-trade data and remains live_verified=false. Technical analysis is a provider daily snapshot; forecast values are model outputs, not guaranteed future prices.

- The CoinLore request gate honors both numeric Retry-After seconds and HTTP-date Retry-After values; tests cover the HTTP-date cooldown. Research array sections render a readable first-page preview (24 rows, up to 10 columns) while preserving the complete raw provider response for inspection. Quote overview now includes circulating/total/max supply and 1h/24h/7d percentage changes when supplied.


## Coin profile navigation and candlestick chart
- Selecting a coin from the Top 10,000 directory or global coin search opens its shareable `/asset/{coin_id}` profile in a separate browser tab, preserving the directory/search tab.
- Each profile includes a responsive daily candlestick chart drawn from the same on-demand CoinLore `/coin/ohlcv/` response already requested for research. The chart offers 30/90/180/365-day views and only plots validated provider OHLCV rows; it retains source timestamp and service receipt provenance and explicitly labels the feed as aggregated USD daily candles, not exchange-specific live trades.
- CoinLore documents daily OHLCV as open/high/low/close/volume in USD, up to 365 days, newest first, with daily completed UTC days. Intraday series are separate data and must not be conflated with this daily candlestick chart.

- Candlestick axis and latest-price labels use significant-digit formatting rather than a fixed decimal-place cap, so very low-priced assets do not misleadingly round to zero.

- Follow-up PR #24 merged as `cb1cf9f0a20e2d4e43ea100b202f4e47a44bff4e`: coin profile cards now flatten nested project/contract metadata into readable fields and render valid provider HTTP(S) URLs as safe external links; full raw JSON remains available. The exact-head GitHub Actions push and pull-request checks passed before merge.


## 2026-12-24 — Production deployment of Top 10,000 coin research profiles
- PR #22 merged as `2c1e6e081a18ae898649549959c6e58fded29bca`; PR #24 merged as `cb1cf9f0a20e2d4e43ea100b202f4e47a44bff4e`. Both exact-head CI runs passed before merge.
- Main deployed commit: `c7077052916257e73801b67a19df09965153322c`.
- Render service `crypto-live-data-network-api` deployment `dep-dcml6utckfvc73fgio3g` reached `live`. Build logs show successful build, application startup completed, Render announced service live, and homepage `GET /` returned HTTP 200. The health-check endpoint continued returning HTTP 200 during rollout. Render service remains Free, Singapore, auto-deploy disabled; no paid resources were created.
- Profiles for every ranked Top 10,000 directory asset are on-demand. Selecting a coin opens `/asset/{coin_id}` in a new tab from the directory and global search. The page displays eleven CoinLore research sections and a daily OHLCV candlestick chart with 30/90/180/365-day range controls; nested project/contract fields and safe provider links are readable, with complete raw JSON retained.
- Important verification boundary: this execution session could not directly fetch the external Render JSON endpoints, so the complete live 10,000-row CoinLore refresh and per-coin profile payloads have not been independently read back here. The deployed code validates 100 pages of 100 assets before showing the directory; a cold refresh is approximately 99 seconds at the provider's recommended pacing. Profile sections load on demand and may be absent for some assets.
- CoinLore values are aggregated, not exchange-specific live trades. Daily OHLCV is historical completed UTC-day data (up to 365 days), not a live candle feed. Render process-local caches clear after restarts/sleep; no persistent paid database was added.


## CoinLore MCP research section
- A twelfth section, `mcp_research`, uses CoinLore's read-only Streamable HTTP server at `https://mcp.coinlore.com/mcp` and six sequential tools: `research_coin`, `get_support_resistance` for daily and weekly intervals, `get_technical_analysis`, `get_price_forecast`, and `get_coin_news` (up to 25 headlines). It also requests 90-day correlations against bitcoin, ethereum, solana and binance-coin.
- The composite report can include daily/weekly support and resistance, pivot points, Fibonacci levels, confluence zones, extended moving averages and oscillators, 13-day and long-term forecast scenarios, benchmark correlations, model backtest metrics and recent headlines. Each tool's status, source timestamp, receipt time and error/retry details are retained; partial results remain visible when one tool fails. External publisher headlines are not verified by CoinLore; forecasts and technical levels are not guarantees.
- MCP requests are paced at approximately one per second and honor HTTP 429/503 Retry-After in seconds or HTTP-date form. Complete reports are cached for 900 seconds, partial reports for 120 seconds, and rate-limited reports are not cached. The adapter retains at most 200 coin reports using LRU eviction. The MCP server is documented as unauthenticated and read-only; REST sections remain available if MCP is unavailable.


## 2026-12-24 — Research-first, lazy-loading dashboard policy
- The landing page is a static research-first entry point and makes no API requests on load.
- Hourly Research is fetched only when opened or manually refreshed; its page does not poll the private GitHub proxy on a timer.
- Global catalogue, Top 10,000 directory, gainers/losers, Top 100, market overview, charts, exchange comparisons and technical-analysis workspaces are loaded only when opened.
- All periodic browser timers for prices, hourly reports, Top 100, multi-timeframe signal and charts have been removed. Top 10,000 refresh progress is polled every 15 seconds only while the directory/mover workspace remains active.
- Coin research remains on-demand per asset, with provider pacing, caching and explicit source/provenance states. No bulk 10,000-profile crawl is performed.
- Goal: reduce idle requests and unnecessary wake-ups on Render Free while making coin research the primary workflow. This does not alter provider refresh cadence or make data live-verified.


## Binance USD-M Futures research API
- `GET /api/v1/research/binance-futures/{symbol}?interval=1h&limit=100` is merged to `main` in PR #34 (`4e7c9cb5dd4631429df5b60c22bb3a4261becd74`) as an on-demand, read-only research snapshot. It is not yet deployed to production.
- The adapter calls Binance public `/fapi/v1/time`, `premiumIndex`, `fundingRate`, `openInterest`, `/futures/data/openInterestHist`, `takerlongshortRatio`, `globalLongShortAccountRatio`, `/fapi/v1/depth`, and `/fapi/v1/klines` endpoints sequentially. It uses no API key or account endpoints and caches each symbol/interval/limit snapshot for 60 seconds.
- Each section preserves source URL, source timestamp where supplied, service receipt time, freshness age/threshold, status, raw data and any error. The combined snapshot always has `live_verified=false`; mark/index observations are not latest-trade verification.
- Klines are filtered against Binance server time and only completed candles are returned. If server time is unavailable, candle completion is not inferred.
- Descriptive features include mark/index basis, funding history z-score, OI value change, taker-flow imbalance, global long/short account ratio, top-book spread/depth imbalance, and realized volatility from completed candles. These are not alpha signals.
- The top-trader account/position ratio endpoints are omitted because current Binance docs require an API key. The liquidation WebSocket stream and historical liquidation archive are not included.
- Binance USD-M Futures data remains separate from Binance Spot and all other venues. Every feature preserves contract, native symbol, interval, timestamps, freshness, candle-completion and availability metadata.
- The hybrid classical / quantum-inspired research design is specified in [QUANTUM_INSPIRED_STRATEGY.md](QUANTUM_INSPIRED_STRATEGY.md). Kelly/CVaR, execution-cost models, alpha hypotheses, QUBO/QAOA, QMC and quantum-walk are not implemented as validated strategy logic. No account sizing, orders or live execution are enabled.


## Scheduled hourly market research
- `GET /api/v1/research/hourly/latest` generates the five-symbol hourly report on demand without a private GitHub token. Complete snapshots cache for 3600 seconds; partial snapshots for 300 seconds; unavailable snapshots for 60 seconds.
- `GET /api/v1/research/hourly/history` returns at most 24 process-local run summaries. This history is lost when the Render Free service sleeps or restarts; the optional archival workflow is manual only.
- Binance Spot candles are primary. If a Binance candle request fails, Bybit Spot candles may be used as a separately attributed fallback. Never combine a Binance trade observation with Bybit candles, and never present mixed-venue timeframes as one synchronized series.
- Bybit V5 kline responses carry an exchange response timestamp. Candle completion is classified against that timestamp; missing server time is rejected. Candle timestamps are bucket boundaries, not latest-trade timestamps, and `live_verified` remains false.
- Technical analysis excludes incomplete candles. The current MACD(12,26,9) signal calculation requires at least 34 completed observations; fewer candles are unavailable rather than filled or extrapolated.
- The hourly GitHub Actions workflow no longer runs on a cron schedule. It is available only through manual workflow dispatch for optional archival.


## Binance Spot single-timeframe Technical Analysis

The `/api/v1/analysis/binance/{symbol}` route uses a 15-second process-local candle cache, but it fetches/revalidates Binance server time for every response, including cache hits. The cached candle window is checked against the current exchange clock before indicator calculation. Only fixed-length intervals with known UTC alignment are accepted (`1s`, `1m`, `3m`, `5m`, `15m`, `30m`, `1h`, `2h`, `4h`, `6h`, `8h`, `12h`, `1d`, `3d`); weekly and calendar-month intervals are rejected because they require different alignment rules.

Integrity gates: require a non-empty candle list; timezone-aware open/close timestamps; open times aligned to the interval; exact one-interval spacing with no gaps, duplicates or out-of-order rows; Binance's inclusive close boundary (`close_time = open_time + interval - 1 ms`); finite positive OHLC; finite non-negative volume; and at least 34 completed candles. `is_closed` is recomputed from `close_time < Binance server_time_ms` on every request. The still-forming candle is excluded from indicators. The latest completed close must be no older than one interval plus 15 seconds, and the local receipt timestamp must be no older than 30 seconds (a 5-second future-clock tolerance is allowed).

Response provenance includes `source_timestamp` and `latest_completed_candle_close_time` (both the last completed candle's inclusive close), `source_timestamp_semantics`, `completion_time_reference=exchange_server_time`, `completion_time_timestamp`, `completed_candles_only`, `candle_continuity`, input/completed/requested candle counts, `freshness` with source/receipt ages and thresholds, and candle cache status/age. `live_verified` remains false: historical OHLCV is not a latest-trade observation. Upstream HTTP 403 and 451 are preserved so access restrictions are not hidden as generic gateway errors. The frontend exposes symbol/timeframe controls, source/receipt/finality/cache metadata and null-safe indicator values.


### Integrity hardening addendum — 2026-12-25

The single-timeframe API's strict path rejects JSON booleans in any OHLCV field; validates object shape, finite values, positive OHLC, non-negative volume and internally consistent high/low; and verifies continuity, timezone-aware boundaries, exchange-clock candle finality and source/receipt freshness before computing indicators. A malformed provider payload is returned as an upstream-data failure instead of an unhandled internal error.

The strict server-time route and the older precomputed multi-timeframe analyst consumer use separate cache-key variants because the strict route defers analysis until after validation. The shared Binance adapter invalidates its short-lived server-time cache whenever it receives HTTP 403/418/429/451, preventing a previously cached clock from hiding a new restriction. A separate 26-test copied-source helper harness passed, but the full repository tests and exact-head CI remain NOT VERIFIED due to runner allocation failure. Full evidence and limitations: `docs/research/TECHNICAL_ANALYSIS_AUDIT_2026-12-25.md`.


### 2026-12-25 — Technical Analysis Binance kline integer-integrity audit
- Independent source review found the Binance Spot kline adapter used `int()` directly on open/close timestamps and `trade_count`. This could coerce booleans, truncate fractional floats, and allow a malformed trade-count conversion to escape as a raw ValueError (which the single-timeframe route could misclassify as client HTTP 422).
- Fixed adapter parsing to require integer-shaped timestamps/counts, reject booleans and fractional floats, and reject negative trade counts. Invalid provider metadata now raises ExchangeDataError so the API classifies it as an upstream-data failure. Added six parameterized adapter regressions covering boolean timestamps/count, malformed count text, negative count and fractional count.
- Commit: `2f935791af021089f33beb2a677968e0e767a862` on `fix/technical-analysis-server-time`, PR #115 remains draft/open/unmerged.
- Exact-head PR Actions run `51802432042` / job `160148505729` failed before runner allocation: `runner_id=0`, empty runner name, `steps=[]`. No test executed. CI remains NOT VERIFIED; exact evidence and no-cost help are recorded in issue #112.
- Static source inspection confirms the strict integer parser and regression cases are present. A separate review of the candle-window status found it intentionally reports whether the requested raw input window was returned; completed candle count is separately disclosed and indicators filter to `is_closed=True`. No change made to that status semantics.
- Next: continue independent TA route/cache/UI review, then verify exact-head full pytest/Node suites on a functioning no-cost runner. Do not merge/deploy or purchase resources.
## Hourly Research publisher and archive contract

The per-symbol research endpoint uses Binance Spot as primary and Bybit Spot as a separately attributed fallback. It fetches/revalidates the selected venue's exchange clock on every response, including candle-cache hits. Binance candle close times are inclusive (`open + interval - 1 ms`); Bybit close times are exclusive (`open + interval`). It validates continuity, timestamp alignment, OHLC bounds, finite positive prices, non-negative volume, latest completed-close age (at most one interval +15 seconds), and local receipt age (at most 30 seconds). It recomputes candle completion from the correct venue clock and calculates indicators only from completed candles. Recent trade data is fetched from the same venue as the candle window; Binance trades are never combined with Bybit candles.

The publisher writes `latest.json` for the latest attempt, `last-successful.json` for the most recent attempt with at least one successful market, and a bounded 24-run `history.json`. An all-unavailable attempt updates latest/history but cannot overwrite last-successful. Such a run is marked failed in GitHub Actions only after the failure report has been committed.

The same-origin API proxy reads the private repository through the GitHub Contents API using a server-side fine-grained `GITHUB_RESEARCH_READ_TOKEN` with Contents: read access. The token is not exposed to frontend code or response bodies. The proxy validates report type, symbol coverage, timeframe, candle count and history schema. Its 60-second read cache is bypassed by `force=true`; this flag never calls Binance or Bybit.

Do not claim hourly publication is live until an owner-approved merge, a successful scheduled workflow run, a fresh private-archive read and correct Render token/service configuration are verified.
