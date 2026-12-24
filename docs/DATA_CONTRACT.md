# Market Data Contract

The API returns venue-specific records. Planned sources or features are not represented as active until integrated and tested.

## Top ten by market capitalization
- `GET /api/v1/coins/top-market-cap` returns exactly 100 CoinPaprika USD ticker rows sorted by reported market capitalization descending. It requires no API key and returns aggregated, not exchange-specific, data.
- Each row preserves provider `market_cap_rank`, current USD price, market capitalization, 24-hour volume/change, provider `last_updated` timestamp and service `received_at` timestamp.
- The response is `aggregated_not_exchange_specific` and always `live_verified=false`. It is not a venue feed, proof of tradability, or executable liquidity.
- Successful provider responses are cached in-process for 60 seconds. A provider failure is returned as unavailable; expired cache is not silently presented as fresh.
- The endpoint uses the keyless CoinPaprika Free API and remains subject to its free-tier request quota, refresh cadence, personal-use terms and attribution requirement.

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


## Bybit Spot candles
- `GET /api/v1/candles/bybit/{symbol}?interval=1h&limit=100&category=spot` uses the public Bybit V5 `/v5/market/kline` endpoint; no API key is required for public Spot market data.
- Supported intervals include 1m, 3m, 5m, 15m, 30m, 1h, 2h, 4h, 6h, 12h, 1d and 1w. The adapter validates the provider's OHLCV fields, converts Unix-millisecond bucket starts to UTC, sorts oldest-to-newest, and records service `received_at`.
- Bybit kline start times are candle-bucket opening times, not latest-trade event timestamps. The adapter reports `is_closed` using the bucket boundary and service receipt time; technical indicators exclude still-forming candles whenever finality metadata is present. Direct candle responses retain the incomplete latest bucket for charting. Responses remain `live_verified=false`.

## Production dashboard market-data path
- BTC/ETH overview prices call Coinbase recent-trade routes: /api/v1/last-trade/coinbase/BTC-USD?max_age_seconds=30 and the corresponding ETH-USD route. Cards display source_timestamp, received_at, freshness.age_ms, data_status and live_verified. Stale observations are marked STALE; request failures clear the old price and show UNAVAILABLE.
- The dashboard maps BTCUSDT/ETHUSDT UI selections to Coinbase native BTC-USD/ETH-USD chart products. The displayed chart title identifies the Coinbase product and USD quote; it must not be described as a USDT venue pair.
- Coinbase candle responses contain OHLCV, open_time, calculated close_time and service received_at. They remain live_verified=false because candle bucket times are not latest-trade event timestamps. The latest chart window refreshes every 30 seconds while visible; refresh requests do not overlap and outdated responses are discarded/queued.
- Multi-timeframe analysis uses Binance Spot as primary and may retry a failed interval on Bybit Spot. The actual venue, source URL and receipt time are returned per timeframe. It never substitutes Coinbase candles or blends candles from different venues into one timeframe.

## Analysis
`GET /api/v1/analysis/binance/{symbol}?interval=1h&limit=100` returns indicators and methodology for the exact candle window used. It is descriptive, not predictive or a trading recommendation.

## Status and aggregates
Receipt time is ingestion metadata. Missing event timestamps remain null. Candle windows remain unverified; only a recent-trade endpoint with a valid exchange event timestamp can set `live_verified=true`. Cross-exchange aggregation is not implemented; future aggregates must disclose method, included/excluded venues, time alignment, sample size and calculation time.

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
`GET /api/v1/analysis/multi-timeframe/{symbol}?limit=100` independently fetches Binance 1h, 4h and 1d candles and retries an unavailable interval on Bybit Spot. Each timeframe reports its actual exchange, source URL, receipt timestamp, candle count, verification status and whether fallback was used. A failed interval remains unavailable while successful intervals are retained; if all sources fail, the endpoint returns 503 with both venue errors. If successful timeframes come from different venues, the response is marked `exchange=mixed`; the homepage refuses to calculate a single directional signal from mixed-venue frames. Even when all candles come from one venue, a BUY/SELL research signal requires a separate recent trade whose exchange event timestamp passes the freshness check and whose venue matches all three candle windows. Historical candles alone never qualify. This is not a synchronized cross-timeframe snapshot.

## Rolling 24-hour statistics
`GET /api/v1/stats/24h/binance/{symbol}` returns the Binance rolling 24-hour price change, percentage change, weighted average, open/high/low/last prices, base volume, quote volume, trade count and rolling-window boundaries. The response is `rolling_24h_statistics_unverified`; the window boundaries and local receipt timestamp do not prove the latest trade event time. Do not conflate the 24-hour statistics response with the independently verified recent-trade endpoint.


## Top-100 market-cap rankings
`GET /api/v1/coins/top-market-cap` uses the keyless CoinPaprika Free API endpoint `GET https://api.coinpaprika.com/v1/tickers?quotes=USD`. The adapter filters invalid/missing USD market-cap rows, sorts by the provider's reported USD market capitalization descending, and returns exactly 100 rows. Each row includes the provider identity, normalized rank, USD price, market capitalization, 24h volume/change, provider `last_updated` converted to UTC, service `received_at`, `data_status=aggregated_market_data`, and `live_verified=false`. This is aggregated cross-market data, not a venue-native trade or executable liquidity.

The free CoinPaprika tier requires no key or registration, covers up to 2,000 assets, allows 20,000 requests/month per IP and updates on average every five minutes. The adapter and dashboard use a five-minute cache/poll interval. Free API use is limited to personal use and requires visible “Powered by CoinPaprika” attribution. Check the provider's current terms and quotas before any commercial use. On provider failure or incomplete data, the API returns unavailable; it never substitutes expired rankings as current. The global coin search/catalogue is now backed by CoinLore's keyless `/assets/`, `/search/` and batched `/ticker/` endpoints; it does not require a CoinGecko Demo API key.


