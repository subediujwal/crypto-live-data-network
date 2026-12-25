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

The Render static site `new-research-market-dashboard` is connected to `https://github.com/subediujwal/New-research`, branch `website`. Inspection of that repository's README, `src/App.tsx`, `render.yaml`, and Render deploy history confirms this is a separate React + TypeScript Binance USDⓈ-M Futures market-intelligence dashboard, not an accidental source mismatch. Its frontend calls Binance's public Futures REST API directly at `https://fapi.binance.com/fapi/v1` for exchange metadata, 24-hour tickers, premium-index/funding context, and 1h/4h candles; it does not currently call the Crypto Live Data API service. The feature release from PR #1 is live at commit `222706b062007a25b8e2f7d8e933aca6175bf2c0`; the latest documentation/catalogue-smoke follow-up deploy is live at commit `a7b17e5fd82be40707ac9c63eb519a3b4dab15df` (Render deploy `dep-dcmps6eq1p3s73b55ot0`).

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

- The live New Research static site is verified through Render deploy metadata and GitHub production smoke tests; the web inspection channel could not open the onrender.com page itself.
- New Research PR #1 merged to production branch `website`. Feature deploy commit `222706b062007a25b8e2f7d8e933aca6175bf2c0` is live; documentation/report-catalogue follow-up commit `a7b17e5fd82be40707ac9c63eb519a3b4dab15df` is the latest live deploy. GitHub run `51679316860` passed npm tests, production build, homepage smoke and validation of the four-report manifest.
- The production Binance Futures probe returned HTTP 451 from the GitHub Actions runner. A separate read-only web fetch retrieved Binance BTCUSDT ticker data and server time. Provider access is egress-dependent; neither result proves access from the user's Nepal device/network. Never bypass regional restrictions.
- Crypto Live Data API analyst PR #73 and provenance follow-up PR #74 are merged. Main head `45004ccfdf736ef5076b2f6d09f07d57a0282e13`; exact-head CI run `51680172675` passed 227 backend tests / 1 existing warning, frontend syntax and 22 frontend market-data regressions.
- The analyst API remains private-mode-only and is not deployed to Render; the API service has auto-deploy disabled. No production API route test has been run against the live service.
- No claim is made that the user's browser, deployed coin profiles, charts, or scheduled publishing have been verified end-to-end.

## Next execution order

1. Research durable historical storage options that are genuinely free; compare persistence, sleep/restart, quotas, expiry and data-loss semantics before implementing anything.
2. Add an accessible tabular OHLCV alternative and keyboard-operable chart exploration to the intended frontend.
3. Design the selected-coin analyst summary in the primary search-to-chart workflow. The current analyst API is private-only; do not put Basic-auth credentials in browser code or connect it to the public New Research site without a safe authenticated boundary.
4. Improve cross-venue comparisons only where quote currency and event-time alignment are explicit; keep candle source, receipt time and cache age visible.
5. Decide whether to enable recurring research publication. The existing workflow is manual; schedule only after proving a free, reliable design and documenting quotas/retention.
6. Verify the New Research website from the actual target device/network, including iPhone/Safari, direct symbol profiles and all four audit links. If Binance returns 451, do not bypass it; select a compliant source available in the target region.
7. Verify Crypto Live Data API routes and market sources only after an owner-approved deployment; Render auto-deploy remains disabled.
8. Keep the Crypto API access model and CoinPaprika licensing as release gates; do not spend money or add paid infrastructure.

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


## 2026-12-25 follow-up — live website and analyst API milestones

- The separate New Research static site is now live at https://new-research-market-dashboard.onrender.com. PR #1 merged to branch `website`; Render feature deploy `dep-dcmprdnb9u1s73d4qd1g` is live, followed by docs/catalogue deploy `dep-dcmps6eq1p3s73b55ot0`. Production workflow `51679316860` verified the homepage and four-report manifest.
- The website includes source-aware Research insights, completed 1h/4h candle handling, direct symbol profiles and a read-only Audit reports catalogue. It remains a separate frontend and does not call the Crypto Live Data API.
- Crypto Live Data API PR #73 merged the private five-timeframe analyst route; PR #74 added per-timeframe source URL, latest completed candle close time, receipt time, cache age and explicit provenance coverage, and avoids Coinbase USD calls for non-USD pairs.
- Main head `45004ccfdf736ef5076b2f6d09f07d57a0282e13`; CI run `51680172675` passed 227 backend tests / 1 existing warning, frontend syntax and 22 frontend regressions.
- The analyst route remains private-mode-only with HTTP Basic and a shared 3-per-60-second budget. It has not been deployed; Render API auto-deploy is disabled.
- Binance Futures availability remains unverified from the user's own network; GitHub runner HTTP 451 and a successful separate web fetch show egress-dependent access.


