# Development Roadmap

This roadmap describes the current GitHub `main` implementation, not the older production deployment. A checked item means the capability exists in the repository; it does not imply that the current Render deployment has it.

## Phase 1 — Engineering foundation
- [x] FastAPI application, packaged responsive frontend, documented local development, OpenAPI and health endpoints.
- [x] GitHub Actions CI for backend tests, frontend syntax and frontend market-data regressions.
- [x] Source-aware architecture, data contracts, provider audit, project record and next-agent handoff.
- [x] Foundation-first engineering workflow: inspect foundations before changes; build missing foundations before features; audit and test after each task.

## Phase 2 — Market-data infrastructure
- [x] Binance Spot ticker, OHLCV candles, rolling 24-hour statistics and latest public trade with event-time freshness checks.
- [x] Coinbase OHLCV candles and latest public trade with event-time freshness checks.
- [x] Bybit and Kraken read-only market adapters; Bybit candle route.
- [x] CoinPaprika Top 100 market-cap rankings with labelled CoinLore fallback.
- [x] CoinLore global asset catalogue/search and Top 10,000 market-cap directory.
- [x] Numeric, rank and timestamp normalization; explicit null/missing-field handling; provider and receipt-time provenance.
- [x] Top 10,000 page-level timestamp provenance and partial-refresh visibility.
- [ ] Exchange WebSocket streaming with reconnect, sequence/gap handling and event-time verification.
- [ ] Broader validated order-book depth snapshots and cross-venue normalization.

## Phase 3 — Backend and operations
- [x] Versioned price, candle, health, data-quality, analysis, coin-directory, coin-research and AI-research endpoints.
- [x] Input validation, upstream error mapping, retry-after metadata and provider-aware caching/cooldowns.
- [x] In-process background refresh for the large CoinLore directory, with single-flight behaviour and a 5-minute failed-retry cooldown that honours longer provider Retry-After values.
- [x] Make Top 10,000 status reads side-effect free and keep cold-cache snapshot GETs cache-only; initiate refresh through an explicit POST action.
- [x] Forced hourly research regeneration is limited to once per report name every five minutes; normal cached reads remain available during cooldown.
- [ ] Durable application database and historical market-data retention. No database is currently configured.
- [x] Private-only process-local request-budget metrics expose current-window usage and cumulative allowed/rejected counts.
- [ ] Structured operational logs and durable metrics.
- [x] Configurable fail-closed HTTP Basic access middleware supports public/private modes; private mode protects the dashboard, static assets and API except process health.
- [ ] Owner configures the Render access mode and private credentials, or explicitly confirms public access. Current Render environment remains unconfigured/public.
- [x] Shared process-local request budgets for selected expensive research routes; they avoid unverified client-IP headers and return HTTP 429/Retry-After.
- [ ] Durable/global provider quotas, per-client limits after trusted proxy verification, and operational request metrics.

