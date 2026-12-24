# Continuation Audit — 2026-12-25

## Scope and method

Read-only inspection of the current GitHub repository, roadmap, project step record, next-agent handoff, source/provider review, access-control implementation, request-budget middleware, CI workflow state, and linked Render services. No application code, Render settings, environment variables, secrets, schedules, paid resources, or production deployments were changed during this audit.

## Repository state

- Repository: `subediujwal/crypto-live-data-network` (private).
- Default branch: `main`.
- Inspected main head: `be2d66a033477fec8efa1dcd664788627fcc1bb8` (documentation record after the request-budget implementation).
- Latest verified completed main CI before this head: run `51676188223`, commit `a63da10131946aa80dc4ed5e12a7550db1df1429`; 205 backend tests passed (one pre-existing warning), frontend JavaScript syntax passed, and 22 frontend market-data tests passed.
- CI for inspected head `be2d66a...` was still in progress at audit time (run `51676380146`). Two additional queued main-branch runs were also visible. Do not claim the current head is CI-green until exact-head run completion is confirmed.
- Existing durable documentation and research reports are present under `docs/` and `docs/research/`.

## Implemented capabilities found in source and roadmap

- FastAPI backend with bundled responsive web frontend.
- Binance Spot, Coinbase, Bybit and Kraken read-only market adapters.
- CoinPaprika Top 100 with labelled CoinLore fallback; CoinLore global catalogue/search and Top 10,000 directory.
- Per-coin research profiles and daily aggregated USD OHLCV candlestick charts; profile links open separately from the directory.
- Technical indicators, multi-timeframe analysis, Binance Futures read-only research, hourly research endpoint and source/receipt provenance.
- Caching, provider Retry-After handling, failed-refresh cooldowns, read-only Top 10,000 status, cache-only cold snapshot GET, and process-local shared request budgets.
- Configurable public/private HTTP Basic access middleware.

These are repository capabilities, not proof that all are present in the currently deployed release.

## Findings requiring action

### F-01 — Render API is behind GitHub main

The Render API service `crypto-live-data-network-api` is configured for `main`, with automatic deploy disabled. Its latest live deploy is commit `b59541ace443f72e92504773c18f96427c7bc421` (research-first dashboard release), while GitHub main has advanced substantially. The service is configured on the free plan. Current production code therefore does not include the latest merged work. No deployment was triggered.

Render logs contain repeated successful `GET /api/v1/health` responses (HTTP 200) at 2026-12-24 22:08 UTC. This proves only that the process health route responded at that time, not that market-data providers, all API routes, or frontend workflows were healthy.

### F-02 — Render static-site source mismatch

The Render static site `new-research-market-dashboard` is connected to `https://github.com/subediujwal/New-research`, branch `website`, while the API service is connected to `subediujwal/crypto-live-data-network`, branch `main`. The project repository itself packages its frontend in `app/web` and serves it from the FastAPI service. The separate static-site connection may be intentional, but it is not currently a verified deployment of this repository's frontend. Investigate before changing service configuration.

### F-03 — Forced hourly research regeneration is not protected in public mode

The current `GET /api/v1/research/hourly/{report_name}?force=true` route in `app/main.py` performs a forced provider refresh subject to a five-minute process-local cooldown. `APP_ACCESS_MODE` defaults to `public`, and the route itself does not require private-mode access. The global request-budget middleware does not include this force operation. This leaves an expensive refresh trigger available to unauthenticated public visitors. Protect the force operation behind the existing private-mode authentication gate (or an explicitly designed secure admin mechanism), while preserving ordinary cached reads and documented public-mode behaviour. Add regression tests before merging.

### F-04 — Operational metrics remain incomplete

The roadmap still lists request-level metrics and structured operational logs as unfinished. The current `app/request_budget.py` implements shared process-local sliding-window budgets and 429 headers, but the inspected `app/main.py` does not expose the private-only `/api/v1/operations/request-budget` metrics route described in an unmerged proposal. Do not mark metrics complete until implemented, access-controlled, tested and documented.

