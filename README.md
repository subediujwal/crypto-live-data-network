# Crypto Live Data Network

A source-aware cryptocurrency market-data, analytics, research, and decision-support platform for people and AI research agents.

## Project purpose and non-commercial scope

Owner-confirmed purpose (2026-12-25): this project is non-commercial. It exists to provide ChatGPT with timely, source-attributed cryptocurrency market data so that analysis and research can use fresher evidence and avoid unsupported assumptions. It is not intended to sell data, provide a paid customer feed, execute trades, or operate as a commercial data-redistribution service. The owner has not authorized subscriptions or spending; use genuinely free sources and disclose limits.

This purpose does not make every provider's terms automatically permissive. Distinguish private/internal AI research use from data displayed or redistributed to the public. Confirm the intended exposure and each source's licence before enabling or claiming public redistribution rights. Treat exchange-origin data, aggregator-derived rankings, reference rates, and analytics as separate source classes with independent attribution, freshness, and licensing rules.

## Principles
- Accuracy and provenance before speed or presentation.
- Exchange-specific data remains separated and attributable.
- Stale, cached, estimated, fallback, and unavailable data are never presented as verified live.
- No automated trading or order execution.
- Free resources only unless the owner explicitly authorizes a cost.
- Features are complete only after tests and operational verification.

## Current implementation
The FastAPI service provides a responsive dashboard, a CoinPaprika-ranked Top 100 table with labelled CoinLore fallback, a keyless CoinLore global asset catalogue and search, individual asset research profiles, Binance Spot ticker and OHLCV candles, Coinbase public OHLCV candles, deterministic technical analysis, conditional same-venue market signals, and a source-aware coin detail drawer with Coin-vs-Bitcoin intelligence. The Top 100 and homepage market-leader rows open the source-aware detail drawer; the drawer compares a strict BTC/ETH/BNB/XRP/SOL Binance Spot USDT allowlist against BTC using completed, synchronized candles, explicit horizon status, data-gap diagnostics and a bounded evidence score (not a profit probability). 7d/30d lookbacks use daily candles. The old Top 10,000 browser directory and its Gainers/Losers pages are retired; the backend Top 10,000 snapshot remains optional. Both venues remain independent. Ticker/candle timestamps are interpreted according to the source contract; the API deliberately keeps `live_verified=false` because the implemented endpoints do not establish latest-trade freshness.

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

## Access model and provider clearance

The intended deployment model is a public read-only dashboard with separate owner authentication for scanner and operational routes. The production service is already configured with `APP_ACCESS_MODE=public`, but the deployed main branch still treats scanner endpoints as private-mode-only. The owner-session implementation is in draft PR #249 and is **not deployed**. Until that PR is merged and deployed, public-mode scanner routes remain unavailable.

After the owner-auth code is deployed, configure `SCANNER_OWNER_PASSWORD` and `SCANNER_SESSION_SECRET` only in Render's secret manager. The example file leaves both blank. The browser receives only a 30-minute HttpOnly, Secure, SameSite=Strict session cookie; it does not store the password in localStorage. Legacy `APP_ACCESS_MODE=private` continues to use site-wide Basic authentication.

Provider data-use permission is a separate gate from login and connectivity. Binance Spot, Binance USD-M Futures, Bybit, Coinbase, Kraken, CoinGecko, CoinPaprika and CoinLore clearance flags default to false. Provider-backed routes and cached responses return HTTP 451 until the corresponding clearance is explicitly enabled. Do not enable a flag without written permission for this hosted ChatGPT-facing use. Public dashboard access and owner login do not imply permission to redistribute provider data.