## 2026-12-25 follow-up — website stabilization and research-route audit

### Step 1 — Global search and conditional signal workspace stabilization

- PR #75 merged to main as `0e824bc1812378bb3fa7cc7d148483065f5a7151`.
- Exact PR-head workflow run `51682692783` completed successfully (frontend JavaScript syntax, backend tests and frontend market-data regressions).
- Source audit: 89 unique DOM IDs; global search suggestions and Enter fallback, pagination, retry/error handling and separate-tab coin profiles are present. Top 10,000 and Gainers/Losers UI and fetch paths are absent. Top 100 remains.
- The old feature branch is historical; continue from main and the first unchecked item in `docs/WEBSITE_COMPLETION_CHECKLIST.md`.

### Step 2 — Signal and Futures API contract audit

- Public signal endpoint uses a shared process-local budget of 6 requests per 60 seconds. Its multi-timeframe candle bundle cache is 15 seconds; recent Binance trade data is fetched on each request. Binance and Bybit adapters use bounded per-request timeouts; no aggregate three-timeframe deadline is implemented.
- Directional signal requires all 1h/4h/1d candles to be Binance Spot, exact-symbol matched, completed-only, sufficiently sampled, timestamped and within freshness bounds, plus a fresh same-pair Binance trade with consistent event/receipt times. Mixed-venue Bybit fallback cannot create a directional scenario. BUY/SELL remain conditional research; score is not probability/win rate and execution is disabled.
- Existing tests cover bullish/bearish eligibility, missing timeframe, stale trade/candles, mixed venue, unsupported quote, inconsistent timestamps, insufficient momentum/structure and invalid scenario levels.
- Futures endpoint has a shared 12/60-second budget. Adapter cache is 60 seconds per symbol/interval/limit with same-key refresh serialization. Each upstream call has an 8-second timeout and shared cooldown for 418/429/5xx. Nine independent sections preserve source URL, source timestamp, receipt time, freshness and explicit unavailable states. Closed candles are checked against Binance server time or mark-price server time; candles are withheld if neither is available.
- Defect found: Futures `_section` previously recorded `received_at` before the network request, understating source-to-receipt latency. Fixed by capturing receipt after a successful response and separately recording error receipt time on failure.
- PR #77 merged as `a6ad9a0fa81254d55eb837ddc4e902c2ea29f8a8`. Exact PR-head CI run `51683051986` passed: 243 backend tests / 1 existing warning, frontend JavaScript syntax, 22 frontend regressions. New delayed-response regression verifies receipt timestamp ordering; request-budget contract test now explicitly includes the signal route.

### Remaining findings / release constraints

- Binance Spot kline `is_closed` currently uses local receipt clock; the Spot signal path does not fetch Binance server time. This is an open timestamp-integrity improvement.
- No aggregate request deadline covers all three multi-timeframe calls; each underlying request is bounded individually.
- Explicit malformed-source and regional HTTP 451/blocked-provider regression coverage and permitted live endpoint verification remain open.
- The deployed API and browser have not been redeployed or verified end-to-end. Production deployment is not authorized; Render auto-deploy remains disabled.
- No money, paid service, secret, exchange credential, account endpoint, order capability, Render configuration or production deployment was changed.


## 2026-12-25 follow-up — Spot candle completion now server-time verified

- PR #78 merged to main as `114cd6e41735571da47e3386f5bf551af798af03`.
- Added `BinanceSpotAdapter.get_server_time_ms()`, which calls `/api/v3/time` and caches the server timestamp for five seconds per process. `get_klines` can classify candle completion against that server-time reference and returns `completion_time_reference` plus `completion_time_timestamp`.
- The conditional signal route obtains one server-time reference for all three Spot timeframes. The report builder requires `exchange_server_time` on every timeframe; if the time endpoint fails, the local-clock reference is preserved for diagnostics but the signal remains HOLD/no opportunity.
- Ordinary chart and multi-timeframe research behavior remains backward-compatible with local receipt-time classification unless the server-time option is requested.
- PR #78 exact-head CI run `51683629862` passed: 249 backend tests / 1 existing warning, frontend JavaScript syntax, 22 frontend regressions. Tests cover server-time caching, malformed server-time response, candle classification, one-reference reuse across timeframes, fail-closed server-time errors and HOLD when a local-clock reference is supplied.
- No production deployment, Render setting, provider access bypass, paid resource, secret, exchange credential or trading capability was changed.

### Remaining Step 2 work

