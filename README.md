# Crypto Live Data Network

A source-aware cryptocurrency market-data, analytics, research, and decision-support platform for people and AI research agents.

## Principles
- Accuracy and provenance before speed or presentation.
- Exchange-specific data remains separated and attributable.
- Stale, cached, estimated, fallback, and unavailable data are never presented as verified live.
- No automated trading or order execution.
- Free resources only unless the owner explicitly authorizes a cost.
- Features are complete only after tests and operational verification.

## Current implementation
The FastAPI service provides a responsive dashboard, a CoinLore-ranked Top 100 market-cap table, a keyless CoinLore global asset catalogue and search, individual coin research profiles, Binance Spot/Coinbase venue-native market data, deterministic analysis, and conditional three-timeframe BUY/SELL/HOLD research. The old Top 10,000 browser directory and its Gainers/Losers pages are retired; the backend Top 10,000 snapshot remains optional. Aggregated quotes, candles and verified recent trades keep separate source/freshness semantics.

## Run locally
Requirements: Python 3.11+.
```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload
```
Dashboard: http://127.0.0.1:8000/  
API docs: http://127.0.0.1:8000/docs  
Tests: `pytest -q`

## API
- `GET /` — responsive research dashboard.
- `GET /coin/BTCUSDT` — shareable Binance pair detail page with chart and analysis workspace.
- `GET /api/v1/health` — process health, separate from feed verification.
- `GET /api/v1/data-quality` — configured venues and limitations.
- `GET /api/v1/coins/top-market-cap-10000` — optional backend-only snapshot of 10,000 CoinLore-ranked assets, with USD price, market cap, 24h change and separate provider/receipt timestamps. Uses 100 sequential 100-row pages; successful payload cached for five minutes. The browser no longer loads this snapshot.
- `GET /api/v1/coins/top-market-cap-10000/status` — read-only refresh status/progress; returns the complete snapshot only when a fresh complete cache is already available. It never starts provider work.
- `GET /api/v1/coins?search=bitcoin&page=1&limit=50` — keyless CoinLore global directory. With no search, it pages the lightweight `/assets/` catalogue and fetches selected-page USD quotes in one batch; with search, CoinLore returns up to 20 ranked matches with optional market fields. Catalogue metadata is cached in-process for 24 hours and quotes for 60 seconds. If quote data is unavailable, asset names remain visible with price marked unavailable.
- `GET /api/v1/coin-research/{coin_id}` — eleven CoinLore research sections for a single numeric provider ID: quote, project profile, markets, liquidity, social statistics, daily OHLCV, 24-hour intraday history, multi-period sparklines, technicals, performance and model forecast. The shareable website profile is `/asset/{coin_id}?rank={rank}`; Global Coin Search results open profiles in a separate tab. Profile access no longer depends on a preloaded ranked directory.
- `POST /api/v1/coins/top-market-cap-10000/refresh` — explicitly retries a failed background refresh. The legacy `/api/v1/coins/top-market-cap-1000` path remains as a compatibility alias and now returns 10,000 assets.
- `GET /api/v1/coins/top-market-cap` — first 100 assets ordered by CoinLore-reported USD market capitalization. Uses one `/tickers/` page, a separate five-minute preview cache and the same paced CoinLore adapter as the optional Top 10,000 snapshot. Aggregated and not exchange-specific/live-verified. CoinPaprika Free is no longer an active production data source.
- `GET /api/v1/prices/BTCUSDT` — Binance price ticker (unverified; source event timestamp absent).
- `GET /api/v1/stats/24h/binance/BTCUSDT` — rolling 24-hour price movement, base/quote volume and trade count (not event-time verified).
- `GET /api/v1/last-trade/binance/BTCUSDT` — latest public Binance trade with event-time freshness check.
- `GET /api/v1/last-trade/coinbase/BTC-USD` — latest public Coinbase trade with event-time freshness check.

