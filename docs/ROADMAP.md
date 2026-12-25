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
- [x] Evidence-gated conditional BUY/SELL/HOLD research scenarios, with no-opportunity states and no execution capability (research-only; no orders).
- [x] Cross-venue and cross-timeframe comparison with explicit quote-currency and event-time alignment rules in the private analyst API.
- [ ] Historical signal evaluation and a durable archive with verified retention semantics.

## Phase 5 — Frontend
- [x] Responsive market dashboard, global search, menu navigation and mobile/desktop layouts.
- [x] Binance/Coinbase chart and timeframe controls with source-aware labels.
- [x] Top 100 market-cap table with five-page client pagination.
- [x] Retire the Top 10,000 browser directory and dependent Gainers/Losers UI; retain only the optional backend snapshot API.
- [x] Global Coin Search with separate-tab individual asset profiles.
- [x] Per-coin research profile at `/asset/{coin_id}`; selecting a directory asset opens its profile separately.
- [x] Coin profile daily candlestick chart using CoinLore aggregated USD OHLCV, clearly not an exchange-native live feed.
- [x] Research sections retain independent availability, source, timestamps and raw provider responses.
- [ ] Accessible tabular OHLCV alternative for canvas charts and keyboard-operable chart exploration.
- [ ] Selected-coin multi-timeframe analyst/signal summary embedded directly in the individual coin profile hierarchy.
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


## Separate public New Research website

- The separate New Research static site is live at https://new-research-market-dashboard.onrender.com, deployed from the New-research repository's `website` branch.
- It is not wired to the private Crypto Live Data API analyst route. Do not expose the private API or embed HTTP Basic credentials in browser code.
- The website's Binance Futures availability is egress-dependent; target-device/network verification remains open.


## 2026-12-25 — Website completion checklist

The authoritative, step-by-step remaining-work tracker is [docs/WEBSITE_COMPLETION_CHECKLIST.md](WEBSITE_COMPLETION_CHECKLIST.md). Always read it before starting website work, verify each checkbox against current source and CI, then update it and the next-agent handoff after every completed task. Step 1 (global search and conditional signal workspace stabilization) is complete; Step 2 API contract verification is active. The Top 10,000 directory is retired from the frontend; global search and individual profiles remain. The checklist covers source verification, research coverage, conditional signal quality, historical validation, mobile usability, operations, access/licensing and release verification.


## 2026-12-25 — Signal workspace verification

The three-timeframe conditional BUY/SELL/HOLD engine and Market Research & Signals UI are implemented in PR #75. Exact-head CI run 51682404051 passed on 3e12cb93f3b007230d82cf46a8d9f91542781ff4 (backend tests, frontend JavaScript syntax and frontend market-data regressions). Binance Spot attribution and official license links are visible in the signal workspace. The Top 10,000 browser directory is removed while Global Coin Search remains. Production deployment remains blocked by the P0 provider redistribution/access review.


## 2026-12-25 — Server-time-gated Spot signal verification

- PR #78 merged as `114cd6e41735571da47e3386f5bf551af798af03`. The conditional signal route now requires Binance Spot server-time verification before treating 1h/4h/1d candles as completed.
- Binance `/api/v3/time` is cached for five seconds per adapter process; each candle row exposes its completion-time reference and timestamp. If server time is unavailable, local-clock candles remain explicitly labelled and cannot authorize BUY/SELL.
- Exact PR-head CI run `51683629862` passed: 249 backend tests / 1 existing warning, frontend syntax, and 22 frontend regressions.
- Remaining API work includes an aggregate multi-timeframe deadline, explicit malformed/restricted-network rejection tests, and permitted live endpoint verification.


## 2026-12-25 — Aggregate signal candle deadline

- PR #80 merged as `2469cdf6fea76aef9162cbd0cc694ba5f359691c`. Conditional signal candle collection now has a 12-second aggregate deadline covering Binance server time and the three timeframe requests.
- Remaining time is passed to each Binance/Bybit request. Expired timeframe rows are explicit unavailable/deadline-exceeded states; if no timeframe completes, the endpoint returns 503.
- Exact PR-head CI run `51684280392` passed: 251 backend tests / 1 existing warning, frontend syntax and 22 frontend regressions.
- Remaining Step 2 gaps: explicit malformed-source and regional HTTP 451/blocked-provider rejection tests, plus permitted live endpoint verification.


## 2026-12-25 — Restricted-provider handling and malformed-source coverage

- PR #81 merged as `65b5f401f37795a7fdc92dc5962993c528839b8c`. Binance Spot 403/418/429/451 stops further venue requests and never triggers Bybit fallback; signal route returns HOLD with explicit restriction diagnostics. Binance Spot 403/451 use a five-minute default shared cooldown. Futures research stops further section requests after 403/451 and retains unavailable section metadata.
- Futures route preserves HTTP 451 when an adapter-level restriction exception reaches the route. Added malformed Futures JSON/response-shape tests and shared cooldown regression coverage.
- Exact PR-head CI run `51685040168` passed: 261 backend tests / 1 existing warning, frontend syntax, and 22 frontend regressions.
- PR #83 adds an API-level malformed Spot candle/mixed-venue HOLD test but remains open because its GitHub Actions job failed before allocating a runner (runner_id 0, no steps/logs). It has not been merged or counted as passing.
- Remaining: complete/verify PR #83 test when CI runner availability returns, add any remaining malformed/restricted cases, and perform permitted read-only live endpoint verification without bypassing regional restrictions.


