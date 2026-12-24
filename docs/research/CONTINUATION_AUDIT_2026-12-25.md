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

### F-01 — Separate Crypto Live Data API service is behind its source branch; integration role unconfirmed

The Render API service `crypto-live-data-network-api` is configured for `subediujwal/crypto-live-data-network` branch `main`, with automatic deploy disabled. Its latest live deploy is commit `b59541ace443f72e92504773c18f96427c7bc421`; GitHub main has advanced substantially. The service is on the free plan. This establishes that the API service is behind its own repository, but does **not** establish that the currently deployed static dashboard depends on this API. The static dashboard's source and data flow are separately described in F-02. Treat this as an unverified/possibly legacy integration until an explicit frontend-to-API dependency is established. Do not deploy it merely to synchronize commits.

Render logs contain repeated successful `GET /api/v1/health` responses (HTTP 200) at 2026-12-24 22:08 UTC. This proves only that the API process health route responded at that time, not that its market-data providers or all routes were healthy.

### F-02 — Separate website repository and Render static site are intentional

The Render static site `new-research-market-dashboard` is connected to `https://github.com/subediujwal/New-research`, branch `website`. Inspection of that repository's README, `src/App.tsx`, `render.yaml`, and Render deploy history confirms this is a separate React + TypeScript Binance USDⓈ-M Futures market-intelligence dashboard, not an accidental source mismatch. Its frontend calls Binance's public Futures REST API directly at `https://fapi.binance.com/fapi/v1` for exchange metadata, 24-hour tickers, premium index/funding context, and 1h/4h candles; it does not currently call the Crypto Live Data API service. Render's latest static deploy is live at commit `6c5b9a6ea078222364de2eab1d83816f6f79ce21`.

**Correction:** The earlier wording that treated this separate static-site repository as a likely mismatch is withdrawn. Do not repoint or merge the two repositories without a concrete integration requirement and explicit review. Next verification should focus on the deployed dashboard's real Binance responses, source freshness, rate-limit/error states, and signal methodology.

### F-03 — Forced hourly research regeneration lacked a public-mode guard at audit time

At the inspected main commit, `GET /api/v1/research/hourly/{report_name}?force=true` could trigger a provider refresh in public mode, with only a five-minute process-local cooldown. The follow-up branch `feat/request-budget-metrics-force-guard` now contains a private-mode-only guard and regression tests for public denial, authenticated private access, and cooldown behaviour. This fix remains pending exact-head CI and merge; do not mark it complete until verified on the final branch head and merged to main.

### F-04 — Operational metrics implementation is in progress

At the inspected main commit, the request-budget middleware had no aggregate counters or metrics route. The follow-up branch `feat/request-budget-metrics-force-guard` adds shared aggregate counters, a private-only `GET /api/v1/operations/request-budget` endpoint, process-local reset semantics and tests. This is pending exact-head CI and merge. General structured request logs and durable/distributed metrics remain outstanding.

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


## 2026-12-25 — Render website architecture correction

- Corrected F-01/F-02 after inspecting `subediujwal/New-research` branch `website`, its README, `src/App.tsx`, `render.yaml`, and Render static deploy history.
- The `new-research-market-dashboard` static site is an intentional, separate React + TypeScript Binance USDⓈ-M Futures dashboard. It calls Binance public Futures REST endpoints directly; it does not currently call `crypto-live-data-network-api`.
- Latest static site deploy is live at `6c5b9a6ea078222364de2eab1d83816f6f79ce21`. The previous suggestion that the separate repository was a source mismatch is withdrawn.
- The `crypto-live-data-network-api` service is behind its own GitHub `main` branch, but its integration role with the static dashboard is unconfirmed. Do not repoint services or deploy until the intended integration is established.