Recent-trade endpoints mark an observation verified only when the exchange event timestamp is no more than 30 seconds old (and no more than five seconds in the future). The threshold is configurable per request up to 300 seconds.
- `GET /api/v1/candles/BTCUSDT?interval=1h&limit=100` — Binance Spot OHLCV.
- `GET /api/v1/candles/coinbase/BTC-USD?granularity=ONE_HOUR` — Coinbase candles; optional Unix-second `start` and `end`.
- `GET /api/v1/analysis/binance/BTCUSDT?interval=1h&limit=100` — RSI, MACD, EMA, Bollinger Bands, ATR, VWAP, momentum, realized volatility, pivot support/resistance, breakout and market-structure labels.
- `GET /assistant/market/BTCUSDT?interval=15m&limit=100` — uncached, browser-readable HTML rendering of the same AI research snapshot, for clients that cannot expose JSON responses.
- `GET /api/v1/research/summary/BTCUSDT?interval=1h&limit=100` — versioned AI-friendly snapshot with latest trade, candle window, analysis, provenance, and explicit quality status.
- `GET /api/v1/analysis/multi-timeframe/BTCUSDT?limit=100` — separate 1h, 4h and 1d analysis windows with per-timeframe provenance and partial-failure states.
- `GET /api/v1/analysis/analyst/BTCUSDT` — private-mode-only five-timeframe research (15m, 1h, 4h, 6h, 1d), with fresh Binance, Bybit Spot and Coinbase recent-trade observations, quote/event-time alignment, and explicit partial-data states. Requires `APP_ACCESS_MODE=private` plus HTTP Basic authentication; the shared process-local budget is 3 requests per 60 seconds. Research only; no order execution.
- `GET /docs` and `GET /openapi.json` — interactive and machine-readable API contracts.

## Deployment
- API/dashboard: https://crypto-live-data-network-api.onrender.com
- Render dashboard: https://dashboard.render.com/web/srv-dcme15bl550s738dak50
- GitHub: https://github.com/subediujwal/crypto-live-data-network

The existing Render Web Service is on the Free plan. Free-tier sleep behavior, quotas, and availability limitations apply. No database, paid add-on, or paid plan is configured. The Top 10,000 directory, global asset catalogue, coin search and per-coin research use CoinLore's keyless API; no API credential is required.