## API
- `GET /` — responsive research dashboard.
- `GET /coin/BTCUSDT` — shareable Binance pair detail page with chart and analysis workspace.
- `GET /api/v1/health` — process health, separate from feed verification.
- `GET /api/v1/data-quality` — configured venues, limitations, connectivity switches and separate provider data-use clearance.
- `POST /api/v1/scanner/auth/login`, `GET /api/v1/scanner/auth/session`, `POST /api/v1/scanner/auth/logout` — owner sign-in, session status and sign-out for the public-dashboard access model.
- `GET /api/v1/coins/top-market-cap-10000` — exactly 10,000 CoinLore-ranked assets, 50 per page in the dashboard, with USD price, market cap, 24h change and separate provider/receipt timestamps. Uses 100 sequential 100-row pages from the keyless CoinLore API; successful payload cached for five minutes.
- `GET /api/v1/coins/top-market-cap-10000/status` — read-only refresh status/progress; returns the complete snapshot only when a fresh complete cache is already available. It never starts provider work.
- `POST /api/v1/research/universe/scan` — owner-only, provider-disabled-by-default first-pass spot-universe screen. Reads the lightweight CoinLore global `/assets/` identity catalogue (24-hour cache), selects at most 10,000 assets by provider rank and stable provider ID, and reports discovered, selected, truncated, invalid-row and duplicate-ID counts. Only after provider-use clearance plus both `BINANCE_DATA_ACCESS_ENABLED=true` and `UNIVERSE_SCAN_BINANCE_ENABLED=true`, fetches one Binance Spot market catalogue and one 24-hour ticker snapshot. Explicit Spot permission is required; missing permission is excluded. Bulk ticker statistics have no per-asset latest-trade event time, so output remains `live_verified=false`; no technical signal or order execution is produced.
- `POST /api/v1/research/universe/analyze` — owner-authenticated, provider-gated end-to-end discovery + venue-liquidity screening + bounded technical analysis of up to 10 top-liquidity pairs requesting 201 candles and retaining 200 completed 1h/4h/1d candles per pair. Uses exchange server time and the strict technical validator, then applies the existing final signal engine to at most three technically ranked candidates using a fresh same-Binance trade event. BUY/SELL outputs are conditional research scenarios, not executable trading signals; stale, incomplete, mixed-venue or conflicting evidence remains HOLD. Synchronous/in-process only; no persisted job history or resume guarantee.
- `GET /api/v1/coins?search=bitcoin&page=1&limit=50` — keyless CoinLore global directory. With no search, it pages the lightweight `/assets/` catalogue and fetches selected-page USD quotes in one batch; with search, CoinLore returns up to 20 ranked matches with optional market fields. Catalogue metadata is cached in-process for 24 hours and quotes for 60 seconds. If quote data is unavailable, asset names remain visible with price marked unavailable.
- `GET /api/v1/coin-research/{coin_id}` — eleven CoinLore research sections for a single numeric provider ID: quote, project profile, markets, liquidity, social statistics, daily OHLCV, 24-hour intraday history, multi-period sparklines, technicals, performance and model forecast. The shareable website profile is `/asset/{coin_id}`. Global Coin Search retains its separate-tab profile workflow; the Top 100 and homepage market-leader rows use the source-aware coin-detail drawer. The drawer resolves CoinPaprika provider IDs to numeric CoinLore IDs using exact identity matching and fails closed on ambiguous or mismatched identities. The legacy Top 10,000 snapshot API remains backend-only and is not requested by the browser.
- `POST /api/v1/coins/top-market-cap-10000/refresh` — explicitly retries a failed background refresh. The legacy `/api/v1/coins/top-market-cap-1000` path remains as a compatibility alias and now returns 10,000 assets.
- `GET /api/v1/coins/top-market-cap` — top 100 assets ordered by CoinPaprika-reported USD market capitalization, including USD price, market cap, 24h change, provider timestamp and service receipt time. Aggregated and not exchange-specific/live-verified. Valid named assets remain listed when an individual quote field is missing; unavailable values are returned as null.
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
- `GET /api/v1/analysis/signal/BTCUSDT` — on-demand conditional BUY/SELL/HOLD research. BUY/SELL requires three completed Binance Spot candle windows verified against Binance server time plus a fresh same-pair event-time trade; if server time, candles, or trade freshness is unavailable, the result is HOLD. The server-time plus three-candle bundle has a 12-second aggregate deadline, with remaining time passed to provider requests. HTTP 403/418/429/451 access or rate restrictions stop further Binance requests and never trigger Bybit fallback. Shared process-local budget: 6 requests per 60 seconds. Evidence scores are not probabilities; no order execution is available.
- `GET /api/v1/analysis/analyst/BTCUSDT` — owner-only five-timeframe research (15m, 1h, 4h, 6h, 1d), with fresh Binance, Bybit Spot and Coinbase recent-trade observations, quote/event-time alignment, and explicit partial-data states. In `APP_ACCESS_MODE=public`, requires the signed owner session; in legacy `APP_ACCESS_MODE=private`, site-wide HTTP Basic authentication remains required. The shared process-local budget is 3 requests per 60 seconds. Research only; no order execution.
- `GET /docs` and `GET /openapi.json` — interactive and machine-readable API contracts.