### F-05 — Deployment access and provider licensing are release gates

Render currently has a public IP allowlist (`0.0.0.0/0`) and no verified private-mode configuration. The app middleware defaults to public. The provider audit records CoinPaprika Free as personal-use only and unresolved for unrestricted public redistribution. The owner has said the project is for personal research; this does not itself make a publicly reachable service compliant. Before release, choose private access and verify it, obtain written provider clarification, or replace the provider with a source whose terms fit the intended distribution.

## Roadmap gaps still open

- Integrate the five-timeframe analyst contract into a bounded, access-controlled API with independent candle coverage and recent-trade freshness.
- Evidence-gated research scenarios and no-opportunity states; no execution capability.
- Cross-venue/timeframe comparison with explicit quote-currency and time-alignment rules.
- Durable storage and historical market-data retention.
- Accessible tabular OHLCV and keyboard-operable chart exploration.
- Selected-coin analyst/signal summary in the primary search-to-chart workflow.
- Verified recurring hourly publication. The current hourly-research workflow is manual `workflow_dispatch` only; scheduled publication is not enabled.
- Supported public/private report-delivery path and API usage examples.
- Verify deployed Top 100/Top 10,000, pagination, new-tab navigation and candlestick charts on desktop and iPhone/Safari.
- Production release delta and service verification after owner-approved deployment.
- WebSocket streaming, validated order-book depth, and broader continuous quality monitoring.

## Verification limits

- External website fetches through the web inspection channel were inaccessible during this audit.
- Render service metadata and deploy history were available; recent Render application logs show health HTTP 200, but no direct authenticated/unauthenticated end-to-end API route tests were run against production.
- No claim is made that live market feeds, coin profile navigation, candlestick rendering, scheduled publishing, or the separate static site were verified live.
- Exact-head CI for `be2d66a...` remained in progress when inspected.

## Next execution order

1. Wait for and record exact-head CI for `be2d66a...`; resolve any failure before further code changes.
2. Protect forced hourly research regeneration; add public-mode denial and private-mode authenticated regression tests. Keep normal cached GET behaviour.
3. Add and verify a minimal private-only operational request-budget metrics endpoint, or explicitly defer it in the roadmap if it is not safe/valuable on the free single-process service.
4. Audit all other forced/expensive POST operations and ensure they cannot be triggered anonymously without appropriate cooldown/budget.
5. Reconcile the Render static-site repository/branch with the intended application architecture without changing production settings until the target is proven.
6. Re-verify all live routes and market sources; then update the roadmap and publish the next audit report.
7. Keep production deployment blocked until the owner selects the access model, provider licensing is resolved, and explicit deployment approval is obtained.

## Safety and cost

No money was spent. No paid resource, database, subscription, API credential, exchange secret, automated trading/order capability, Render environment variable, service configuration, schedule, or production deployment was created or changed.



## Follow-up — forced hourly refresh access guard

- Based on the F-03 finding, branch `feat/hourly-force-private-guard` now denies `force=true` in public mode and relies on existing Basic auth in private mode. The five-minute cooldown remains.
- Verified the dashboard refresh button does not send `force=true`, so normal public latest/history refresh remains unchanged.
- Added public-denial and authenticated private-mode force regression tests. Exact-head CI is pending; merge only after it passes.



## F-03 closure — forced hourly refresh access guard merged

- PR #67 merged to main as `4f680236b7ba7463177fd88c4384b9f923444158`.
- Exact-head CI run `51677397278` passed: 212 backend tests / 1 warning, frontend syntax and 22 frontend regressions.
- Forced hourly latest regeneration now requires private-mode Basic authentication; five-minute cooldown remains.
- The frontend refresh button does not send `force=true`, so normal refresh is unchanged.
- Detailed audit: `docs/research/HOURLY_FORCE_REFRESH_ACCESS_AUDIT.md`.