## Data limitations
- Binance ticker response contains no source event timestamp.
- Binance and Coinbase candle timestamps identify candle buckets, not latest trades.
- Top-100 market-cap rankings use CoinPaprika aggregated USD ticker observations, not exchange-specific prices or executable liquidity. The free public endpoint needs no key, returns up to 2,000 assets, allows 20,000 requests/month per IP, and updates within 10 minutes on the Free tier (use each row's provider timestamp to assess actual freshness). The adapter caches for five minutes and the dashboard polls at the same cadence. The dashboard paginates the 100 ranked assets in groups of 20. Free API terms are personal-use only and require visible CoinPaprika attribution.
- Top-10,000 rankings use CoinLore's paginated `/api/v2/tickers/` endpoint (100 sequential pages of 100), sorted by provider market-cap order. A cold refresh takes roughly 100 seconds at the provider's recommended one-request-per-second pacing, so the dashboard starts a process-local background refresh and polls progress rather than holding the initial page request open. Successful payloads cache for five minutes; Render restarts/sleep can clear the in-memory cache or interrupt a refresh. CoinLore documents free commercial and personal use with visible attribution, no API key or monthly quota, and recommends caching. Market snapshots refresh every few minutes. Aggregated quotes are not exchange-specific live trades.
- Coin research profiles load on demand for each ranked asset. Twelve source sections are requested (eleven REST plus one MCP research report) and cached per asset in process; REST and MCP calls are separately paced at approximately one request per second and honor HTTP 429/503 Retry-After. Profiles are not bulk-prefetched for all 10,000 assets, avoiding an unbounded multi-day crawl. Each section shows its own availability, provider timestamp when supplied, service receipt time and raw response; coverage varies by coin.
- The global asset directory uses CoinLore's keyless `/assets/` list and `/search/` endpoint. The no-search catalogue is cached for 24 hours; search is provider-limited to 20 matches. USD quote requests are batched for the visible page and cached for 60 seconds. If quote retrieval fails, directory metadata remains visible and prices are labelled unavailable. Search and quote values are aggregated provider observations, not exchange-specific live trades.
- The dashboard does not invent global market totals, gainers/losers, or unsupported statistics.
- The Coinbase candle endpoint is limited to 350 buckets per request.
- Historical persistence, continuous collection, WebSocket streaming, order books, and additional exchanges are not yet implemented.
- Technical analysis is descriptive and does not generate trading instructions.

See [Architecture](docs/ARCHITECTURE.md), [Data contract](docs/DATA_CONTRACT.md), [Frontend and analysis](docs/FRONTEND_AND_ANALYSIS.md), and [Roadmap](docs/ROADMAP.md).

## Cryptocurrency logos
The dashboard displays coin marks beside assets in the Top 100 and global catalogue, plus Bitcoin and Ethereum overview cards. Logo images are presentation-only and do not affect market-data provenance. The UI tries the CoinCap public icon CDN first, then the CC0 `cryptocurrency-icons` collection, and finally a ticker badge if no image exists. Image availability depends on third-party CDNs and browser connectivity.

## Hourly background research

The dashboard's first section displays an automatically published research snapshot targeted for one update per hour. A GitHub Actions workflow runs at minute 17 of each UTC hour and calls the existing Render API research endpoint sequentially for BTCUSDT, ETHUSDT, BNBUSDT, XRPUSDT and SOLUSDT, using 100 Binance Spot 1-hour candles per pair. It publishes `docs/research/latest.json` and a rolling 24-run `docs/research/history.json`; the dashboard fetches these public static JSON files only when the user opens the Hourly Research workspace or presses Refresh report; no periodic browser polling is used. No Render database, API key, paid service, or exchange credential is needed.

The schedule is best-effort: GitHub may delay or skip scheduled workflows, and the Render Free web service may be asleep during collection. The dashboard therefore displays the report's actual generated timestamp, an estimated next check, overdue/stale state, partial failures and source quality. Do not assume the update happened exactly on the hour. The initial report appears only after the first successful workflow run (or a manual `workflow_dispatch`). The scheduled workflow commits research JSON to `main`; source-code changes still follow the normal PR process.

Coverage is intentionally limited to the five named Binance Spot USDT pairs. Trade event freshness is evaluated separately from historical candle analysis; candle indicators remain `live_verified=false`. Results are descriptive, not predictions or trading instructions. No trading or order placement is implemented.

### Publication architecture note

The source GitHub repository remains private. The dashboard obtains `docs/research/latest.json` and `history.json` through `/api/v1/research/hourly/{latest|history}`, a same-origin backend proxy. The proxy uses the server-only `GITHUB_RESEARCH_READ_TOKEN` environment variable and exposes only the two generated JSON reports; it never exposes the credential or source repository contents. Configure a fine-grained GitHub token with Contents: read access to this repository only in Render Environment. No token belongs in frontend code, source files, or chat.


Coin profiles open in a separate browser tab from Global Coin Search, leaving the search results available. Each profile also displays a responsive 30/90/180/365-day daily candlestick chart from the same CoinLore OHLCV research response, with source and receipt provenance. The chart is aggregated USD daily data (up to 365 completed UTC days), not an exchange-specific live feed.


## Production coin research profiles
The Global Coin Search and individual coin research profiles are deployed on Render. Selecting a coin opens its profile in a new browser tab. Profiles include eleven on-demand CoinLore research sections and a daily USD OHLCV candlestick chart (30/90/180/365-day views). Missing provider fields are explicitly unavailable rather than inferred. Data is aggregated and not exchange-live-verified; the first cold directory refresh requires about 100 paced provider requests.


## CoinLore MCP research enrichment
The on-demand coin profile now includes an additional read-only CoinLore MCP research report alongside eleven REST sections. The composite report uses six sequential tools to add daily and weekly support/resistance with pivots/Fibonacci/confluence, full technical indicators, 13-day and long-term forecast scenarios, 90-day correlations against BTC/ETH/SOL/BNB, model backtest metrics and up to 25 recent headlines when available. External publisher headlines are not verified by CoinLore; technical levels and forecasts are not guarantees. The MCP server uses Streamable HTTP and requires no API key.


## Research-first loading and resource policy
- The landing page performs no market-data requests. It presents deliberate entry points for Global Coin Search, Market Research & Signals, and Binance Futures research.
- Market overview, gainers/losers, Top 100, charts, exchange comparisons, global catalogue search and indicator workspaces are loaded only when the user opens the relevant section.
- Removed automatic browser polling for prices, hourly reports, rankings, multi-timeframe signals and charts. The optional backend Top 10,000 cold refresh remains an explicit backend operation; there is no browser directory or progress polling.
- Hourly research is fetched on demand and cached in the page for that visit; the user can request a fresh report manually. It does not continuously poll the private GitHub report proxy.
- Per-coin research remains the primary workflow: the selected asset's REST/MCP sections load on demand, with provider pacing, per-coin caching, and explicit unavailable/partial states. There is no bulk profile crawl.
- These changes reduce idle browser traffic and avoid repeatedly waking the Render Free service for hidden widgets. They do not change the underlying provider's own update schedule or guarantee Render availability.
- CoinLore global catalogue remains keyless and cached; no CoinGecko Demo API key or other secret is required for global coin search.


## Binance Futures classical and quantum-inspired research
A research-only framework for Binance USD-M Futures is documented in [docs/QUANTUM_INSPIRED_STRATEGY.md](docs/QUANTUM_INSPIRED_STRATEGY.md). It covers causal derivatives features, fractional-Kelly comparisons, VaR/CVaR, execution-cost modelling, alpha hypotheses, QUBO/QAOA and quantum-inspired scenario research. The read-only Binance USD-M Futures data adapter, API route and manually triggered research workspace were merged in PR #34 at `4e7c9cb5dd4631429df5b60c22bb3a4261becd74`; opening the workspace does not fetch data until the user presses Load. Risk sizing, alpha signals, execution-cost models and quantum-inspired solvers remain research specifications, not validated trading functionality. No order execution, trading credentials, paid quantum hardware or live account control is included.


The research-first / reduced-idle-load changes were merged in PR #28 at `b59541ace443f72e92504773c18f96427c7bc421`. The research-first redesign is live on Render Free (deploy `dep-dcmlj7flot8c73a79us0`, commit `b59541ace443f72e92504773c18f96427c7bc421`). PR #34 (Futures research), PR #35 (bounded research request timeouts) and PR #36 (tokenless hourly research plus Bybit fallback) are merged to `main`. Render auto-deploy remains disabled; these changes have not been deployed. Production remains on the earlier research-first commit `b59541ace443f72e92504773c18f96427c7bc421`.


## On-demand hourly research and venue fallback
Hourly market research is now generated on demand by the API and cached for one hour on complete results (shorter retry windows for partial/unavailable results). Binance Spot candles are primary; Bybit Spot candles are a separately attributed fallback. The report never combines a Binance trade observation with Bybit candles. The scheduled GitHub Actions publisher has been disabled; optional archival is manual only. Bybit candle finality uses the exchange response timestamp, and incomplete candles are excluded from indicators.

The five-timeframe analyst endpoint is merged to main (PR #73) but remains private-only and is not currently consumed by the separate public New Research static dashboard. Do not make it public or wire it to the public site until the owner decides the access model and provider/licensing review is complete.


The private analyst API response preserves per-timeframe source URLs, latest completed candle close times, receipt times, completed-candle status and candle-cache age. Coinbase is queried only when the requested pair is USD-quoted; non-USD quote pairs do not spend a request on an incompatible USD product.


## Website completion tracker

See [Website Completion Master Checklist](docs/WEBSITE_COMPLETION_CHECKLIST.md) for the authoritative step-by-step implementation, verification, research-quality, historical-validation and release plan. This file is updated as work progresses and should be read before each future website task.


## Market Research & Signals

The Top 10,000 ranked browser directory and dependent Top Gainers/Top Losers pages have been removed. Global Coin Search remains the primary way to find assets and open individual research profiles. The server-side Top 10,000 snapshot API/cache are retained but are no longer loaded by the browser.

The on-demand Market Research & Signals workspace analyses a selected Binance Spot pair across completed 1h, 4h and 1d candles and a fresh event-time-verified trade. It returns conditional BUY or SELL scenarios only when same-venue source, freshness, trend, momentum and structure rules pass; otherwise it returns HOLD/no opportunity. The shared process-local limit is 6 requests per 60 seconds. No automatic 10,000-coin scanner, account access or order execution is included.

Binance Spot data attribution and license links are displayed in the workspace. The data and derived research are for non-commercial use under the reviewed CC BY-NC-SA 4.0 terms; commercial/monetized use requires separate written licensing permission. CoinPaprika Free customer-facing redistribution scope remains a separate release gate.


## Research-first dashboard and public source licensing

The Top 10,000 browser directory and its dependent Top Gainers/Top Losers pages have been removed. Global Coin Search remains the primary asset-discovery path; selecting a result opens the individual CoinLore research profile and its daily candlestick chart. The Top 100 overview remains, now using the first 100 CoinLore market-cap-ranked tickers from a single API page. The optional backend Top 10,000 snapshot remains separate and is not requested by the browser.

The Top 100 endpoint and CoinLore global catalogue use CoinLore's free API with visible attribution and provider pacing/caching. CoinPaprika Free is no longer wired into the active FastAPI application; its adapter module/tests are retained as inactive historical code only.

GET /api/v1/analysis/signal/{symbol} returns on-demand, bounded Binance Spot 1h/4h/1d conditional BUY/SELL/HOLD research. It requires completed same-venue candles and a fresh event-time-verified trade, returns HOLD when evidence or provenance is insufficient, and does not place orders. The public request budget is six requests per 60 seconds per service process. Binance-derived data/research is non-commercial and attributed under the reviewed CC BY-NC-SA 4.0 terms; do not monetize or sell signals without separate written licensing permission.