- `app/analysis/universe_technical.py` — pure, fail-closed 1h/4h/1d candidate technical ranking for supplied Binance candle bundles. Requires at least 200 sequential, closed candles per timeframe, exchange-server-time completion metadata, fresh receipts, OHLCV consistency, and positive venue quote volume. Reuses existing RSI/MACD/ATR/EMA20/EMA50 calculations and adds EMA200, volume expansion, ATR-percent, liquidity, directional trend/momentum, timeframe-agreement and data-quality components. This is a research shortlist helper only: it always returns `signal=HOLD` and `signal_eligible=false`; no scan worker invokes it yet.

## Deployment
- API/dashboard: https://crypto-live-data-network-api.onrender.com
- Render dashboard: https://dashboard.render.com/web/srv-dcme15bl550s738dak50
- GitHub: https://github.com/subediujwal/crypto-live-data-network

The existing Render Web Service is on the Free plan. Free-tier sleep behavior, quotas, and availability limitations apply. No database, paid add-on, or paid plan is configured. Global Coin Search and per-coin research use CoinLore's keyless API. Text search covers names, symbols, slugs and token contract addresses. Exact numeric provider-ID lookup is proposed in PR #86 and is not yet merged into main. The retained Top 10,000 snapshot API is not loaded by the browser. No API credential is required.

## Authentication rate-limit deployment limitation

The login and legacy Basic-auth throttles are process-local and use the ASGI client address. Behind a reverse proxy, that address may identify the proxy rather than the original visitor, causing multiple visitors to share one bucket. The application deliberately does not trust arbitrary `X-Forwarded-For` values; forwarded client identity must not be enabled without an explicit trusted-proxy configuration. Until a trusted proxy chain and distributed limiter are configured and tested, treat this as a shared per-process bucket and a possible owner-availability limitation, not as per-visitor protection.

## Binance cooldown and scanner auto-loop

Binance Retry-After is parsed as seconds or an HTTP date and provider cooldown state is written to the configured scan-job store. This can survive an application-process restart only while the SQLite database file itself survives. Render's default Free filesystem is ephemeral, so cooldown state is not guaranteed to survive an instance restart, spin-down, or redeploy; durable cross-instance protection requires an owner-approved persistent store, which is not configured. If an attached store cannot be read, Binance access fails closed with HTTP 503. If Binance omits Retry-After, the adapter uses conservative defaults: 120 seconds for HTTP 418, 60 seconds for 429, and 300 seconds for 403/451. While a recorded cooldown is active, further Binance requests are suppressed.

The scanner's opt-in automatic loop waits for the provider cooldown to expire plus an additional 60-second safety buffer. It exposes a Stop control and pauses if cooldown state cannot be verified. It also refuses automatic restart unless cooldown persistence is confirmed durable: PostgreSQL-backed scan jobs qualify, or an owner must explicitly set `SCANNER_COOLDOWN_DURABILITY_CONFIRMED=true` only after verifying that the SQLite database path is on persistent storage. The default is false, so Render Free's ephemeral SQLite filesystem does not qualify; manual scan requests remain subject to the separate provider and cooldown gates. These controls reduce repeated requests; they do not guarantee that Binance will unblock a Render IP or make a live scan available.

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

