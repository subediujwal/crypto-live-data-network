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

The Render API service `crypto-live-data-network-api` is configured for `subediujwal/crypto-live-data-network` branch `main`, with automatic deploy disabled. Its latest live deploy is commit `b59541ace443f72e92504773c18f96427c7bc421`; GitHub main has advanced substantially. The service is on the free plan. This establishes that the API service is behind its own repository, but does **not** establish that the currently deployed static dashboard depends on this API. The static dashboard's source and data flow are described in F-02. Treat this as an unverified/possibly legacy integration until an explicit frontend-to-API dependency is established. Do not deploy it merely to synchronize commits.

Render logs contain repeated successful `GET /api/v1/health` responses (HTTP 200) at 2026-12-24 22:08 UTC. This proves only that the API process health route responded at that time, not that its market-data providers or all routes were healthy.

### F-02 — Separate website repository and Render static site are intentional

The Render static site `new-research-market-dashboard` is connected to `https://github.com/subediujwal/New-research`, branch `website`. Inspection of that repository's README, `src/App.tsx`, `render.yaml`, and Render deploy history confirms this is a separate React + TypeScript Binance USDⓈ-M Futures market-intelligence dashboard, not an accidental source mismatch. Its frontend calls Binance's public Futures REST API directly at `https://fapi.binance.com/fapi/v1` for exchange metadata, 24-hour tickers, premium-index/funding context, and 1h/4h candles; it does not currently call the Crypto Live Data API service. Render's latest static deploy is live at commit `6c5b9a6ea078222364de2eab1d83816f6f79ce21`.

**Correction:** The earlier wording that treated this separate static-site repository as a likely mismatch is withdrawn. Do not repoint or merge the two repositories without a concrete integration requirement and explicit review. Next verification should focus on the deployed dashboard's real Binance responses, source freshness, rate-limit/error states, and signal methodology.

### F-03 — Forced hourly research regeneration is protected in main

The initial audit found that `GET /api/v1/research/hourly/{report_name}?force=true` could trigger provider regeneration in public mode. This is resolved in main commit `4f680236b7ba7463177fd88c4384b9f923444158`: forced regeneration requires `APP_ACCESS_MODE=private`, so the existing outer HTTP Basic middleware authenticates the visitor first. Public mode returns HTTP 403 before provider work. Ordinary latest/history reads remain available under the selected access mode, and the five-minute process-local cooldown remains as a second safeguard. Regression tests cover authenticated private access, public denial and cooldown behaviour. See `docs/research/HOURLY_FORCE_REFRESH_ACCESS_AUDIT.md`.

### F-04 — Private aggregate request-budget diagnostics are implemented

Main commit `2c6e327669f27d53cd5746bd91542058ae38e1d8` added aggregate process-local request-budget counters, reset semantics and the private-only `GET /api/v1/ops/request-budgets` endpoint. The route is hidden in public mode and protected by the existing HTTP Basic middleware in private mode. It exposes current-window counts and cumulative allowed/rejected totals without client-IP, forwarded-header or symbol-level visitor data. This is not distributed/per-user quota enforcement, durable metrics, or a replacement for structured logs.

### F-05 — Provider licensing/access gates apply to the separate Crypto Live Data API

Render currently has a public IP allowlist (`0.0.0.0/0`) and the API middleware defaults to public. The provider audit records CoinPaprika Free as personal-use only and unresolved for unrestricted public redistribution. This is a release gate for the Crypto Live Data API service; it is not evidence that the separate New Research static dashboard uses CoinPaprika. Before exposing the Crypto Live Data API publicly, select private access, obtain written provider clarification, or replace the provider with a source whose terms fit the intended distribution.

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