- Add an aggregate deadline for the three timeframe fetches; current Binance and Bybit adapters bound each individual HTTP request, but there is no total request deadline.
- Add explicit malformed upstream payload and HTTP 451/restricted-provider regression cases for the signal/Futures routes.
- Perform permitted read-only live endpoint checks and record source/receipt times and regional/provider limitations. Do not bypass regional restrictions; do not deploy without explicit authorization.


## 2026-12-25 follow-up — aggregate signal candle deadline

- PR #80 merged to main as `2469cdf6fea76aef9162cbd0cc694ba5f359691c`.
- Conditional signal candle collection now has one 12-second aggregate deadline covering the Binance server-time request and the 1h/4h/1d candle requests. The remaining budget is passed to each Binance/Bybit request; no new timeframe request is started once expired.
- Late or unstarted intervals are preserved as explicit unavailable rows with `deadline_exceeded=true`. If no timeframe completes, the API returns 503 with per-timeframe errors. Successful partial intervals remain visible but cannot produce a directional signal.
- The fresh Binance recent-trade observation is requested after candle collection and is not included in the 12-second candle-bundle deadline; its own HTTP timeout and event freshness validation still apply.
- Exact PR-head CI run `51684280392` passed: 251 backend tests / 1 existing warning, frontend JavaScript syntax, 22 frontend regressions.
- No production deployment, paid resource, secret, exchange credential, order capability or Render configuration was changed.

### Remaining Step 2 work

- Add explicit malformed upstream payload and HTTP 451/restricted-provider regression cases for signal/Futures routes.
- Perform permitted read-only live endpoint checks and record HTTP status, source/receipt times and regional/provider limitations. Do not bypass regional restrictions; do not deploy without explicit authorization.


## 2026-12-25 follow-up — restricted-provider no-bypass policy

- PR #81 merged as `65b5f401f37795a7fdc92dc5962993c528839b8c`.
- Binance Spot HTTP 403/418/429/451 responses stop further Binance requests and never trigger Bybit fallback. For the conditional signal route, these conditions produce HOLD/no opportunity with `restricted_provider`, upstream status, retry-after and timeframe-level error details. A five-minute default shared cooldown is applied for Spot 403/451.
- Binance Futures adapter applies a shared cooldown for 403/451 and prevents the remaining research sections from issuing more requests after the first restriction. Malformed JSON and invalid response shapes are represented as unavailable sections. The Futures route preserves HTTP 451 when surfaced as an adapter exception.
- Tests cover signal server-time and kline restrictions, no fallback on 403/418/429/451, Futures route 451, malformed Futures JSON/shape, and shared Spot/Futures cooldown behavior. Exact-head CI run `51685040168`: 261 backend tests / 1 existing warning, frontend syntax, 22 frontend regressions.
- PR #83 adds an end-to-end malformed Spot/mixed-venue HOLD regression. Actions attempts `51685195539` and `51685386492` both failed before runner allocation (`runner_id=0`, no steps/logs); this is an infrastructure failure, not a test result. PR #83 remains open and unmerged until exact-head CI can execute successfully.

### Remaining Step 2 items

- Complete PR #83 exact-head CI and merge only after it executes successfully.
- Perform permitted read-only live endpoint checks and record HTTP status, source/receipt times and regional/provider limitations. Never bypass a 403/451 or other regional restriction.


## 2026-12-25 follow-up — Global Search provider-ID coverage

- Official CoinLore v2 API documentation states `/search/` supports names, symbols, slugs and token contract addresses with up to 20 results. `/price/` accepts exact IDs, slugs or symbols and returns identity fields plus optional market data. Source: https://dev.coinlore.com/cryptocurrency-data-api.
- Found a coverage gap: the adapter sent numeric provider-ID queries to `/search/`, although the documented exact-ID route is `/price/?ids=...`. PR #86 changes numeric queries to exact ID lookup and retains text search for names/tickers/slugs/contracts.
- PR #86 tests cover name, symbol, slug, exact numeric provider ID, ambiguous ticker matches and zero-result text/ID queries, plus the public `/api/v1/coins?search=90` route.
- Workflow run `51685826741` failed before runner allocation (`runner_id=0`, empty steps, no logs). This is an infrastructure failure; no test execution occurred. PR #86 remains open and unmerged. Direct API retrieval from the web environment was unavailable, so no live-response validation is claimed.


## 2026-12-25 follow-up — provider redistribution rights