GitHub currently reports this repository as public (checked 2026-12-26); repository visibility is separate from dashboard access and should be changed only with owner confirmation. The dashboard obtains `docs/research/latest.json` and `history.json` through `/api/v1/research/hourly/{latest|history}`, a same-origin backend proxy. The proxy uses the server-only `GITHUB_RESEARCH_READ_TOKEN` environment variable and exposes only the two generated JSON reports; it never exposes the credential or source repository contents. Configure a fine-grained GitHub token with Contents: read access to this repository only in Render Environment. No token belongs in frontend code, source files, or chat.


Global Coin Search profiles continue to open in a separate browser tab, leaving search results available. The Top 100 and homepage market leaders use a right-side coin detail drawer with quote metrics, aggregated daily OHLCV, provider technicals, markets/liquidity and conditional Binance Spot research for five explicitly mapped USDT pairs. The drawer preserves source/receipt provenance, does not claim CoinLore data is exchange-live, and refuses ambiguous or mismatched provider identity. The chart is aggregated USD daily data, not an exchange-specific live feed.


## Production coin research profiles
Global Coin Search opens individual coin research profiles in a new browser tab. Top 100 and homepage market-leader rows use the source-aware coin detail drawer (merged PR #145). The legacy Top 10,000 snapshot API is retained for optional backend research but is not part of the current browser interface. Full profiles include eleven on-demand CoinLore research sections and a daily USD OHLCV candlestick chart (30/90/180/365-day views). Missing provider fields are explicitly unavailable rather than inferred. Data is aggregated and not exchange-live-verified; the first cold directory refresh requires about 100 paced provider requests.


## CoinLore MCP research enrichment
The on-demand coin profile now includes an additional read-only CoinLore MCP research report alongside eleven REST sections. The composite report uses six sequential tools to add daily and weekly support/resistance with pivots/Fibonacci/confluence, full technical indicators, 13-day and long-term forecast scenarios, 90-day correlations against BTC/ETH/SOL/BNB, model backtest metrics and up to 25 recent headlines when available. External publisher headlines are not verified by CoinLore; technical levels and forecasts are not guarantees. The MCP server uses Streamable HTTP and requires no API key.


## Research-first loading and resource policy
- The landing page performs no market-data requests. It presents deliberate entry points for Global Coin Search and Market Research & Signals.
- Market overview, gainers/losers, Top 100, charts, exchange comparisons, global catalogue search and indicator workspaces are loaded only when the user opens the relevant section.
- Removed automatic browser polling for prices, hourly reports, rankings, multi-timeframe signals and charts. The retired Top 10,000 browser directory is not requested; no directory refresh or progress polling runs in the browser.
- Hourly research is fetched on demand and cached in the page for that visit; the user can request a fresh report manually. It does not continuously poll the private GitHub report proxy.
- Per-coin research remains the primary workflow: the selected asset's REST/MCP sections load on demand, with provider pacing, per-coin caching, and explicit unavailable/partial states. There is no bulk profile crawl.
- These changes reduce idle browser traffic and avoid repeatedly waking the Render Free service for hidden widgets. They do not change the underlying provider's own update schedule or guarantee Render availability.
- CoinLore global catalogue remains keyless and cached; no CoinGecko Demo API key or other secret is required for global coin search.


## Binance Futures classical and quantum-inspired research
A research-only framework for Binance USD-M Futures is documented in [docs/QUANTUM_INSPIRED_STRATEGY.md](docs/QUANTUM_INSPIRED_STRATEGY.md). It covers causal derivatives features, fractional-Kelly comparisons, VaR/CVaR, execution-cost modelling, alpha hypotheses, QUBO/QAOA and quantum-inspired scenario research. The read-only Binance USD-M Futures data adapter, API route and manually triggered research workspace were merged in PR #34 at `4e7c9cb5dd4631429df5b60c22bb3a4261becd74`; opening the workspace does not fetch data until the user presses Load. Risk sizing, alpha signals, execution-cost models and quantum-inspired solvers remain research specifications, not validated trading functionality. No order execution, trading credentials, paid quantum hardware or live account control is included.


The research-first / reduced-idle-load changes were merged in PR #28 at `b59541ace443f72e92504773c18f96427c7bc421`. The research-first redesign is live on Render Free (deploy `dep-dcmlj7flot8c73a79us0`, commit `b59541ace443f72e92504773c18f96427c7bc421`). PR #34 (Futures research), PR #35 (bounded research request timeouts) and PR #36 (tokenless hourly research plus Bybit fallback) are merged to `main`. Render auto-deploy remains disabled; these changes have not been deployed. Production remains on the earlier research-first commit `b59541ace443f72e92504773c18f96427c7bc421`.


## On-demand hourly research and venue fallback
Hourly market research is now generated on demand by the API and cached for one hour on complete results (shorter retry windows for partial/unavailable results). Binance Spot candles are primary; Bybit Spot candles are a separately attributed fallback. The report never combines a Binance trade observation with Bybit candles. The scheduled GitHub Actions publisher has been disabled; optional archival is manual only. Bybit candle finality uses the exchange response timestamp, and incomplete candles are excluded from indicators.

The five-timeframe analyst endpoint is owner-only. It is not part of the public dashboard; owner authentication does not override provider-use clearance or licensing restrictions.


The private analyst API response preserves per-timeframe source URLs, latest completed candle close times, receipt times, completed-candle status and candle-cache age. Coinbase is queried only when the requested pair is USD-quoted; non-USD quote pairs do not spend a request on an incompatible USD product.


## Website completion tracker

See [Website Completion Master Checklist](docs/WEBSITE_COMPLETION_CHECKLIST.md) for the authoritative step-by-step implementation, verification, research-quality, historical-validation and release plan. This file is updated as work progresses and should be read before each future website task.


## Coin vs Bitcoin intelligence

The coin detail drawer includes a same-venue comparison workspace for uniquely verified BTC, ETH, BNB, XRP and SOL identities against Binance Spot USDT candles. It aligns completed candles by exact UTC timestamps, reports relative returns/correlation, withholds scores on stale or insufficient evidence, and labels the 0–100 relative-strength value as an evidence weight rather than a profit probability. Supported requested views are 5m, 15m, 1h, 4h, 1d, 7d and 30d; 7d/30d use daily candles as lookback horizons. See [Coin vs Bitcoin Intelligence](docs/COIN_VS_BITCOIN_INTELLIGENCE.md). This implementation is integrated into the coin-detail feature branch and remains research-only until all release checks pass.

## Coin detail drawer

See [Coin detail drawer](docs/COIN_DETAIL_DRAWER.md) for the source-aware asset detail view, identity handling, existing API reuse, signal eligibility guardrails and known limits.

## Market Research & Signals

The Top 10,000 ranked browser directory and dependent Top Gainers/Top Losers pages have been removed. Global Coin Search remains the primary way to find assets and open individual research profiles. The server-side Top 10,000 snapshot API/cache are retained but are no longer loaded by the browser.

The on-demand Market Research & Signals workspace analyses a selected Binance Spot pair across completed 1h, 4h and 1d candles and a fresh event-time-verified trade. It returns conditional BUY or SELL scenarios only when same-venue source, freshness, trend, momentum and structure rules pass; otherwise it returns HOLD/no opportunity. The shared process-local limit is 6 requests per 60 seconds. A separate private Binance pair-scanner job API is documented below; it does not change the selected-pair signal route or enable account access or order execution.

Binance Spot data attribution and license links are displayed in the workspace. The data and derived research are for non-commercial use under the reviewed CC BY-NC-SA 4.0 terms; commercial/monetized use requires separate written licensing permission. CoinPaprika Free customer-facing redistribution scope remains a separate release gate.


### Decision field semantics for the universe analysis API

The private `POST /api/v1/research/universe/analyze` response contains a top-level `decision` summary and per-candidate `final_verification` reports. These fields must not be interpreted as interchangeable:

- Top-level `decision.signal` is the aggregate research direction (`BUY`, `SELL`, or `HOLD`). It is a conditional research hypothesis, not an order, investment recommendation, or probability of profit.
- Top-level `decision.signal_eligible` is the publication-eligibility gate. In the current implementation it is explicitly `false` for every aggregate decision. A `BUY` or `SELL` value therefore does **not** mean an eligible/published setup.
- Per-candidate `final_verification.signal` is the result of the candidate's conditional same-venue candle and recent-trade checks. It is still research output, not a trade instruction.
- Per-candidate `final_verification.research_status` describes the verification outcome (for example, `no_opportunity` or `not_eligible_for_final_trade_check`). Do not assume a `verified_setup` status exists: the current API does not publish eligible setups.
- `execution_enabled` and `is_trading_signal` remain false. There is no order execution.

Consumers must not display a `BUY`/`SELL` direction as an eligible setup unless the API contract is deliberately changed, tested, and the eligibility gate is true. In the current version, treat every aggregate decision as non-publishable research context.

### Scanner reliability and release contracts

- [SQLite-backed scanner job model](docs/SCAN_JOB_MODEL.md) — merged PR #155 adds the private job API, bounded worker batches, checkpoints and idempotency; restart durability still requires an authorized persistent volume.
- [Nine-stage scan coverage contract](docs/SCAN_COVERAGE_CONTRACT.md) — emitted by first-pass scan (stages 1–5 measured; later stages null) and full analyze/job results (all nine measured); includes provenance, monotonicity and aggregate-decision denominator.
- [Production scanner verification checklist](docs/PRODUCTION_SCANNER_VERIFICATION.md) — a release checklist, not evidence that production verification has been performed.


## Provider licensing gate

Public display rights for the current CoinPaprika and CoinLore aggregated data are not marked cleared. CoinPaprika Free is personal-use only and customer-facing redistribution requires Enterprise; CoinLore's API documentation says free with attribution, but its Terms of Use prohibit redistribution without express written consent. No paid plan is authorized. See `docs/DATA_CONTRACT.md` and the completion checklist before any public release.


## Browser integration and CORS

- The separate React/Vite static website repository is subediujwal/New-research. Its Global Coin Search integration is tracked in PR #4 and opens individual /asset/{coin_id} profiles in a new tab.
- API PR #85 adds a strict CORS allowlist for https://new-research-market-dashboard.onrender.com and http://localhost:5173, GET/OPTIONS only, no credentials, and exposes Retry-After. It is merged to main but is not active on the live Render API until a manual deploy.
- API PR #86 adds exact numeric CoinLore provider-ID search through /price/?ids=... while preserving text search and ambiguous ticker matches. It is merged to main.
- The static website's compact Top 10 Futures overview is not a Top 10,000 directory. Global Coin Search is the path for the wider CoinLore asset catalogue.
- The API service's currently deployed Render commit is older than main; do not claim these API changes are live until a manual deployment reaches live and browser-origin smoke tests pass.

## Website modification boundary

The current Crypto Live Data Network website is developed from this repository, `subediujwal/crypto-live-data-network`. All changes to the current website must be made here through tracked files and normal Git workflows.

- **Do not modify the old website/project `subediujwal/New-research` at all.** Do not use its website UI, admin/editor interface, hosting dashboard, runtime filesystem, or repository to change code, configuration, content, or data.
- The current website may be inspected read-only for diagnosis and post-release smoke tests. Never edit its deployed instance directly; make changes in this repository and deploy only through the authorized process.
- Do not inspect, edit, deploy, or otherwise work in `subediujwal/New-research` unless the owner explicitly reverses this restriction.
- If a requested change appears to require modifying the old website, stop and document the blocker in this repository rather than making that change.


## Owner-authenticated scanner jobs (SQLite; persistent disk required for durability)

The scanner also exposes a queued job interface for long-running research:
- `POST /api/v1/scanner/scan` — queues one scan and returns HTTP 202 with a `scan_id`.
- `GET /api/v1/scanner/latest` — reads the latest job status.
- `GET /api/v1/scanner/scans/{scan_id}` — reads one job's status.
- `GET /api/v1/scanner/scans/{scan_id}/result` — retrieves the full report after completion (HTTP 409 while running).
- `GET /api/v1/scanner/backtest/{symbol}?interval=1h&limit=500` — private, bounded long-only Spot walk-forward baseline with exact BTC candle alignment, fees, slippage, ATR stops and chronological out-of-sample folds.

These routes require an authenticated owner session when `APP_ACCESS_MODE=public`, or legacy site-wide Basic authentication when `APP_ACCESS_MODE=private`. Job creation additionally requires provider-use clearance and the relevant Binance access switches; all provider-use flags remain disabled by default. Supply an `Idempotency-Key` header to make retries return the original job. A second distinct active job is rejected with HTTP 409.

The worker uses a local SQLite file selected by `SCAN_JOB_DB_PATH` (default `data/scan_jobs.sqlite3`). **Production persistence is not ready until this path is configured on an authorized persistent disk.** Render's default filesystem is ephemeral. The worker is single-process/single-instance only. Completed deep-analysis candidates are checkpointed and restored after a restart only if the SQLite file survives that restart (for example, on an owner-authorized persistent volume); on Render's default ephemeral filesystem, job history can be lost. Unfinished candidates are retried and final fresh-trade verification runs again. The worker remains single-process/single-instance. See [durable scan-job design and operational limits](docs/SCAN_JOB_MODEL.md).


## Whole-market scanner development status — 2026-12-26

The scanner work is an engineering release candidate, not a completed or production-enabled whole-market scan. Exact-head PR #155 CI passed 441 backend tests and 28 frontend tests; no live market scan has been performed.

- The Binance-native scanner discovers eligible Spot USDT pairs directly from exchangeInfo and 24h tickers, without relying on CoinLore identity matches, and supports completed 15m, 1h, 4h and 1d candles.
- BTC-relative-strength calculations use exact matching completed-candle close timestamps and reject incomplete or misaligned samples.
- The directional research ranking uses configurable factor weights: trend 20, momentum 15, BTC relative strength 20, volume 15, market structure 15, volatility 10 and data quality 5. These are heuristic ranking points, not probabilities.
- Each job can analyze up to 1,000 discovered pairs in sequential 500-pair batches with two workers. If the eligible universe exceeds 1,000, the job reports partial coverage; multi-job aggregation is not implemented. The actual live eligible-pair count has not been measured.
- A responsive scanner dashboard is integrated with the private job API and offers per-candidate baseline backtests. The fixed-rule long-only Spot backtest uses the seven-factor gates, fees, slippage, ATR stops, conservative stop-first same-candle handling and expanding-window out-of-sample folds. It is experimental, not evidence of profitability; historical universe/survivorship control remains outstanding.
- Provider access flags remain disabled pending confirmation of the intended private/public exposure and written-use/redistribution permission. No live market-wide scan is claimed.
- SQLite job state on Render Free's ephemeral filesystem is not durable across service restarts.

Do not interpret global catalogue discovery, ticker liquidity screening, or shortlist analysis as full-market candle coverage. Consult `docs/SCAN_COVERAGE_CONTRACT.md` and `docs/PRODUCTION_SCANNER_VERIFICATION.md` for measured coverage and release gates.