- The Render static website could not be opened through the web inspection channel. GitHub source, Render metadata/deploy history and CI were used instead.
- The deployed New Research workflow run `51639194437` passed the homepage HTTP smoke check, but its Binance Futures probe returned HTTP 451 from the GitHub Actions runner. A separate read-only web fetch retrieved Binance BTCUSDT ticker data and server time. Provider access is therefore egress-dependent; neither result proves access from the user's Nepal device/network. Never bypass regional restrictions.
- Render API logs show health HTTP 200, but no direct authenticated/unauthenticated end-to-end API route tests were run against production.
- No claim is made that the live user's browser, deployed coin profiles, charts, or scheduled publishing have been verified end-to-end.
- Latest main head at follow-up: `c9efbee7164a30816e4ef5ef78b4664c977ed5ed`; exact-head CI run `51678160592` passed. The backend suite reported 212 passed / 1 existing warning; frontend syntax passed and 22 frontend market-data regressions passed.

## Next execution order

1. Continue bounded analyst API integration using the pure five-timeframe contract, preserving separate candle-coverage and latest-trade freshness fields.
2. Implement durable historical storage only if a genuinely free, reliable option is available; document sleep/restart and retention limits before relying on it.
3. Add the accessible tabular OHLCV alternative and keyboard-operable chart exploration.
4. Implement a visible selected-coin analyst summary in the primary search-to-chart workflow.
5. Design and verify recurring research publication and report delivery; the Crypto Live Data API workflow remains manual unless a free schedule is explicitly enabled and verified.
6. Verify the New Research website's completed-candle calculations, direct-symbol profiles, Audit reports catalogue, stale/error states and actual target-network Binance availability.
7. Verify the deployed Crypto Live Data API routes and market sources after owner-approved deployment.
8. Keep production deployment gated by access model, provider licensing and explicit owner approval.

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


## 2026-12-25 follow-up — security/metrics verified and Render architecture corrected

- Current main includes private-only forced hourly research regeneration and private-only aggregate request-budget diagnostics. See F-03/F-04 and `docs/ACCESS_CONTROL.md`.
- Exact-head main commit `4f680236b7ba7463177fd88c4384b9f923444158`; CI run `51677494187` passed: 212 backend tests / 1 existing warning, frontend JavaScript syntax, and 22 frontend market-data regressions.
- The separate Render static dashboard is intentional and currently live at its own repository commit. The Crypto Live Data API service is a separate, stale deployment whose integration role with the static dashboard is unconfirmed.
- No Render deployment or service configuration was changed.



## Expensive/forced operation audit closure

- Audited all mutation routes and explicit force parameters in `app/main.py`.
- Only POST is the public Top 10,000 refresh action. The adapter prevents duplicate background workers, returns the ready cache, and enforces the longer of its five-minute failed-retry cooldown and provider Retry-After cooldown.
- Status GET is read-only; snapshot GET is cache-only. The frontend refresh button intentionally uses the public POST.
- The only other force parameter is hourly latest research, now private-mode-only after PR #67.
- Existing tests cover the Top 10,000 single-flight, ready-cache, local/provider cooldown and API Retry-After behaviour. No additional code change was needed.
- Detailed report: `docs/research/EXPENSIVE_OPERATION_ACCESS_AUDIT_2026-12-25.md`.
- Main CI `51677612274` passed: 212 backend tests / 1 warning, frontend syntax and 22 frontend regressions.


## 2026-12-25 follow-up — public Top 10,000 refresh audited

- Audited every POST/PUT/PATCH/DELETE route and force parameter in main. The only public POST is the explicit Top 10,000 refresh action.
- Its adapter returns an existing ready cache, coalesces concurrent calls into one background worker, and enforces the longer of its five-minute failed-retry cooldown and provider Retry-After. CoinLore requests are serialized and paced at approximately one request per second.
- Status GET is read-only; snapshot GET is cache-only. Existing tests cover ready-cache short-circuit, in-progress single-flight, failed-retry cooldown, provider Retry-After and API 429 headers. No additional auth gate or duplicate request-budget rule was needed.
- Detailed evidence: `docs/research/EXPENSIVE_OPERATION_ACCESS_AUDIT_2026-12-25.md`.
- Main CI after the audit passed: 212 backend tests / 1 warning, frontend syntax and 22 frontend regressions.