## Browser-readable AI snapshot bridge

`GET /assistant/market/{symbol}?interval=15m&limit=100` renders the existing `/api/v1/research/summary/{symbol}` payload as uncached HTML. The complete JSON is visible in a `pre` block and also embedded as `application/json`. This is a transport/readability compatibility layer, not a second market-data source. It preserves Binance venue identity, event time, receipt time, freshness status, candle timestamp semantics, and the existing warning that candles are not latest-trade verified. Responses send `Cache-Control: no-store` and `X-Robots-Tag: noindex`.

This bridge is intended to test whether browser-based AI clients can retrieve the same on-demand snapshot when their web reader cannot expose a raw JSON endpoint. It does not itself grant ChatGPT a persistent custom connector or guarantee that every browser reader can access the Render host. The returned snapshot records the actual candle venue; Binance trade observations are omitted when the candle fallback came from Bybit. Verify the deployed URL with a real browser/web retrieval before claiming the bridge works.


## Top 10,000 by market capitalization
- `GET /api/v1/coins/top-market-cap-10000` returns exactly 10,000 CoinLore listings in the provider's documented market-cap order, fetched as 100 sequential 100-row pages. `market_cap_rank` is the one-based position in that ordered result; the raw nullable provider `rank` is preserved separately as `provider_rank`. The legacy `/api/v1/coins/top-market-cap-1000` path remains as a compatibility alias and now returns the same 10,000-row snapshot.
- Each row contains provider ID, name, symbol, rank, USD price, USD market cap, 24-hour volume/change, provider quote timestamp, and service receipt timestamp.
- The response is aggregated and always `live_verified=false`; it is not a venue-native trade, executable liquidity, or a Binance/Coinbase/Bybit/Kraken listing assertion.
- The adapter uses CoinLore's keyless `/api/v2/tickers/` API; no credentials are required. It preserves provider `meta.synced_at` per row and service receipt time, validates continuous ranks 1–10,000 and descending market-cap values, and caches for five minutes.
- Successful results are cached for 300 seconds and the dashboard polls every five minutes. CoinLore recommends approximately one request per second, caching, and polling no more frequently than source data changes; the adapter fetches 100 100-row pages sequentially per cache miss; a cold refresh can therefore take roughly 100 seconds at the documented fair-use pacing. The API response is cached in process for 300 seconds; Render instance restarts or sleep can clear this memory cache.
- The dashboard uses `GET /api/v1/coins/top-market-cap-10000/status` to start/check a process-local background refresh and polls it every three seconds while the first snapshot is being built. Status reports completed pages; the complete `snapshot` is returned only after all 10,000 rows pass validation. `POST /api/v1/coins/top-market-cap-10000/refresh` explicitly retries a failed refresh. This avoids holding the dashboard's initial HTTP request open for the full ~100-second collection. The original snapshot endpoint remains synchronous for compatibility/API consumers.
- Background refresh state and cache are process-local. A Render restart/sleep can interrupt an in-flight refresh and clear cached data; the next dashboard request starts a new full refresh. No partial snapshot or stale fallback is served as current.
- CMC's published commercial terms limit the license to one registered product, with end users using the product for personal, non-commercial purposes; data may appear only as part of the product, not as a standalone data feed. Prominent attribution is required. The owner must register/accept the current terms for the website before enabling public data display.

## Hourly research snapshot
- `GET /api/v1/research/hourly/latest` generates an on-demand snapshot for BTCUSDT, ETHUSDT, BNBUSDT, XRPUSDT and SOLUSDT using 100 1h candles per market. Binance Spot is primary; failed candle requests may use Bybit Spot. Each market report retains its actual exchange, source URL, receipt time, candle window, technical analysis, data-quality state and limitations.
- Complete snapshots are cached in process for up to 3600 seconds; partial snapshots retry after 300 seconds and fully unavailable snapshots after 60 seconds. The cache is cleared by Render Free sleep/restart. The endpoint does not require a GitHub read token.
- `GET /api/v1/research/hourly/latest?force=true` bypasses a still-fresh process cache when the user explicitly refreshes. `GET /api/v1/research/hourly/history` returns the last 24 process-local run summaries. This short history is also cleared on restart/sleep.
- The hourly GitHub Actions publisher continues to archive `docs/research/latest.json` and a rolling 24-run `history.json` in the private repository for durable audit history. The website does not fetch these private files.
- The dashboard triggers the on-demand snapshot when loaded and refreshes its view every five minutes. This is not a guaranteed scheduler while Render is asleep. Candle indicators remain `live_verified=false`; Binance trade observations are never combined with Bybit candles.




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
- A twelfth section, `mcp_research`, uses CoinLore's read-only Streamable HTTP server at `https://mcp.coinlore.com/mcp` and the `research_coin` tool. It requests optional recent news and 90-day correlations against bitcoin, ethereum, solana and binance-coin.
- The report may include nearest daily support/resistance, volatility, benchmark correlations, model forecast backtest accuracy and up to five recent headlines. Missing parts remain unavailable. External publisher headlines are not verified by CoinLore; forecasts and technical levels are not guarantees.
- MCP responses are cached per coin for 900 seconds in process. The client supports JSON and SSE responses, uses approximately one request per second, and honors HTTP 429/503 Retry-After in seconds or HTTP-date form. The MCP server is documented as unauthenticated and read-only; REST sections remain available if MCP is unavailable.