## 2026-12-25 — Global Search provider-ID support under verification

- Official CoinLore v2 documentation distinguishes `/search/` (name, symbol, slug and token contract address; up to 20 results) from `/price/?ids=...` (exact IDs, slugs or symbols). Numeric provider IDs should not rely on text search.
- PR #86 adds exact numeric ID lookup via `/price/`, retains text search for names/symbols/slugs, and adds tests for name, ticker, slug, numeric ID, ambiguous ticker and zero-result queries. It is not merged pending exact-head CI.
- GitHub Actions run `51685826741` failed before runner allocation (`runner_id=0`, no steps/logs); no tests executed. Do not count this task complete until a successful CI run.
- The direct CoinLore API endpoint could not be reached from the web retrieval environment; implementation is based on the official provider schema and deterministic fixtures, not a live-response claim.


## 2026-12-25 — Public data licensing blocker

- CoinPaprika's current Free plan is described as personal use only; its pricing page states that showing data to customers or redistributing it requires Enterprise. The API terms also require prominent Powered by CoinPaprika attribution.
- CoinLore API v2 docs say free with attribution, but its published Terms of Use state copying, redistribution or commercial use of content is prohibited without express written consent. Attribution alone is not treated as sufficient permission.
- No paid plan is authorized. Before public exposure, obtain written permission for the exact use case or replace the provider with a source whose licence clearly allows public display. This is a release blocker, not a completed item.
- Sources: https://coinpaprika.com/api/pricing ; https://coinpaprika.com/terms-api ; https://api.coinlore.net/api/v2/docs/ ; https://dev.coinlore.com/terms-of-use.


## Coin Metrics Community alternative (research only)

Coin Metrics Community API is a possible non-commercial source for selected asset/network/reference-rate metrics. Its API documentation describes Community data as free for non-commercial use under a Creative Commons licence, and its public data archive identifies CC BY-NC 4.0. Coverage is metric/asset-specific, rate-limited, and not a drop-in replacement for broad market-cap rankings or live exchange candles. Do not switch providers until the website's non-commercial status and the exact metrics' Community availability are confirmed. References: https://github.com/coinmetrics/product-docs/blob/master/docs/access-our-data/api/README.md ; https://github.com/coinmetrics/data/blob/master/LICENSE.


## GitHub Actions runner allocation check — 2026-12-25

The latest PR #83/#86 attempts were retried; both again completed with `runner_id=0`, empty steps and no logs, so no tests executed. GitHub's public status page currently reports All Systems Operational and Actions Operational, with no current public incident. This does not identify the account/repository-level cause; do not assume a billing or permission cause without evidence. Recheck runner allocation before merging either PR. Source: https://www.githubstatus.com/.


## 2026-12-25 — Global asset discovery and production integration

- API CORS PR #85 merged; strict allowlist supports the production New Research static site and local Vite only. No credentials or write methods.
- API CoinLore numeric provider-ID search PR #86 merged; exact ID identity is validated.
- New-research PR #4 adds Global Coin Search and separate-tab asset profiles; website exact-head CI passed.
- Next critical path: confirm Render workspace, deploy API main manually, verify API/CORS from the static-site origin, then merge PR #4 to trigger static-site deploy.
- No Top 10,000 directory exists on the actual React static website; retain the compact Top 10 Futures overview and keep Research Insights/conditional BUY/SELL/HOLD panels prominent.


## 2026-12-25 — Owner-confirmed project purpose

## Project purpose and non-commercial scope

Owner-confirmed purpose (2026-12-25): this project is non-commercial. It exists to provide ChatGPT with timely, source-attributed cryptocurrency market data so that analysis and research can use fresher evidence and avoid unsupported assumptions. It is not intended to sell data, provide a paid customer feed, execute trades, or operate as a commercial data-redistribution service. The owner has not authorized subscriptions or spending; use genuinely free sources and disclose limits.

This purpose does not make every provider's terms automatically permissive. Distinguish private/internal AI research use from data displayed or redistributed to the public. Confirm the intended exposure and each source's licence before enabling or claiming public redistribution rights. Treat exchange-origin data, aggregator-derived rankings, reference rates, and analytics as separate source classes with independent attribution, freshness, and licensing rules.

Next data-source work must prioritize free, non-commercially permitted feeds that improve ChatGPT research freshness and accuracy. Evaluate each source by exact metric/asset coverage, update cadence, history, API quota, reliability, attribution and licence. Coin Metrics Community is a candidate for selected metrics only, not a wholesale replacement. No paid plan, automatic trading, or production deployment is authorized by this clarification.