## Phase 4 — Analysis and research
- [x] SMA, EMA, RSI, MACD, Bollinger Bands, ATR, VWAP and deterministic analysis methodology.
- [x] Support/resistance, momentum, realized volatility, breakout and market-structure fields in the Binance analysis response.
- [x] Independent 1h, 4h and 1d multi-timeframe analysis with partial-failure reporting.
- [x] 15-second process-local caches for single-timeframe, multi-timeframe and research-summary candle analysis; latest trade observations are fetched fresh on every multi-timeframe/research-summary request.
- [x] On-demand AI-friendly research summary with candle-window and recent-trade provenance.
- [x] Read-only Binance Futures research snapshot.
- [x] Pure five-timeframe analyst report contract (15m, 1h, 4h, 6h, 1d) with quote-safe reference selection, event-time alignment, duplicate-timeframe rejection and bounded non-probabilistic evidence scoring.
- [x] Integrate the analyst contract into a bounded, private-mode-only API route with independently reported candle coverage and recent-trade freshness (merged in PR #73; public website integration and deployment remain gated).
- [x] Evidence-gated bullish/bearish conditional research scenarios, with no-opportunity states and no execution capability (API contract and UI integrated; private-mode access gate remains).
- [ ] Cross-venue and cross-timeframe comparison with explicit quote-currency and time-alignment rules.
- [ ] Historical signal evaluation and a durable archive with verified retention semantics.

## Phase 5 — Frontend
- [x] Responsive market dashboard, global search, menu navigation and mobile/desktop layouts.
- [x] Binance/Coinbase chart and timeframe controls with source-aware labels.
- [x] Top 100 market-cap table with five-page client pagination.
- [x] Top 10,000 market-cap snapshot API and cache remain available for optional research jobs; its redundant website directory, 100-page refresh UI and derived mover pages were removed. Global Coin Search is the primary asset discovery path.
- [x] Per-coin research profile at `/asset/{coin_id}`; selecting a directory asset opens its profile separately.
- [x] Coin profile daily candlestick chart using CoinLore aggregated USD OHLCV, clearly not an exchange-native live feed.
- [x] Research sections retain independent availability, source, timestamps and raw provider responses.
- [ ] Accessible tabular OHLCV alternative for canvas charts and keyboard-operable chart exploration.
- [x] Selected-symbol five-timeframe analyst workspace with conditional bullish/BUY and bearish/SELL scenarios, activation, invalidation and targets; the API remains private-mode-only and intentionally withholds results while the hosted service is in public mode.
- [ ] Deeper, explicitly aligned exchange comparison views.

## Phase 6 — AI and scheduled research
- [x] Versioned JSON research summary and browser-readable assistant market snapshot.
- [x] Manual research archive publisher that writes latest and bounded history JSON files.
- [ ] Enable and verify a recurring hourly publication schedule. The current `.github/workflows/hourly-research.yml` is manual `workflow_dispatch` only.
- [ ] Provide a supported public/private report-delivery path. The GitHub repository is private, so anonymous raw-file access is unavailable.
- [ ] Publish documented API usage examples for ChatGPT, Claude and other clients.

## Phase 7 — Release and production verification
- [x] Existing Render Free web service configured for the repository's `main` branch with automatic deployment disabled.
- [ ] Resolve whether the hosted site/API must be private or public and apply an owner-approved access model.
- [ ] Resolve provider licence fit for the selected access model; personal research intent alone does not settle public redistribution rights.
- [ ] Obtain explicit owner approval before production deployment.
- [ ] Deploy an audited release and verify health, API routes, assets, market-data endpoints, coin profiles and charts on desktop and iPhone/Safari.
- [ ] Verify the deployed commit and record the release delta from the current production commit.

## Phase 8 — Continuous quality
- [ ] Monitor source quality, provider limits, stale/partial states and service reliability.
- [ ] Evaluate genuinely free persistence and scheduling options, including quotas, sleep behaviour and data loss.
- [ ] Expand coverage only after source semantics, tests and failure modes are verified.

## Market-directory release checks
- [x] Top 100: CoinPaprika primary, labelled CoinLore fallback, source/receipt timestamps, missing-field normalization and visible provider attribution.
- [x] Top 10,000: CoinLore paginated snapshot, per-page provenance, progress/partial state and explicit incomplete-snapshot handling.
- [ ] Verify the currently deployed API returns valid Top 100 and Top 10,000 results.
- [ ] Verify the deployed directory pagination, selected-coin new-tab navigation and candlestick chart visually on mobile and desktop.

## Known release gates
- GitHub `main` is newer than the currently verified Render production build; production deployment has not been authorized.
- Render's current IP allowlist is `0.0.0.0/0`; the hosted site/API is reachable publicly even though the GitHub repository is private.
- CoinPaprika Free is documented for personal use and public redistribution/licensing is not resolved for an unrestricted hosted site. Do not expose this source publicly as licensed until the access model or provider permission is resolved.
- The old open PRs #2, #3 and #4 are based on stale/diverged branches. Review and port only still-needed changes; do not merge them wholesale.


## 2026-12-25 — Research-first market workspace

- Removed the Top 10,000 ranked directory, Top Gainers and Top Losers pages from the website navigation and frontend. The large CoinLore snapshot endpoint and backend cache are retained but no longer requested by the browser.
- Kept Global Coin Search (GET /api/v1/coins) and per-asset research profiles (/asset/{coin_id}), so visitors can search the global catalogue and open available asset details without preloading 10,000 rankings.
- Replaced the redundant directory/mover pages with a five-timeframe Market Research & BUY/SELL Scenarios workspace using the existing analyst contract.
- UI displays conditional bullish/BUY and bearish/SELL scenarios, reference entry range, trigger, invalidation, targets, risk/reward, non-probabilistic evidence score, 15m/1h/4h/6h/1d evidence, venue observations and data-quality reasons.
- The analyst API remains private-mode-only. The UI explicitly displays the access restriction and withholds scenarios in public mode. Do not weaken API access control or expose credentials in browser code to make the panel appear live.
- All research is read-only. is_trading_signal=false and execution_enabled=false; no orders or automated execution are introduced.