- CoinPaprika's official pricing page says Free is personal use only and public/customer-facing redistribution requires Enterprise; its API terms require visible Powered by attribution.
- CoinLore API v2 docs advertise free use with attribution, but its published Terms of Use prohibit copying, redistribution or commercial use without express written consent. These terms are not treated as equivalent to blanket public-display permission.
- No paid subscription was purchased or authorized. Public display remains a release blocker until written permission for the actual use case is obtained or a replacement provider with explicit public-display rights is implemented.
- Sources: https://coinpaprika.com/api/pricing ; https://coinpaprika.com/terms-api ; https://api.coinlore.net/api/v2/docs/ ; https://dev.coinlore.com/terms-of-use.


## Coin Metrics Community alternative (research only)

Coin Metrics Community API is a possible non-commercial source for selected asset/network/reference-rate metrics. Its API documentation describes Community data as free for non-commercial use under a Creative Commons licence, and its public data archive identifies CC BY-NC 4.0. Coverage is metric/asset-specific, rate-limited, and not a drop-in replacement for broad market-cap rankings or live exchange candles. Do not switch providers until the website's non-commercial status and the exact metrics' Community availability are confirmed. References: https://github.com/coinmetrics/product-docs/blob/master/docs/access-our-data/api/README.md ; https://github.com/coinmetrics/data/blob/master/LICENSE.


## GitHub Actions runner allocation check — 2026-12-25

The latest PR #83/#86 attempts were retried; both again completed with `runner_id=0`, empty steps and no logs, so no tests executed. GitHub's public status page currently reports All Systems Operational and Actions Operational, with no current public incident. This does not identify the account/repository-level cause; do not assume a billing or permission cause without evidence. Recheck runner allocation before merging either PR. Source: https://www.githubstatus.com/.


## Owner clarification and audit correction — 2026-12-25

## Project purpose and non-commercial scope

Owner-confirmed purpose (2026-12-25): this project is non-commercial. It exists to provide ChatGPT with timely, source-attributed cryptocurrency market data so that analysis and research can use fresher evidence and avoid unsupported assumptions. It is not intended to sell data, provide a paid customer feed, execute trades, or operate as a commercial data-redistribution service. The owner has not authorized subscriptions or spending; use genuinely free sources and disclose limits.

This purpose does not make every provider's terms automatically permissive. Distinguish private/internal AI research use from data displayed or redistributed to the public. Confirm the intended exposure and each source's licence before enabling or claiming public redistribution rights. Treat exchange-origin data, aggregator-derived rankings, reference rates, and analytics as separate source classes with independent attribution, freshness, and licensing rules.

**Repository state correction:** PR #86 was merged at `dd95723f86477ec732d48e53777a7cb34afffdb1` (confirmed from GitHub PR API). Earlier audit notes stating it remained open/unmerged are stale and must be read as superseded. The main-branch `app/exchanges/coinlore.py` includes numeric provider-ID lookup. PR #83 remains open. PR #88 is a draft and explicitly reports CI could not start due to a GitHub billing/spending-limit problem; investigate current Actions usage/allowance without authorizing paid spending.
**Source research:** Coin Metrics' official docs state Community data is free for non-commercial use under a Creative Commons licence, does not require an API key on community endpoints, and is rate-limited to 10 requests per 6 seconds per IP. Its Community offering is a subset; Reference Rates Community has limited history at granular resolutions, and Market Candles must be checked for the exact metric/market availability. This makes it a promising limited research source, not a drop-in replacement for CoinLore rankings or exchange OHLCV. Sources: https://github.com/coinmetrics/docs-website/blob/master/api.md ; https://github.com/coinmetrics/product-docs/blob/master/docs/packages/coin-metrics-community-data.md ; https://github.com/coinmetrics/product-docs/blob/master/docs/market-data/market-data-overview/market-candles.md ; https://github.com/coinmetrics/product-docs/blob/master/docs/market-data/reference-rates-overview/reference_rate.md.
**Unresolved licensing distinction:** the owner confirms non-commercial AI research as the purpose, but it is still necessary to determine whether the hosted dashboard publicly displays third-party aggregated content or only serves a private/internal API to ChatGPT. CoinLore's Terms of Use still require written clarification for copying/redistribution; do not treat the non-commercial purpose alone as permission.


## Verification status correction — 2026-12-25

PR #86 is merged, but its exact-head workflow `51687850163` completed as failure with `runner_id=0`, an empty steps array, and no runner logs. Therefore the PR's automated tests did not execute in GitHub Actions; merging is not evidence of a green CI run. The numeric-ID implementation is present on `main`, but it still requires successful test execution after the Actions allowance/runner issue is resolved. PR #83 run `51685386492` and PR #88 run `51703277420` show the same no-runner/no-steps pattern. PR #88's author reports a GitHub billing or spending-limit block; verify account/repository Actions allowance without enabling paid spend. No test pass is claimed for these runs.
