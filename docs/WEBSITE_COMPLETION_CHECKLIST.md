# Website Completion Master Checklist

## P0 — Hourly research scan: runner and schedule blocker

**NOT VERIFIED COMPLETE.** Detailed trace is in `docs/research/RESEARCH_SCAN_RELIABILITY_AUDIT_2026-12-25.md`.

- Latest exact-head GitHub Actions run inspected: `51812577070`, job `160180785115`, head `99d70e3bff6805f77b7130bd91007c931af2fc46`. Job data has `runner_id=0`, empty runner/group names, `runner_group_id=0`, requested label `ubuntu-latest`, `steps=[]`, and no downloadable logs (`BlobNotFound`); it failed within 9 seconds before checkout or tests.
- One rerun of the previous exact-head job also failed with the same runner/group zero and no steps. This is a hosted-runner allocation failure, not a code/test failure or test pass. GitHub public status showed Actions operational/no public Dec 25 incident; account/workspace budget, billing, policy or runner backend cause remains unknown.
- Owner action: check GitHub account/organization Billing & licensing, Actions included usage/budgets, spending caps and payment/policy notices. If no visible cause, contact GitHub Support with run `51812577070`, job `160180785115`, `runner_id=0`, empty runner group, `steps=[]` and `BlobNotFound`. No paid upgrade or runner change is authorized.
- Local isolated harness: 25 publisher/cache/cached-report tests passed. It is a copied source/test subset, not full repo pytest or exact-head CI.
- Render Cron is not free (Render free service types exclude Cron; Cron service minimum $1/month). Free external HTTP schedulers can only ping the API; they cannot run this Python publisher or commit the durable `latest.json`/history archive, and their timing is not guaranteed. No external scheduler account was created or configured.
- GitHub hourly cron remains declared only on draft PR #121. Main remains manual-dispatch-only. No actual scheduled run on main is verified.
- Historical Render evidence still supports—but does not prove—a Binance 418/429 shared-cooldown root cause. Current live endpoint results for the five symbols remain unverified. Issue #120 remains open; production remains unchanged and auto-deploy disabled.


## P0 — Hourly research scan reliability (2026-12-25)

**Status: NOT VERIFIED COMPLETE.** Detailed evidence: `docs/research/RESEARCH_SCAN_RELIABILITY_AUDIT_2026-12-25.md` and `docs/research/RESEARCH_SCAN_HTTP_503_DIAGNOSTIC_2026-12-25.md`.

- [x] PR #121 adds structured Binance/Bybit diagnostics, Retry-After/backoff, restriction-safe fallback, exchange-time candle integrity checks, same-venue trade freshness, exact five-symbol scan counts, stale cache invalidation, bounded request/lock behavior, diagnostic report persistence and an hourly cron declaration on the PR branch.
- [x] Historical Render logs recovered 10 HTTP 503 responses from the December 24 deployed research-summary routes: each of BTCUSDT, ETHUSDT, BNBUSDT, XRPUSDT and SOLUSDT failed twice. Each retry was about 8 seconds later.
- [x] Historical deployed code inspection shows the December 24 route was Binance-only and mapped Binance HTTP 418/429 to public HTTP 503. The old Binance adapter had a process-wide cooldown and the publisher retried after 8 seconds. This makes a Binance rate-limit/IP restriction followed by shared cooldown the strongest hypothesis, but exact 418 vs 429 remains unproven because response bodies and Retry-After were not archived.
- [x] Isolated local publisher/cache/helper harness: 25 focused tests passed. The harness uses copied source/test subsets under `/tmp/cldn-check`; it is not the full repository test suite.
- [ ] Obtain an allocated Actions runner and pass full backend and frontend suites on the final exact PR head.
- [ ] Verify current Render API results independently for BTCUSDT, ETHUSDT, BNBUSDT, XRPUSDT and SOLUSDT, capturing HTTP responses/headers, provider detail, candle coverage, source venue and event-time freshness.
- [ ] Run the publisher end-to-end against live data and inspect the actual generated latest/history/last-successful report.
- [ ] Activate and verify a real scheduled workflow run on `main`. The cron declaration is on the unmerged PR branch; main remains manual-dispatch-only.
- [ ] Sequence overlapping PRs #119, #118 and #117 before merge.
- [ ] Obtain explicit production-deployment approval; only then deploy and verify the exact live SHA.

Current blockers: GitHub Actions jobs continue to fail before executing steps; live Render/Binance/Bybit API requests are inaccessible from this verification environment due DNS/request-path limitations. Issue #120 remains open. Do not mark complete.


**Last updated:** 2026-12-25  
**Repository:** `subediujwal/crypto-live-data-network`  
**Active development branch:** `main`  
**Purpose:** The single durable source of truth for unfinished website work. Read this file before every website task, verify the current repository state, complete items in order, run audits/tests, then update this file and `docs/NEXT_AI_AGENT_HANDOFF.md` before moving to the next item.

## Completion standard

The website is ready for its research/signal objective only when:
1. Global coin discovery and individual asset profiles work reliably.
2. Research data is clearly sourced, timestamped, freshness-labelled and honest about gaps.
3. BUY/SELL scenarios are conditional, evidence-backed, reproducible, tested against historical data, and withheld when evidence is insufficient.
4. The interface works on desktop and iPhone/Safari, including error and restricted-network states.
5. The deployed site is verified against the exact audited commit and its provider, access and licensing model is appropriate.
6. No task introduces paid services, hidden recurring costs, automatic trading, or unapproved secret handling.

A BUY/SELL label is a research scenario, not a promise, guaranteed prediction, personal financial advice, or order instruction. Never invent a signal from missing, stale, mixed-venue or incomplete data.

## Current verified baseline

- [x] Global Coin Search is implemented using the global coin catalogue API (`GET /api/v1/coins`); it is not dependent on a browser-preloaded Top 10,000 list.
- [x] Search results open individual asset research profiles in a separate tab.
- [x] Individual profiles expose provider-sourced detail sections and a historical daily candlestick chart where data is available.
- [x] The website's redundant Top 10,000 directory and Top Gainers/Top Losers navigation/UI have been retired on the active feature branch. Keep the backend Top 10,000 API/cache only for optional future research use; do not restore the heavy directory without a demonstrated need.
- [x] The smaller Top 100 market overview remains a distinct, useful market snapshot.
- [x] A Binance USD-M Futures research panel exists for on-demand descriptive funding/open-interest/taker-flow/order-book and candle evidence; it does not use account or order endpoints.
- [x] A separate three-timeframe Binance Spot market-signal panel exists (`GET /api/v1/analysis/signal/{symbol}`) and renders conditional BUY/SELL scenarios, 1h/4h/1d evidence, reference price, source/freshness state and quality reasons.
- [x] The public signal endpoint is designed to require same-exchange candle evidence plus a fresh event-time-verified trade before a directional signal is eligible; otherwise it must return HOLD/no eligible scenario.
- [x] The UI does not place orders or enable automated execution.
- [ ] Exact-head CI and runtime/browser verification of the current feature branch are not yet green/complete.

## Owner-priority tasks — requested for 2026-12-25

These four items were explicitly added by the owner and are urgent. Inspect the actual New-research frontend and API before changing anything; distinguish existing but misplaced/hidden functionality from missing or broken functionality. Do not mark complete based on code presence alone.

### Priority 1 — Restore/fix Top 10 Gainers and Top 10 Losers in Market
- [ ] Inspect the current Market section, existing ranking components, API endpoints and provider payloads; identify why the Gainers/Losers section is missing or broken.
- [ ] Implement or repair separate Top 10 Gainers and Top 10 Losers lists inside the Market section.
- [ ] Use a clearly defined, consistent 24-hour percentage-change calculation and sort descending for gainers / ascending for losers.
- [ ] Show symbol, coin name, price, 24-hour percentage change, source and last-updated/freshness state.
- [ ] Handle stablecoins, duplicate assets, missing values, stale data, ties, zero/negative prices and provider errors safely.
- [ ] Verify rankings against raw provider data and test empty, partial, stale and failed responses.
- [ ] Keep this lightweight; do not reintroduce the retired Top 10,000 browser directory or excessive polling.

### Priority 2 — Put Global Coin Search inside the Market section
- [ ] Inspect the current Global Coin Search implementation and the New-research Market navigation/layout.
- [x] Integrate the existing global search into the original website's Market section; it already exists at section#markets, so avoid creating a duplicate search implementation. (The separate New-research site remains distinct and was not modified.)
- [x] Search across the supported CoinLore global coin catalogue by name, ticker, slug/contract text and numeric provider ID where supported.
- [x] Preserve identity disambiguation with name/symbol/provider ID, pagination, loading/error/empty states and separate-tab profile navigation.
- [ ] Verify search results resolve to the correct coin and profile, including ambiguous tickers and numeric IDs.

### Priority 3 — Repair Technical Analysis
- [x] Trace the complete technical-analysis flow from UI controls through frontend requests, API routes, adapters, candle normalization and indicator calculations; see docs/research/MARKET_SEARCH_AND_TECHNICAL_ANALYSIS_AUDIT_2026-12-25.md.
- [ ] Identify and fix the actual failure(s); do not replace missing data with invented values or static demo output.
- [ ] Verify supported indicators, timeframe selection, candle ordering/completeness, symbol/venue identity, numeric validation and source timestamps.
- [ ] Ensure calculations use consistent OHLCV data and do not include unfinished candles where completed candles are required.
- [ ] Display explicit loading, unavailable, stale, partial and error states with source/freshness information.
- [ ] Add unit/API/frontend regression tests for normal, malformed, insufficient, stale and unavailable market data.
- [ ] Verify technical-analysis values against independently calculated fixture examples.

### Priority 4 — Restore and verify Hourly Analysis
- [ ] Trace the Hourly Analysis UI, API route, data provider, schedule/refresh mechanism and any stored report/history.
- [ ] Fix hourly candle retrieval, timezone/interval alignment, completed-candle handling and report generation.
- [ ] Confirm the analysis refreshes at the intended hourly cadence without excessive repeated upstream requests.
- [ ] Show the analysis timestamp, source, candle interval, freshness and any missing-data limitations.
- [ ] Ensure the feature fails safely when the provider is unavailable or the hourly candle is incomplete.
- [ ] Add deterministic tests for hourly boundary conditions, timezone handling, stale/missing candles, provider errors and successful report generation.
- [ ] Verify the live website's hourly analysis manually after the exact audited commit is deployed with authorization.

### Completion gate for the four owner-priority tasks
- [ ] All four features are present in the intended Market/Analysis locations and work end-to-end on the exact tested commit.
- [ ] Backend, frontend, syntax/build and relevant integration tests pass; report exact commands and results.
- [ ] Review mobile/iPhone layout and desktop layout.
- [ ] Confirm no new paid service, subscription, exchange secret, automated order/trading action or unapproved production deployment was introduced.
- [ ] Update the project step record and next-agent handoff with changed files, commits, test evidence and remaining blockers.

## Active work queue — execute sequentially

### Step 1 — Stabilize current feature branch (P0)
- [x] Re-run CI after the latest dashboard-order test correction; confirm JavaScript syntax, all backend tests and all frontend regressions pass on the exact current branch HEAD.
- [x] Fix every remaining failure; do not weaken assertions merely to make CI green.
- [x] Audit the complete diff against the correct base branch; identify accidental removals, stale handlers, broken resource-menu entries, invalid element IDs and dead code.
- [x] Confirm the global search suggestion flow, Enter-to-search fallback, pagination, retry/error states and separate-tab coin profile navigation.
- [x] Confirm Top 10,000 and Top Gainers/Top Losers are absent from the user interface and the browser no longer requests the paginated Top 10,000 snapshot.
- [x] Confirm the Top 100 overview remains functional and is not confused with the retired Top 10,000 list.
- [x] Record exact commit SHA, workflow run IDs, test totals and any remaining warnings here.

### Step 2 — Verify every research route and data contract (P0)
- [x] Audit `/api/v1/analysis/signal/{symbol}`: validation, shared rate budget, caching, timeouts, upstream errors, source timestamps, event timestamps and response schema.
- [x] Audit `/api/v1/research/binance-futures/{symbol}`: every section's source URL, source timestamp, receipt timestamp, cache age, stale/partial/unavailable status and rate-limit handling.
- [x] Verify the Futures panel distinguishes descriptive derivatives metrics from a directional trading signal.
- [x] Verify signal eligibility requires 1h/4h/1d completed candles and a fresh event-time trade from the same venue; no mixed-venue directional signal.
- [x] Verify candle windows exclude still-forming candles and use exchange/server time where available.
- [x] Bound the conditional signal's server-time plus three-timeframe candle bundle with one aggregate deadline and pass only remaining time to each provider request.
- [x] Treat Binance HTTP 403/418/429/451 as access/rate restrictions: stop further requests, never use Bybit fallback to bypass them, and return explicit HOLD diagnostics.
- [x] Add malformed Futures JSON/response-shape tests, Futures HTTP 451 coverage, and shared access-restriction cooldown tests.
- [ ] Verify HOLD/no-opportunity output for missing candles, stale trade, quote mismatch, insufficient sample, malformed source data and restricted upstream access. Unit and handler-level tests have been added for malformed timestamps, non-finite indicators, malformed trade price, insufficient samples, stale trades and restricted Binance HTTP 451; see `docs/research/MARKET_SIGNAL_ELIGIBILITY_AUDIT_2026-12-25.md`. Keep open until exact-head CI passes.
- [x] Verify confidence/evidence score is not represented as probability or win rate.
- [ ] Add/retain deterministic unit and API tests for every eligibility and rejection condition. Coverage has been expanded, but exact-head CI is still blocked by GitHub Actions runner allocation (`runner_id=0`, no steps/logs).
- [ ] Exercise read-only live public endpoints from the permitted environment; document HTTP status, source, receipt time and any regional/provider restrictions. Never bypass 451/region blocks.

### Step 3 — Make research discovery and coin coverage dependable (P1)
- [ ] Test global search across common names, tickers, provider IDs, ambiguous tickers, pagination and zero-result queries.
  - In progress: PR #86 adds exact numeric provider-ID lookup via CoinLore `/price/?ids=...` and fixtures for name/ticker/slug/ID/ambiguous/zero results. Exact-head CI is pending because GitHub Actions failed before runner allocation; keep this checkbox open.
- [ ] Verify search result identity and profile routing cannot silently map a ticker to the wrong asset.
- [ ] Verify each profile labels provider, market venue, quote currency, timestamp, history interval and missing fields.
- [ ] Test the profile's daily candlestick chart, empty state, range selector, resize behaviour and keyboard accessibility.
- [ ] Add a clear path from a selected coin profile to the matching venue-native Spot pair research; never guess pair symbols.
- [ ] Document the supported asset universe and provider coverage. Do not claim all 10,000+ coins are covered unless the global provider actually returns them.
- [ ] Verify provider attribution and licence/redistribution terms for every displayed field before public exposure.
  - Blocker found: CoinPaprika Free is personal-use only and public redistribution/customer-facing display requires Enterprise; CoinLore API docs say free with attribution, but its Terms of Use prohibit copying/redistribution/commercial use without express written consent. No paid plan is authorized. Obtain written permission or replace with a clearly licensed source before public exposure.

### Step 4 — Build out source-verified market research (P1)
- [ ] Inventory free/public source options and document endpoint, owner, terms, attribution, quotas, CORS/server access, coverage and reliability before integration.
- [ ] Prioritize reliable free market fundamentals and derivatives data: volume/liquidity, funding, open interest, basis, taker imbalance and order-book context where source semantics permit.
- [ ] Evaluate DeFi TVL/protocol metrics and on-chain data as separate evidence families; identify chain, asset mapping, timestamp and methodology.
- [ ] Keep each source and venue separately attributed. Never blend incompatible quote currencies, spot/perpetual markets, timestamps or methodologies into one number.
- [ ] Implement provider adapters with bounded timeouts, shared request budgets, caching, Retry-After handling and explicit partial/unavailable states.
- [ ] Add deterministic adapter tests and fixture-based source-schema regression tests.
- [ ] Do not add paid APIs, subscriptions, paid databases or services with hidden costs. Record free-tier quotas, expiry and persistence risks.

### Step 5 — Improve conditional BUY/SELL research quality (P1)
- [ ] Document every feature, indicator, threshold, scenario activation rule, invalidation rule, target calculation and no-signal condition.
- [ ] Review risk/reward math, rounding, quote-currency handling and scenario invalidation for long and short directions.
- [ ] Add higher-timeframe trend/structure confirmation and lower-timeframe trigger evidence only where source data supports it.
- [ ] Add volatility/regime, liquidity/spread and derivatives context with clear source provenance and explicit missing-data handling.
- [ ] Ensure BUY and SELL scenarios are mutually coherent; avoid simultaneously actionable contradictory outputs.
- [ ] Add a clear HOLD state and explain exactly which evidence is missing or conflicting.
- [ ] Add an uncertainty/disclaimer panel and distinguish a conditional research setup from an executable signal.
- [ ] Do not optimize thresholds against a single recent market period.

### Step 6 — Historical validation and honest performance reporting (P1)
- [ ] Build a deterministic historical evaluation harness using timestamp-aligned, completed-candle data.
- [ ] Prevent look-ahead bias, survivorship bias, leakage, duplicate candles and same-candle trigger/target ambiguity.
- [ ] Model fees, spread, slippage, funding and execution assumptions transparently; label unavailable costs rather than assuming zero.
- [ ] Evaluate out-of-sample and walk-forward periods across bull, bear and sideways regimes.
- [ ] Report sample size, coverage, drawdown, expectancy, win/loss distribution, risk/reward and uncertainty intervals.
- [ ] Compare against simple baselines and HOLD; retain losing/failed periods.
- [ ] Archive versioned signal inputs, algorithm version, output and outcome with retention/persistence guarantees.
- [ ] Do not call a score a probability or claim profitability until calibration and independent validation support that claim.

### Step 7 — Website usability, resilience and accessibility (P2)
- [ ] Audit home-page hierarchy so Global Coin Search and Market Research are easy to find.
- [ ] Check mobile navigation, responsive tables/cards, chart sizing and touch targets on iPhone/Safari.
- [ ] Add accessible table alternatives for canvas candlesticks and keyboard-operable chart controls.
- [ ] Test loading, empty, stale, partial, 429, timeout, 451, offline and server-error states.
- [ ] Verify no background polling or excessive provider requests; keep refresh user-controlled or bounded.
- [ ] Add source and last-updated indicators beside every market/research output.
- [ ] Ensure accessible labels, focus states, semantic headings and readable contrast.

### Step 8 — Scheduling, history and operations (P2)
- [x] Audit current main: the hourly archive workflow is manual-only; draft PR #121 adds a best-effort hourly cron but is not active until approved and merged.
- [x] PR #121 adds bounded transient retries, upstream HTTP body/Retry-After retention, exact five-symbol coverage counts, and a preserved last-successful snapshot.
- [x] PR #121 makes the hourly publisher save partial/unavailable diagnostics before marking the Actions run unsuccessful; research-only archive commits skip the full test workflow.
- [x] PR #121 adds exchange-server-time candle finality, strict OHLCV and interval-continuity checks, stale-candle rejection, and restriction-safe fallback in the research-summary route.
- [ ] Obtain an allocated GitHub Actions runner and execute the full backend/frontend test suite; repeated jobs currently fail before any step with runner_id=0.
- [ ] Verify fresh live API results for all five configured symbols and confirm the scheduled archive writes actual evidence.
- [ ] Evaluate free-tier workflow limits, quotas, concurrency, artifact expiry and persistence before relying on GitHub Actions or Render Free.
- [ ] Verify the last-successful snapshot and recovery behavior after a real partial/unavailable scan.
- [ ] Obtain explicit production deployment approval and verify the deployed commit after CI and live scans pass.

### Step 9 — Security, access and licensing (P0 release gate)
- [ ] Decide whether the website/API is public, private or split into public research and authenticated owner-only tools.
- [ ] Verify the access boundary for every route and every provider; do not embed Basic-auth credentials, API keys or secrets in frontend code.
- [ ] Verify CORS, rate limiting, abuse resistance, cache isolation and sensitive operational endpoints.
- [ ] Resolve each provider's terms for attribution, commercial use, public display and redistribution. Personal use does not automatically authorize public redistribution.
- [ ] Verify current Render service configuration, public exposure, auto-deploy setting, plan and free-tier limitations.
- [ ] Do not change paid plans, add paid resources or incur costs.
- [ ] No exchange API keys, private account endpoints, order placement or automated trading.

### Step 10 — Release verification (P0 release gate)
- [ ] Review and merge only the audited feature branch/PR after exact-head CI is green.
- [ ] Deploy only after the owner-approved access/licensing model and deployment authorization are satisfied.
- [ ] Verify exact deployed commit SHA and deployment logs.
- [ ] Smoke-test homepage, global search, multiple coin profiles, charts, Spot signal route, Futures research route, error states and API health.
- [ ] Verify desktop and iPhone/Safari rendering and user-network provider reachability.
- [ ] Record the deployed version, source availability, limitations, test evidence and rollback procedure.
- [ ] Keep this checklist current after release; open follow-up tasks for regressions.

## Explicit non-goals / safety boundaries

- No paid resources or recurring spend.
- No bypassing exchange regional restrictions or provider access controls.
- No fabricated, stale-as-live, or unsupported market values.
- No automatic orders, trading execution, account access or exchange secrets.
- No claims of guaranteed signals, guaranteed returns or predictive certainty.
- No production release until the exact commit, access model, provider terms and smoke tests are verified.

## Work log

| Date | Step | Evidence / commit | Outcome |
|---|---|---|---|
| 2026-12-25 | Baseline audit | Active branch `feat/global-search-market-signals`; Global Coin Search, asset profiles, Futures research and 1h/4h/1d conditional signal UI/API found in source | Baseline recorded; exact-head CI still failing/pending after correction |
| 2026-12-25 | CI regression correction | Commit `6fb98d11210f7171ba46212b166c93a6db3db071` | Corrected stale test expectation for actual page section order; rerun required |
| 2026-12-25 | Owner-priority checklist update | Main documentation commit created after owner request | Added explicit Top 10 Gainers/Losers, Market global search placement, Technical Analysis and Hourly Analysis workstreams; all remain unverified/open |

**Rule for future sessions:** Start at the first unchecked item in Step 1. Before editing, inspect the current branch, exact file contents and latest CI. After each discrete task, run relevant tests, audit the diff, update this checklist and the handoff, then proceed. Do not skip ahead while a P0 failure blocks reliable verification.


### 2026-12-25 verification update — conditional signal workspace

- Top 10,000 directory removal is implemented in PR #75; Global Coin Search and individual asset profiles remain.
- The public three-timeframe signal route is on-demand and bounded at 6 requests/60 seconds process-wide. It returns BUY/SELL only after strict same-venue, completed-candle, freshness, trend, momentum and structure gates; otherwise HOLD.
- Added visible Binance Spot attribution, official API Market Data Terms and CC BY-NC-SA 4.0 links to the signal workspace. Commercial/monetized use remains prohibited without separate written licensing permission.
- Exact-head CI run 51682404051 passed on commit 3e12cb93f3b007230d82cf46a8d9f91542781ff4, then the exact attribution-enabled PR head ab6cdd50b33f59cbdbc42180a67851bf98f4dfbe passed CI runs 51682557174 and 51682551765: backend tests, JavaScript syntax and frontend market-data regressions all passed.
- PR #75 is source-only. Do not deploy until the remaining P0 access/licensing gate is resolved, including CoinPaprika Free customer-facing redistribution scope and the public/private access decision.


| 2026-12-25 | PR #75 exact-head verification | Commit ab6cdd50b33f59cbdbc42180a67851bf98f4dfbe; CI 51682557174 and 51682551765 | Passed backend tests, frontend syntax and frontend market-data regression suites; attribution and license notice included. Source merge may proceed after review; production deployment remains blocked by P0 access/licensing gate. |


### 2026-12-25 — Step 1 closure and Step 2 research-route audit

- Step 1 is complete on main. PR #75 merged as `0e824bc1812378bb3fa7cc7d148483065f5a7151`; exact-head CI run `51682692783` passed. Source review confirmed 89 unique HTML IDs, Global Coin Search suggestions/Enter fallback, pagination, retry handling and separate-tab profile navigation. Top 10,000 and Gainers/Losers UI/request paths are absent; Top 100 remains.
- Step 2 source audit: the public signal route has a shared process-local 6-request/60-second budget; candle analysis is cached for 15 seconds while the same-pair Binance recent trade is fetched per request. Individual Binance/Bybit calls have bounded timeouts; no aggregate multi-timeframe deadline is currently implemented.
- Signal eligibility checks all three 1h/4h/1d rows for Binance Spot, exact symbol, completed-candle-only status, sufficient sample size, source/receipt timestamps, bounded candle age and a fresh same-pair event-time trade. Bybit fallback or mixed-venue candles cannot produce a directional signal. Evidence scores are explicitly not probabilities/win rates. Existing tests cover BUY/SELL, missing timeframe, stale trade/candle, mixed venue, quote mismatch, timestamp mismatch, incomplete momentum/structure and invalid scenario levels.
- Binance USD-M Futures route is bounded at 12 requests/60 seconds and the adapter caches per symbol/interval/limit for 60 seconds, serializes same-key refreshes, applies an 8-second per-request timeout and a shared upstream 418/429/5xx cooldown. Its nine sections retain source URLs, timestamps, receipt time and freshness; candle closure uses Binance server time (or mark-price server time fallback) and withholds candles when both are unavailable.
- Found and corrected a Futures provenance defect: section receipt time was captured before the network call. PR #77 merged as `a6ad9a0fa81254d55eb837ddc4e902c2ea29f8a8`; exact PR-head CI run `51683051986` passed: 243 backend tests / 1 existing warning, frontend syntax, and 22 frontend market-data regressions.
- Remaining Step 2 gaps: Spot candle completion still uses local receipt time rather than a fetched Binance server-time reference; no aggregate deadline covers all three timeframe requests; malformed/restricted-network rejection cases and permitted-environment live endpoint verification remain to be completed. Production deployment remains unauthorized and must not be triggered.


### 2026-12-25 — Spot signal server-time verification completed

- PR #78 merged to main as `114cd6e41735571da47e3386f5bf551af798af03`.
- Binance Spot adapter now fetches `/api/v3/time` and caches the server timestamp for five seconds. Signal requests obtain one server-time reference for all three candle windows and classify `is_closed` against it. Per-timeframe responses expose `completion_time_reference` and `completion_time_timestamp`.
- The signal builder requires `completion_time_reference=exchange_server_time`; if the time endpoint fails, local-clock candles are labelled as such and the report fails closed to HOLD. The ordinary chart and multi-timeframe endpoint retain backward-compatible local-clock behavior unless the server-time option is requested.
- Exact PR-head CI run `51683629862` passed: 249 backend tests / 1 existing warning, frontend syntax, 22 frontend market-data regressions.
- Remaining Step 2 gaps: no aggregate deadline across the three timeframe requests; add explicit malformed-source and regional HTTP 451/blocked-provider rejection coverage; perform permitted read-only live endpoint verification without bypassing restrictions.


### 2026-12-25 — Aggregate signal candle deadline completed

- PR #80 merged to main as `2469cdf6fea76aef9162cbd0cc694ba5f359691c`.
- The conditional signal candle bundle has a 12-second aggregate deadline covering Binance server time and all three timeframe fetches. Remaining time is passed to Binance and Bybit requests; no new interval request begins after expiry.
- Partial timeframe results are retained with explicit `deadline_exceeded`/unavailable status. If no timeframe completes, the endpoint returns 503. The fresh latest-trade observation occurs after the candle bundle and is outside this 12-second collection deadline.
- Exact PR-head CI run `51684280392` passed: 251 backend tests / 1 existing warning, frontend syntax, 22 frontend regressions.
- Remaining Step 2 gaps: malformed-source and regional HTTP 451/blocked-provider rejection coverage; permitted read-only live endpoint verification.


### 2026-12-25 — Restricted-provider handling completed

- PR #81 merged to main as `65b5f401f37795a7fdc92dc5962993c528839b8c`.
- Binance Spot HTTP 403/418/429/451 now stops further venue requests and suppresses Bybit fallback. The conditional signal returns HOLD with `restricted_provider`, upstream status, retry-after and timeframe error diagnostics. Spot 403/451 use a five-minute default shared cooldown.
- Futures research stops further section requests after HTTP 403/451 using the shared adapter cooldown. Malformed JSON and invalid response-shape sections remain explicitly unavailable. The Futures route preserves HTTP 451 if raised at route level.
- Exact PR-head CI run `51685040168` passed: 261 backend tests / 1 existing warning, frontend syntax, 22 frontend regressions.
- PR #83 adds a focused malformed Spot/mixed-venue HOLD regression. It is still open because GitHub Actions failed before runner allocation (runner_id 0, no steps or logs); it is not counted as verified. Retry after runner availability returns.
- Remaining Step 2: finish PR #83 verification, add any remaining malformed/restricted tests, and perform permitted read-only live endpoint checks without bypassing regional restrictions.


### 2026-12-25 — Global Search provider-ID audit

- Official CoinLore v2 docs show `/search/` is for names, symbols, slugs and contract addresses (up to 20 matches); `/price/` accepts exact IDs, slugs and symbols and returns provider identity fields.
- PR #86 implements numeric ID resolution via `/price/` and adds deterministic adapter/API tests. Exact-head workflow `51685826741` did not execute: GitHub Actions failed before runner allocation (`runner_id=0`, no steps/logs). The work remains unmerged and unverified.


### 2026-12-25 — Provider licensing review

- CoinPaprika Free is personal-use only; its pricing page states public/customer-facing redistribution requires Enterprise. Attribution is required on all plans.
- CoinLore API docs say free with attribution, but Terms of Use prohibit copying, redistribution or commercial use without express written consent. This conflict requires written clarification for the website's public display.
- No paid plan or spend authorized. Keep the licensing checkbox open and treat this as a release blocker until written permission or a clearly licensed replacement is documented.


### 2026-12-25 — Main-branch research audit and test expansion

- Updated `docs/FRONTEND_AND_ANALYSIS.md` to reflect the current main-branch UI: Global Coin Search, Top 100, Market Research & BUY/SELL Scenarios, and separate descriptive Futures research. Removed the stale claim that no signal UI exists.
- Added `docs/research/BINANCE_FUTURES_RESEARCH_PROVENANCE_AUDIT_2026-12-25.md` and `docs/research/MARKET_SIGNAL_ELIGIBILITY_AUDIT_2026-12-25.md`.
- Hardened Futures cache freshness: cache hits recompute source ages/status/coverage; stale premiumIndex timestamps are not used for candle finality; the UI displays cache age and finality reference; error source URLs retain query parameters.
- Expanded signal unit tests for malformed source timestamps, non-finite momentum, malformed trade price and insufficient candle sample; added handler-level HOLD tests for malformed provenance and stale trade.
- Existing main-branch code already fails closed on Binance 403/418/429/451 and does not use Bybit fallback to bypass restrictions; aggregate candle-bundle deadline is bounded.
- GitHub Actions currently fails before runner assignment (`runner_id=0`, empty steps/logs). The latest additions are not yet CI-verified; do not mark Step 2 tests complete until an exact-head run executes.
- Render API service is still on older commit `b59541ace443f72e92504773c18f96427c7bc421`, with auto-deploy disabled. No production deployment occurred. Live endpoint inspection from this environment was unavailable.
- Provider licensing remains a P0 release gate: CoinPaprika Free and CoinLore redistribution rights are not cleared; Binance-derived public feeds/signals need written licensing clarification. No paid plan is authorized.


### Latest exact-head runner check — 2026-12-25

- Main HEAD `d4cc25e1c3c0db96c39b2ecacf4e3b7fdf1a0fae` produced workflow run `51686566903`, which again failed before a runner was assigned (`runner_id=0`, empty steps/logs). No tests ran; this is not a code-test failure. Keep Step 2 test verification open.


Latest main verification attempt: HEAD `998b54d9e32b6d1c2e549ade6c8a1fccf21adabe`, workflow `51686727211`; job again failed before runner assignment. No test assertions executed.


## 2026-12-25 — Website integration status

- [x] Retire the redundant Top 10,000 browser directory and dependent Gainers/Losers pages from the API dashboard; retain the optional backend snapshot only.
- [x] Keep the compact Top 10 Futures overview. The actual New Research static website does not contain a Top 10,000 directory; its Top 10 Futures list is a distinct signal/research surface.
- [x] Merge API CORS PR #85 (strict production-site/local-development allowlist, GET/OPTIONS only, no credentials, Retry-After exposed).
- [x] Merge API global CoinLore numeric provider-ID search PR #86, with exact returned-ID validation.
- [x] Add Global Coin Search integration to New-research PR #4; exact-head CI passed npm test and npm run build.
- [ ] Deploy API main to Render and verify CORS/API routes from the production website origin.
- [ ] Merge/deploy New-research PR #4 after API deployment and browser-origin smoke test.
- [ ] Verify global search by name, ticker, slug, numeric provider ID and empty result; verify profile opens in a new tab.
- [ ] Verify the live Research Insights and conditional BUY/SELL/HOLD panels, including the 1d confirmation, fresh-trade requirement and no-signal states.
- [ ] Complete live-site mobile/desktop smoke, data-source attribution, freshness and restricted-provider checks.
- [ ] Resolve Binance public display/redistribution terms before any monetization or commercial use.

**CI limitation:** API PR #85/#86 Actions jobs failed before runner assignment (runner_id=0, no steps); they did not execute tests. The website PR #4 exact-head CI did execute and pass both npm test and npm run build.
**Deployment gate:** User authorized deployment, but Render workspace selection is still required. The API service auto-deploy is disabled; no Render deploy has occurred.


### 2026-12-25 — Owner-confirmed project purpose

## Project purpose and non-commercial scope

Owner-confirmed purpose (2026-12-25): this project is non-commercial. It exists to provide ChatGPT with timely, source-attributed cryptocurrency market data so that analysis and research can use fresher evidence and avoid unsupported assumptions. It is not intended to sell data, provide a paid customer feed, execute trades, or operate as a commercial data-redistribution service. The owner has not authorized subscriptions or spending; use genuinely free sources and disclose limits.

This purpose does not make every provider's terms automatically permissive. Distinguish private/internal AI research use from data displayed or redistributed to the public. Confirm the intended exposure and each source's licence before enabling or claiming public redistribution rights. Treat exchange-origin data, aggregator-derived rankings, reference rates, and analytics as separate source classes with independent attribution, freshness, and licensing rules.



## Verification status correction — 2026-12-25

PR #86 is merged, but its exact-head workflow `51687850163` completed as failure with `runner_id=0`, an empty steps array, and no runner logs. Therefore the PR's automated tests did not execute in GitHub Actions; merging is not evidence of a green CI run. The numeric-ID implementation is present on `main`, but it still requires successful test execution after the Actions allowance/runner issue is resolved. PR #83 run `51685386492` and PR #88 run `51703277420` show the same no-runner/no-steps pattern. PR #88's author reports a GitHub billing or spending-limit block; verify account/repository Actions allowance without enabling paid spend. No test pass is claimed for these runs.


## PR #88 latest independent status check — 2026-12-25

- Latest PR head independently confirmed: `b4f4c6dd9072e36cbbc14003f596121a34ff1c87`. PR #88 remains open and draft; GitHub currently reports `mergeable=false`. Do not merge.
- Claude reports 291 tests passed across files not requiring FastAPI, 22/22 frontend regressions, JavaScript syntax check and Python compileall passed. These are author-reported results, not independently reproduced in this environment.
- Nine FastAPI-dependent test files remain unexecuted, including `tests/test_market_signal_integration.py`; therefore real-route BUY, SELL and HOLD are not verified. The complete backend suite is not green.
- Claude reports GitHub Actions' job annotation identifies failed account payments or a spending limit as the reason the job was not started. No test steps ran. Resolve only without authorizing paid spend or a plan upgrade; do not claim CI passed.
- Latest pass reports two additional fixes: unfetched/gapped/short windows no longer get a misleading server-time diagnostic, and Binance prices that underflow/overflow float use are rejected. Added regression tests are included in the reported 291-test subset.
- Remaining reported risks: private analyst route lacks continuity/server-time checks; Bybit has no rate-limit cooldown; kline close times are not checked against interval boundaries; a blocking provider response may outlast the aggregate deadline; no live exchange or browser checks.
- Next action: obtain a clean, non-conflicted PR branch against current main; run the full suite with FastAPI/httpx installed in a clean Python 3.11+ environment; capture actual output for all nine previously blocked files and the real FastAPI integration tests; fix any failures; then perform independent code/diff review. Keep PR #88 draft and Task A open until verified.



## 2026-12-25 — Takeover audit and PR #88 implementation checkpoint

This section supersedes earlier PR #88 head/mergeability statements above. It is a dated correction; earlier entries remain as historical records.

### Current verified repository state

- API repository: `subediujwal/crypto-live-data-network`.
- PR #88 is open and draft; latest head `542dce13e57735814c19ffae09785c83f7a55628`; GitHub reports mergeable=true. Mergeability is not test approval. Keep draft; do not merge or deploy.
- Latest exact-head Actions run: `51707698416`, conclusion failure. Its job record returned no executed steps, and no usable job log was available. Therefore no tests can be claimed from this run.
- Claude's earlier 291-test subset and 22/22 frontend results apply to its earlier commit, not the new takeover commits, and are not independently reproduced.
- PR #89 remains out of scope and must not be modified.
- Actual live frontend repository is `subediujwal/New-research` (React/Vite). Do not confuse it with the older API-repository frontend.
- New-research PR #4 contains Global Coin Search integration, but it remains a separate top-level workspace, not yet placed inside Market. The search calls the API's `/api/v1/coins` endpoint; production CORS/API deployment and live browser verification remain pending.
- No production deployment has been performed or authorized in this takeover.

### PR #88 takeover commits and implementation scope

The following changes are on `feat/signal-rejection-audit`, not merged to main:

- `b03adc9` / `7599f23`: add interval-aware candle close-time validation and regression tests.
- `c74d55d` / `bf7a593`: revalidate private analyst candles against Binance server time, recompute completed-candle flags, reject stale/gapped/interval-inconsistent windows, and add API fixtures.
- `1cdc114`, `332a3bf`, `af7dd14`, `7a28e66`, `eadfc8f`, `542dce1`: add a shared Bybit cooldown for HTTP and API-level rate-limit responses, bound request-gate waits, add tests, and remove a transient duplicate adapter definition. Latest file inspection confirms only one active definition of each Bybit adapter method.
- `35a9de3`, `c9c6d5a`: count Binance request-gate waiting against caller timeouts and allow a bounded fresh-trade request.
- `3e28548`, `f5f69c1`, `c1b3957`: add bounded TTL-cache single-flight waiting and apply one 12-second deadline across strict signal server-time, cache wait, candle retrieval and fresh trade.
- `1aa9da4`, `50b56ce`, `264faf2`, `853084b`, `a87c390`, `df4f21c`, `ef49b87`: add/update signal and analyst regression fixtures; require fresh Binance-server-time verified, contiguous timeframe evidence and a verified 4h timeframe before analyst scenarios.

**Verification status:** these new commits have not been run through the complete backend suite. Do not mark Task A complete. Review the exact current diff, correct any failures, and run all tests—including every FastAPI-dependent file—in a clean Python 3.11+ environment with dependencies installed. The GitHub Actions failure must not be treated as a code test result. No paid plan or spend is authorized.

### Current frontend audit — New-research

- Existing Market/Overview table ranks only the top 10 eligible USDT perpetuals by 24-hour quote volume. It does not provide global Top 10 Gainers and Top 10 Losers.
- Research Insights derives its current top mover and weakest market from that same top-volume subset; that is not a true market-wide gainers/losers ranking.
- Global Coin Search currently renders as a separate top-level navigation workspace. Owner requirement is to place it inside Market, reusing the existing component.
- The existing search UI labels CORS as pending and calls the API global catalogue. Do not merge/deploy until the API origin is configured and verified from the production website origin.
- Technical Analysis and Hourly Analysis have not yet been independently audited end-to-end in the React website/API. Keep both open.

### Next execution order

1. Finish PR #88 code review and test verification. Do not merge until exact-head tests pass and the complete diff is independently reviewed.
2. Audit/implement true market-wide Top 10 Gainers and Top 10 Losers using the eligible exchange metadata and full 24-hour ticker universe, with invalid/stale/duplicate/stablecoin handling.
3. Move Global Coin Search inside Market; do not duplicate the search component or provider requests.
4. Audit and repair Technical Analysis from source response through normalized OHLCV, calculations and UI.
5. Audit and repair Hourly Analysis from hourly candle source through timezone/boundary rules, completed-candle selection, refresh cadence and report UI.
6. Update this checklist, handoff and audit evidence after each task. Run tests for each change and browser/mobile/desktop verification before marking complete.

No production deploy, paid service, subscription, secret handling or trading action.



## 2026-12-25 — Follow-up audit after continued PR #88 work

### PR #88 exact-head status correction

- Latest PR #88 head is now `f8e1061d44578b9a31050b050a976050468346e3` (34 commits, 23 changed files; open, draft, GitHub reports mergeable=true).
- Latest exact-head Actions run `51708020025` failed. Its job record had no executed steps and no usable logs. This is not a passing or failing test result for the code itself.
- The new implementation commits described in the previous checkpoint have since been extended with:
  - correct source timestamp semantics for Binance vs Bybit (last completed candle close rather than incorrectly using Bybit server time as candle source time);
  - Bybit exchange-server-time provenance fields;
  - strict analyst timeframe eligibility: Binance source, expected symbol, completed candles, server-time finality, continuity, and fresh source/receipt timestamps;
  - mandatory verified 4h evidence for analyst conditional scenarios;
  - additional private-analyst fail-closed tests for missing server time and gapped 4h history;
  - regression coverage for empty candle histories and bounded request timeout semantics.
- All these PR #88 changes remain unverified by a full test run. Keep PR draft and do not merge.

### Hourly Analysis audit evidence

- Current main's `.github/workflows/hourly-research.yml` remains `workflow_dispatch` only. Draft PR #121 adds an hourly schedule and preserves the last complete snapshot, but is not active on main.
- PR #121 updates `scripts/publish_hourly_research.py` to retain upstream HTTP details and Retry-After, retry only transient failures, validate the full 5-symbol report evidence, and write `latest.json`, `history.json`, and `last-successful.json`.
- Current main's `/api/v1/research/hourly/latest` and `/history` endpoints use an on-demand process-local cache/history. Render Free sleep/restarts clear that state; PR #121 adds exact scan counts and last-attempt/success/complete timestamps to the on-demand report.
- PR #121 also changes `/api/v1/research/summary/{symbol}` to use Binance exchange server time, verify completed-candle finality, reject stale/short/non-contiguous or invalid OHLCV windows, and only use Bybit fallback for eligible failures. Binance 403/451 restrictions fail closed without trying another venue.
- The committed `docs/research/latest.json` currently reports an unavailable snapshot generated 2026-12-24 17:52 UTC; its five requested market summaries each returned HTTP 503. Render request logs around the same period show 503 responses from the summary endpoints. This is a real production-data blocker, not proof of an indicator calculation defect.
- Do not add a public hourly schedule or publish more market data until provider redistribution terms and the private/public repository boundary are reviewed. No paid cron service or subscription is authorized.

### Technical Analysis audit evidence

- Current main's public `/api/v1/analysis/binance/{symbol}` path uses the shared Binance analysis payload built without an explicit Binance server-time reference and without candle continuity/interval-close validation.
- Current main's `/api/v1/research/summary/{symbol}` still lacks server-time and strict continuity validation. Draft PR #121 implements these controls, but it is unmerged and untested because Actions cannot allocate a runner.
- The old API UI's technical indicator renderer calls `.toFixed()` directly on returned values; missing/null indicator values can throw and hide the panel instead of rendering an unavailable state.
- Python's `app/analysis/indicators.py` uses Wilder-style RSI/ATR smoothing. The React Futures research engine uses arithmetic-window RSI/ATR calculations, so the two frontends currently do not share the same indicator methodology.
- The React research engine's candle parser checks OHLC validity and completed status but does not validate expected interval close time or continuity. Missing hourly bars can therefore be treated as adjacent observations.
- These Technical Analysis and Hourly Analysis fixes remain open; no code changes for these separate workstreams have been made in this checkpoint.

### Render and frontend state

- Render website service is the public static site at `https://new-research-market-dashboard.onrender.com`, branch `website`, auto-deploy enabled. Do not push unfinished code directly to that branch.
- Render API service is `https://crypto-live-data-network-api.onrender.com`, Free plan, auto-deploy disabled; currently deployed commit remains `b59541a`, behind current API main. CORS on current API main allows the exact static-site origin, but the deployed API has not yet received that configuration.
- The API repository is private; `New-research` is public. Do not assume public GitHub raw URLs can serve private hourly archives.
- The current React Market list is Top 10 by quote volume only. True market-wide Top 10 Gainers/Losers remain absent.
- New-research PR #4 puts Global Coin Search in a separate top-level tab; owner requirement is to move/reuse it inside Market. The older API web UI already has a market search, but that is not the deployed React Market interface.
- No production deployment has been performed.

### Next actions

1. Finish PR #88 independent review and exact-head tests; do not merge without complete test evidence.
2. Then fix Technical Analysis data finality/continuity and safe UI rendering.
3. Fix Hourly Analysis data retrieval, hourly boundary rules, on-demand vs schedule truthfulness, persistence/history expectations, and provider 503 handling.
4. Implement true market-wide gainers/losers and move Global Coin Search into Market in New-research PR branch.
5. Keep all production deployment actions separate and wait for explicit authorization.


## 2026-12-25 — Signal rejection audit (branch feat/signal-rejection-audit)

- Fixed six fail-open or misreported cases; details in `docs/research/SIGNAL_REJECTION_AUDIT_2026-12-25.md`.
- Files: `app/analysis/market_signal.py`, `app/exchanges/binance.py`, `app/main.py`, three test files.
- VERIFIED locally: 208 tests passed in the test files that do not import FastAPI's TestClient; `node --check` passed; frontend regressions 22/22.
- NOT VERIFIED: API tests (FastAPI not installed locally), including the new one in `tests/test_market_signal_api.py`. The short-history HOLD was checked by calling the handler with a FastAPI stand-in.
- BLOCKED: CI. The job annotation on run 51688295769 says it did not start because of failed account payments or the spending limit. Owner action needed in GitHub Billing & plans. This explains the `runner_id=0` entries above.
- Do not mark the task complete until CI runs. PR #83 overlaps (mixed-venue malformed Spot test) and was not duplicated.
- Next: risk metrics (Task C), then the backtester (Task B).


## 2026-12-25 — Task A: six review findings implemented (PR #88, draft)

1. Candle gaps: `app/analysis/candles.py`; the signal route requires `candle_continuity: verified`.
2. Bybit parsing: rejects non-integer `retCode`, malformed containers, missing trade symbol or `execId`, zero ticker price, mismatched kline symbol/category, broken reads.
3. Fractional timestamps, IDs and trade counts are rejected (Binance and Bybit).
4. Binance OHLC consistency is checked (Bybit klines already checked it).
5. Any malformed support/resistance entry makes the timeframe ineligible.
6. Added `tests/test_market_signal_integration.py`. **BLOCKED: not run**, FastAPI is not installed and CI does not start.

**Additional defect found and fixed (also on main):** candle rows had no `symbol`, which the signal builder requires, so `/api/v1/analysis/signal/{symbol}` could only return HOLD. With the fix, BUY and SELL are reachable again. Review this before any deploy.

Tests actually run:
- 288 passed: every test file that does not import `fastapi.testclient`. Frontend 22/22 and `node --check` passed.
- NOT RUN: `test_analyst_api`, `test_api_contract`, `test_app_features`, `test_cors`, `test_health`, `test_hourly_research_proxy`, `test_market_signal_api`, `test_market_signal_integration`, `test_security`.
- Proxy check only (hand-written FastAPI stand-in, not a substitute): handler calls gave BUY, SELL, gapped HOLD and short HOLD; 11 handler tests in `test_market_signal_api` passed and 2 needing a client could not run.

Limits: continuity is checked only on the signal route. Bybit 429/`retCode` rate limits have no cooldown. Bybit kline responses that omit symbol/category are still accepted. No live provider checks.

Task A stays OPEN until the FastAPI tests and CI run and independent review passes. Task B has not started.


## 2026-12-25 — Task A: third pass and verification status (PR #88, draft)

- Fixed: gapped or short windows were also reported as failing server-time verification; Binance prices that round to zero or overflow as floats were accepted.
- Documented the eligibility fields in `docs/DATA_CONTRACT.md`.
- VERIFIED: 291 tests in the files that do not import `fastapi.testclient`; frontend 22/22; `node --check`; `compileall`.
- BLOCKED: nine FastAPI test files (FastAPI not installed, package installs disabled). BUY/SELL/HOLD are NOT VERIFIED through a real FastAPI route.
- BLOCKED: CI. Job annotations for runs 51704858086 and 51704862153 (commit 9b92591): the job was not started because recent account payments failed or the spending limit needs to be increased. No steps ran.
- PR #88 is NOT ready for approval.

Known gaps:
- The private analyst route builds conditional scenarios (not BUY/SELL) without gap or server-time checks.
- Continuity is checked only for signal requests (`require_server_time`), not chart or analyst routes.
- Kline close times are not validated against open time plus interval.
- Bybit has no rate-limit cooldown; kline responses omitting symbol/category are accepted. Bybit fallback cannot authorize a signal.
- Provider timeouts apply per socket operation, so a slow response can outlast the 12-second bundle deadline (its window is then discarded).
- No live provider or browser checks were made.




## 2026-12-25 — Exact PR #88 head and isolated logic checks

- Latest PR #88 code head before this documentation reconciliation: `9f1e5ff26cec97a387b63b58ded49f13d67dc78c`; 39 commits, 23 changed files, 1,412 additions and 155 deletions. PR remains open and draft. GitHub currently reports mergeable=false because main advanced after the PR base; reconcile with current main before any merge.
- No Actions workflow run was returned for exact head `9f1e5ff`. The last observed run on preceding head `f8e1061` was `51708020025`, failed with no executed steps and no usable logs. Do not treat it as a test result.
- The repository's complete pytest suite has NOT been run on this head. Earlier Claude-reported 291-test subset and 22/22 frontend results apply to an earlier commit and remain author-reported only.
- Isolated logic checks performed in this session against copied implementations passed for: Binance inclusive and Bybit exclusive candle close conventions; interval alignment and gap rejection; all five sample analyst timeframes; analyst rejection of local-clock/wrong-symbol/stale evidence; and TTL-cache single-flight timeout. These are not repository pytest results and do not replace full integration tests.
- Found and corrected a regression-test fixture issue: hourly test candles now close at open time plus one hour minus one millisecond. Added a signal-route test that verifies the fresh trade request receives only the remaining aggregate deadline.
- The current Bybit adapter file was re-inspected after removing a transient duplicate tail; only one active definition remains for each adapter method.
- PR #88 remains unverified and must stay draft. Full FastAPI tests, exact-head frontend tests, compile checks, and real FastAPI BUY/SELL/HOLD route verification are still required.


## 2026-12-25 — PR #88 main synchronization checkpoint

- PR #88 code head before documentation-only sync: `d1e227647eef6f624214990586078b652911afb9`. The branch now includes current main ancestry; GitHub reports mergeable=true and PR remains draft.
- PR description corrected to remove stale test claims: the previously reported 291-test subset and 22/22 frontend results belong to an earlier commit, not this exact head.
- No Actions run was returned for the exact code head. The last observed workflow on a prior head failed without executed steps/logs.
- Isolated logic checks passed for candle interval/continuity rules, analyst evidence eligibility and TTLCache timeout behavior; these do not substitute for repository tests.
- Full backend pytest, all FastAPI-dependent tests, actual BUY/SELL/HOLD route tests, exact-head frontend tests and compile checks remain outstanding. Keep PR #88 draft; do not merge or deploy.


## 2026-12-25 — Latest exact-head CI result for Task A

- Latest PR #88 code head: `903fd727bdb916bf828913b0cba02d2cb2b8cf6e`; current branch head also contains documentation-only audit updates.
- Exact-head Actions run `51709687389` failed before any steps executed. The job record had zero steps and no retrievable logs. The reason for this specific run could not be retrieved; earlier runner failures had annotations indicating account payment/spending-limit restrictions.
- No test results can be claimed from this run. Full backend pytest, FastAPI route integration, exact-head frontend tests and compile checks remain outstanding.
- Isolated checks passed for candle interval/continuity, analyst eligibility, TTLCache single-flight timeout and Binance price float-range validation. These are not repository tests.
- The deadline flag now forces HOLD in the signal builder even if other evidence fields appear valid; a regression test covers it.
- Keep PR #88 draft. Do not merge or deploy until the full test gate and independent review pass.


## 2026-12-25 — Latest Task A code and CI checkpoint

- Latest PR #88 code head: `91e08d081a9ba730de340be1b5a63d6d76bd5d07`; current branch also contains documentation-only audit updates. PR remains draft and structurally mergeable.
- Added bounded Binance server-time cache-lock waiting so the caller's remaining deadline covers server-time cache-lock contention as well as the request gate and upstream HTTP call.
- Exact-head Actions run `51710218500` failed before any steps executed; the job had zero steps and no retrievable logs. No test result can be claimed.
- Isolated checks passed for candle close conventions, interval alignment/gap rejection, analyst evidence eligibility, TTLCache single-flight timeout, and Binance price float-range validation. These are not repository pytest results.
- Full backend pytest, FastAPI BUY/SELL/HOLD route integration, exact-head frontend tests and compile checks remain outstanding. Keep PR #88 draft; do not merge or deploy.


## 2026-12-25 — Manual Render and CI continuation checkpoint

- [x] Read-only Render log check: root page, CSS, JavaScript and health endpoint return HTTP 200.
- [x] Confirmed health endpoint is process health only; it does not verify live upstream data.
- [x] Confirmed deployed commit `b59541ace443f72e92504773c18f96427c7bc421` and main `31360f508b113958b7a7010fd2c3761efe1fe781` is 207 commits ahead.
- [x] Confirmed Render auto-deploy is disabled; no production deployment was triggered.
- [x] Confirmed latest main and PR #88 Actions attempts failed before runner allocation (`runner_id=0`, empty steps); these are not test execution results.
- [x] Manually inspected PR #88 deadline/cache protections; automated verification remains blocked.
- [ ] Owner checks GitHub Actions allowance/billing without authorizing paid spend.
- [ ] Run full exact-head PR #88 workflow when a runner is available.
- [ ] Complete independent review before merging PR #88.
- [ ] Continue Technical Analysis and Hourly Analysis audits.
- [ ] Resolve provider public-display licensing before public release.
- [ ] Obtain explicit approval before production deployment.

See `docs/research/MANUAL_CONTINUATION_AUDIT_2026-12-25.md`.


## Owner priority — homepage market-dashboard redesign (2026-12-25)
- [x] Inspect current homepage and reference direction; confirmed current homepage was only a workspace introduction and Top 100 data/price APIs already exist.
- [x] Create isolated branch `feat/homepage-market-dashboard-20261225` from main.
- [x] Replace homepage intro with dark mobile-first market dashboard layout.
- [x] Reuse existing Coinbase BTC/ETH latest-trade API and Top 100 market-cap API; no fabricated values or new provider.
- [x] Add source-aware Top 100 leader list and Top 100-scoped 24h gainers/losers; exclude known stablecoin tickers from mover lists.
- [x] Preserve timestamp/freshness and aggregated-not-live-verified disclaimers; add research/chart/search shortcuts.
- [x] Add frontend regression tests for homepage structure, live price labels and mobile CSS.
- [ ] Run exact-head CI (Node syntax, frontend regressions, full backend pytest).
- [ ] Review visual behavior on mobile Safari and desktop; verify API failure/empty/stale states.
- [ ] Update project record after exact CI results and prepare draft PR for owner review.
- [ ] Production deployment remains separately gated by explicit owner approval.

Implementation branch is draft work only; the live site is unchanged.


## PR #100 and CI runner status — 2026-12-25
- Draft PR #100 opened: https://github.com/subediujwal/crypto-live-data-network/pull/100 (head `87e1b21a83268c1081332842b4ef028d2a7650cd`, base main). It is not merged and production is unchanged.
- Exact-head Actions runs `51762760339` and `51762862028` completed as failure with job `steps: null`; run `51762892983` also initially failed with zero steps. These failures occurred before test execution. A retry of the latest run was queued as of this checkpoint (`job 160022169106`, status queued); recheck before reporting a final result.
- Therefore JavaScript syntax, frontend regression tests and full backend pytest are NOT VERIFIED. Do not infer pass/fail of source tests from a runner allocation failure.
- Browser validation on iPhone Safari/desktop and live endpoint verification remain pending. No deployment or merge.


## CI retry result — 2026-12-25
- Retry of run `51762892983` finished as failure; job `160022169106` again exposed `steps: null` / no executed steps. This confirms the run did not reach checkout, Node syntax validation, frontend tests or pytest. It is a GitHub runner/setup blocker, not a test assertion failure.
- Automated verification remains NOT VERIFIED. Request owner to inspect free GitHub Actions runner availability if this continues; no paid upgrade is authorized.


## Homepage coin-profile navigation audit — 2026-12-25
- Additional source review found a real integration mismatch: the primary CoinPaprika Top 100 uses slug-style provider IDs, while the existing `/asset/{id}` research page and CoinLore research endpoint require numeric CoinLore IDs. The initial homepage row click handler silently rejected slug IDs.
- Fixed in `app/web/app.js`: homepage row clicks now open a blank tab synchronously (to preserve the user gesture), resolve the exact ticker through the existing keyless CoinLore directory search, require a numeric matching CoinLore ID, and then navigate to the existing detailed research profile. If no exact match exists or search fails, the tab closes and the dashboard shows an explicit unavailable status. Numeric CoinLore fallback IDs continue to open directly.
- Added regression assertions in `tests/frontend_market_data.test.cjs` for the slug-to-numeric profile resolution and safe no-match handling.
- This improves best-effort navigation but does not guarantee every CoinPaprika asset has a CoinLore profile; unsupported assets must be reported unavailable, never silently misrouted.
- Source audit and tests are updated; automated execution is still blocked because Actions jobs terminate with runner ID 0 and zero steps.


## Latest verification checkpoint — 2026-12-25
- JavaScript parse check performed against the exact branch source using the available V8 parser: `app/web/app.js` syntax OK; `tests/frontend_market_data.test.cjs` syntax OK. This is syntax validation only, not test execution.
- Latest PR Actions run `51763429200` failed before starting a runner. Its job payload reports `runner_id: 0`, empty `runner_name`, and `steps: []`; no checkout/install/Node/pytest command ran. The blocker is runner provisioning/account-level GitHub Actions infrastructure, not a failing assertion.
- Source-level structural checks remain: 101 unique HTML IDs, 18 balanced section open/close pairs, CSS brace balance zero, existing Coinbase and Top 100 endpoint references, homepage bootstrap, and responsive theme selectors.
- Added a follow-up fix for CoinPaprika slug IDs: homepage coin rows resolve exact symbols to numeric CoinLore research IDs through the existing search endpoint before opening `/asset/{id}`; unmatched profiles are explicitly unavailable. Tests were added, but execution remains blocked.
- PR #100 remains draft and unmerged. No production deployment. Browser visual validation and real production endpoint checks remain outstanding.


## Homepage responsive visual refinement — 2026-12-25
- Updated `app/web/styles.css` with a scoped dark market-terminal visual system aligned with the user's CoinMarketCap/Binance/Kraken/Polymarket reference screenshots: dark top bar/search, high-contrast market cards, improved asset rows, dark gainers/losers panels, dark footer and mobile bottom navigation.
- Added phone-specific layout rules: two-column BTC/ETH live cards, full-width data-integrity strip, compact market leader rows, stacked movers, responsive research actions, safe-area bottom navigation, and narrow-screen adjustments down to 380px.
- All overrides are scoped to `body:not([data-view])`; the existing individual research views retain their separate styling.
- Added a frontend regression test for the dark homepage shell and mobile breakpoints.
- Verification: `app/web/app.js` and `tests/frontend_market_data.test.cjs` parse successfully; CSS braces balanced (560/560); HTML has 101 unique IDs. This is static/syntax verification only. GitHub Actions test execution remains blocked by the previously recorded runner provisioning issue; no browser screenshot test was performed.


### Homepage market-data integrity follow-up — 2026-12-25
- [x] Fix homepage numeric coercion that displayed null 24h changes as 0.00%.
- [x] Exclude assets with missing/empty/non-finite prices from homepage leader and mover rendering.
- [x] Use one validated 24h-change parser for display, mover eligibility and sorting.
- [x] Add regression coverage for missing change, missing price, stablecoin exclusion and positive/negative movers.
- [ ] Execute the focused frontend test and full repository test suite on the exact updated branch head.
- [ ] Complete iPhone Safari/desktop browser visual verification and production endpoint smoke checks after owner-approved release.
- [ ] Keep PR #100 draft; production remains unchanged pending explicit owner approval.


## Exact-head CI result after homepage integrity follow-up — 2026-12-25
- Updated feature head: 71ed79b8f58bb76b6d557bf9581250e3c5cf23f1.
- Push workflow run 51766064172 completed as failure; its job 160032180353 has steps=null and no runner execution. No dependency installation, JavaScript syntax check, frontend test or backend pytest ran.
- This is another runner provisioning/infrastructure failure, not a code test failure. Exact-head automated verification remains NOT VERIFIED.
- Do not spend money or upgrade Actions. Keep PR #100 draft and production unchanged until the owner approves release and CI can execute.


- Follow-up exact-head push run 51766162647 on commit 19ff69b2351881a6d17bd70a643b09998dd31a09 also terminated before runner allocation; job 160032497461 returned steps=null. No commands ran. Automated tests remain NOT VERIFIED.


## 2026-12-25 — Homepage dashboard release (owner-authorized)
- Owner explicitly authorized merging PR #100 and deploying to the original production URL: https://crypto-live-data-network-api.onrender.com/.
- Confirmed repository: subediujwal/crypto-live-data-network; PR #100 (feat: redesign homepage as dark crypto market dashboard) was marked ready and squash-merged successfully.
- Merge commit: 5d40f46b5c4d5525d1bfde9d41b88ff7fb0c5b6d. The exact merged commit was checked out by the original Render service from branch main.
- Original Render service: srv-dcme15bl550s738dak50; autoDeploy remains disabled. Manually triggered deploy dep-dcn3tv56e07s73eoa8lg. Render build succeeded and deploy status is live; deploy-ended event reports succeeded at 2026-12-25T10:02:15Z.
- Release contents: responsive dark market-dashboard homepage, Coinbase BTC/ETH latest-trade cards, source-labelled Top 100 market leaders and movers, explicit freshness/provenance, coin profile navigation, and nullable price/change integrity handling.
- Verification limitation: GitHub Actions exact-head run 51766287625 failed before runner allocation; job 160032903888 has steps=null. Automated tests were NOT executed and must not be reported as passed. Prior source-level syntax/static checks remain the only local verification.
- Post-deploy discrepancy requiring follow-up: the web retrieval inspection of the public root URL still returned the previous research-first homepage content even after Render reported the new commit live. This may be retrieval/cache staleness, but end-user browser rendering has not yet been independently confirmed. Ask owner to hard-refresh / use a private tab and capture screenshot if old view persists; then inspect actual response/cache/static asset paths before further changes.
- Do not redeploy for documentation-only commits; Render autoDeploy is off. Do not modify the separate New-research repository.


## 2026-12-25 — Site-wide dark theme
- [x] Audited the active `main` branch and confirmed the dark theme was limited to the homepage (`body:not([data-view])`); secondary workspaces and individual coin profiles retained light surfaces.
- [x] Added a shared dark palette and consistent dark surfaces, typography, borders, controls, tables, overlays, menus, research cards, Futures panels, signal panels, chart panels, profile cards, footer and mobile navigation for all `body[data-view]` views.
- [x] Preserved the homepage's existing dark market-terminal styling and existing layout/behavior.
- [x] Updated custom candlestick chart grid and axis-label colors for dark backgrounds.
- [x] Added cache-busting versions for the stylesheet and JavaScript so browsers request the updated theme assets.
- [x] Added `tests/test_site_wide_dark_theme.py` static regression checks for dark styles across key views and cache busting.
- [ ] Execute focused and full test suites on this branch; automated Actions runner provisioning has previously failed before tests start.
- [ ] Perform desktop and iPhone Safari visual checks across all resource views and standalone coin profiles.
- [ ] Merge/release and verify the deployed asset responses only after CI/static checks and the required release approval. Render auto-deploy is disabled; no deployment is implied by this branch.


## 2026-12-25 — Site-wide dark theme CI checkpoint
- Draft PR #106: https://github.com/subediujwal/crypto-live-data-network/pull/106; feature head `5aa365e80e839f35d0ff01353fb3ea587e4641fa`.
- GitHub Actions run `51786824034` failed before runner allocation. Job `160098773306` reports `runner_id: 0`, empty runner name and `steps: []`; no checkout, dependency installation, JavaScript check or pytest command ran.
- A second PR-triggered run `51786854769` was queued at the latest check; its job `160098872388` had not started. Recheck before drawing any CI conclusion.
- This is infrastructure/setup failure, not a failed test assertion. Automated test execution remains NOT VERIFIED.
- Static source audit passed: CSS braces balance to zero with no premature close; shared dark selectors are present for coin profiles, Futures, signal summaries, tables and mobile navigation; old light chart grid/axis colors are absent; both stylesheet and JavaScript references use the new cache-busting token.
- No browser/device visual verification, merge or production deployment has occurred. Render auto-deploy remains disabled.


## 2026-12-25 — Follow-up CI retry result
- Re-ran the failed job for workflow run `51786905933` (attempt 2). It again completed as `failure` at `12:47:17Z` with no job steps and no log URL; the workflow job record has `steps: null` / no runner assignment. This confirms the test process never reached checkout or execution.
- Focused static inspection additionally confirmed the SPA sets `document.body.dataset.view=id` for resource sections, coin-profile routes set `coin-research`, and chart routes set `chart`; the shared dark CSS therefore activates on these views. Homepage retains its existing dark styling when the view attribute is absent.
- The live Render API service is `crypto-live-data-network-api` (`srv-dcme15bl550s738dak50`), on `main`, with automatic deploy disabled. Its latest live deploy is still `dep-dcn40vkipgvc73b8d8ng` from commit `fe0e4c9f3ac26c994134b22fe3b05c64f7eb9c11`; no dark-theme release has been made.
- Remaining external blocker: GitHub-hosted runner allocation for this repository. Required help: restore/enable available GitHub Actions runner capacity (or provide an approved free runner). Until then, full automated tests cannot be honestly marked passed. Production release also remains pending its explicit approval gate.


## 2026-12-25 — Independent static audit after owner authorization
- Re-fetched PR #106 head files directly from the feature branch and ran an independent source-content audit through the connected GitHub tooling.
- Eight checks passed: CSS brace/comment/string balance; dark root palette and `body[data-view]` activation; key coin research/Futures/signals/table/mobile-nav selectors; dark controls/menus/footer surfaces; stylesheet cache token; JavaScript cache token; dark candlestick grid/axis colors with obsolete light colors absent; regression test file and expected test functions present.
- This is a static source audit only. It does not execute pytest, parse/execute the complete application JavaScript, or verify rendered browser appearance.
- Latest exact-head Actions run `51787430189` remains failed. Its only job `160100704013` has `steps: null` and `logs_url: null`; no runner was assigned and no test commands ran. Re-running cannot repair GitHub's runner provisioning from this connected access.
- A direct repository clone attempt from the available execution environment also failed because outbound DNS/network access to GitHub is unavailable. No paid runner, paid service, or new resource was created.
- PR #106 remains draft and unmerged. Production remains on the prior `main` deployment; no production deploy was triggered. Desktop/iPhone visual verification remains pending.
- Next safe action: obtain functioning free CI execution or a local checkout/runtime with repository access, run focused and full tests, then review visual output. Do not mark automated tests or visual verification complete based on this static audit.


## 2026-12-25 — Site-wide dark theme production release
- [x] PR #106 was marked ready and squash-merged into `main`; merge commit: `f36c456d9daba2ee373a981953fba6f6c0f85a5e`.
- [x] Owner explicitly authorized making the dark theme visible on the production website; Render deployment was triggered for the existing free web service `crypto-live-data-network-api`.
- [x] Render deploy `dep-dcn6puks728c73dd8d2g` checked out the exact merge commit, completed the Python build successfully, started Uvicorn, passed Render deployment readiness, and reached terminal status `live` at 2026-12-25 13:18:26 UTC.
- [x] Confirmed Render deploy history now identifies this commit as the latest live deployment; previous live deployment was deactivated. No paid resources were created and auto-deploy remains off.
- [ ] End-user browser verification of the rendered dark theme and fingerprinted CSS/JS responses is still pending. The available web retrieval client cannot access this Render host; ask owner to open the site and hard-refresh once, then inspect Render request logs for the new asset URLs if further proof is needed.
- [ ] GitHub Actions runner allocation remains unavailable; automated pytest/CI checks were not executed. Eight independent source-level static checks passed earlier, but must not be represented as automated tests.
- Note: production release was intentionally made at the owner's explicit request despite the disclosed CI and browser-visual verification gaps.

## Merge sequencing note — research scanner

PRs #117/#118/#119 overlap PR #121 across `app/main.py`, exchange adapters, candle validation, tests, publisher or schedule. #118 is stacked on `fix/technical-analysis-server-time`; #117/#119 are based on an older main SHA; #121 is based on current main. Do not merge or retarget any of them until runner allocation, exact-head tests and live API verification are resolved. See `docs/research/RESEARCH_SCAN_RELIABILITY_AUDIT_2026-12-25.md` for the path-level overlap and recommended sequence.


## Latest scanner verification — 2026-12-25 16:22 UTC

Supersedes the earlier 25-test local checkpoint: the isolated copied-source harness now reports **32 passed in 0.17s** after publisher fallback-provenance, candle sample-count, permanent restriction (403/418/451), and transient HTTP 500 retry tests were included. This is not the full repository suite or exact-head CI.

Latest PR #121 head at this checkpoint: `91557fb1fad21fb3b780d36aa27cc9e94aa71698`. Exact-head Actions still fails before steps with runner/group ID 0, empty names and `steps=[]` (run `51813542497` on previous code head `d27c015a3682fc29a02ec7b6e7da2268ce6c1382`; latest DNS/log path also blocks live verification).

Direct DNS resolution failed for the Render API host, Binance `data-api.binance.vision`, and Bybit `api.bybit.com`. Web retrieval also could not open the research-summary and exchange-time URLs. This proves only this execution environment cannot reach them, not that the services are down.

Issue #120 remains open. Current five-symbol scans remain unverified; main's workflow remains manual-dispatch-only; cron is only on PR #121. Production stays on the previous live commit, with auto-deploy disabled and no deployment performed.


## Production Binance HTTP 418 audit — 2026-12-25

The owner subsequently verified the live Render UI for all five configured symbols across 1h/4h/1d: all five returned Binance HTTP 418, zero completed candles, no source and suppressed fallback. Coinbase BTC/ETH spot observations were fresh at the time of the owner audit; Bybit direct Render endpoints remain unverified. This supersedes the earlier uncertainty about whether the provider-side status was 418 vs 429, while preserving that no raw JSON endpoint response was independently captured here.

PR #121 now proposes independent Bybit Spot failover after Binance 418, with Binance held in its shared IP-ban cooldown and a fresh same-venue Bybit trade required. It does not retry or proxy Binance. Binance 403/429/451 remain fail-closed. Added tests cover the research-summary and multi-timeframe 418 failover paths, but they have not executed successfully. Latest exact-head Actions run 51815070689 / job 160188751844 still failed before runner allocation (runner_id=0, no steps).

See `docs/research/RESEARCH_SCAN_FINAL_AUDIT_2026-12-25.md`. Main's workflow remains manual-only; cron is present only on draft PR #121. No production deployment has occurred; auto-deploy is disabled.

## Independent reinspection checkpoint — 2026-12-25 16:45 UTC

- Repository boundary revalidated: all reads and writes in this checkpoint were confined to `subediujwal/crypto-live-data-network`.
- Current PR #121 head after the Retry-After preservation follow-up: `e852a07e451d85adb4d91d66d9b4ceaa108111f1`; base `main` at `282f053f0bda7e2165098d3f7e3a5e411cd3bb6a`. PR #121 remains open, draft, and unmerged.
- Four source/test commits on the PR branch: Binance adapter `c66c94d73aacc8b3ed7197b2aaa25959ba35afd4`; Bybit adapter `09fd13bef813cd809ce91c3151a55a3f68b4d098`; Binance HTTP-date regression `dfd57eb94b9e2c245941da2953a46e9a860a4d92`; Bybit HTTP-date regression `e852a07e451d85adb4d91d66d9b4ceaa108111f1`.
- Independent code review found that the adapters used the original Retry-After value to calculate the monotonic cooldown but re-emitted a normalized seconds value on the first upstream failure. This discarded the exact upstream HTTP-date representation. The first error now preserves the original Retry-After header verbatim; the adapter still enforces the parsed full cooldown internally, and later blocked requests report the remaining seconds. This change is applied to Binance and Bybit.
- Two regression tests were added: HTTP-date Retry-After is preserved exactly, and a second endpoint is blocked locally without another upstream request while the shared cooldown is active. These tests are **added but not executed**.
- Exact prior-head Actions run `51816291906` for commit `9d8589a61965522fba55534253657935c3edc2fd` completed as failure; job `160192656617` had `steps: null` and `logs_url: null`. No test command ran. A new exact-head Actions run `51816544525` for `e852a07e451d85adb4d91d66d9b4ceaa108111f1` was queued at this checkpoint; its outcome must be rechecked before any test claim. The available GitHub connection did not expose the top-level failure annotation or repository Actions billing/settings details.
- Read-only Render inspection reconfirmed service `srv-dcme15bl550s738dak50` is Free, Singapore, on `main`, with auto-deploy disabled. Latest live deploy `dep-dcn6puks728c73dd8d2g` is on commit `f36c456d9daba2ee373a981953fba6f6c0f85a5e`, status `live`. No production deployment or provider request was initiated.
- Render's returned seven-day log query contained no `/api/v1/research/summary/*` request records and no error-level application records; returned application traffic consisted of repeated health-check requests. This is not evidence of successful market-data research. Health checks do not prove exchange connectivity.
- Owner-supplied live UI evidence remains the only production symbol evidence in this audit: Binance HTTP 418 and zero completed candles for BTCUSDT, ETHUSDT, BNBUSDT, XRPUSDT and SOLUSDT across 1h/4h/1d, with fallback suppressed. Coinbase BTC/ETH spot observations were live at the owner's observation time, but do not establish the required OHLCV coverage. Bybit Spot candle/trade availability from Render remains **unverified for all five symbols**. The available external retrieval path could not open Bybit's public time endpoint; this is a tooling/access limitation, not proof that Bybit is down.
- Main's `.github/workflows/hourly-research.yml` remains manual-only. The PR branch has cron `17 * * * *`, a concurrency group with `cancel-in-progress: false`, and a 35-minute job timeout. No scheduled run on `main` has been verified. The GitHub Tests workflow is enabled, but runner allocation is still unresolved.
- No merge, production deployment, paid resource, secret operation, IP rotation, or trade occurred. Keep Issue #120 and PR #121 open. Production remains unchanged.



## CI terminal result follow-up — 2026-12-25 16:46 UTC

- The queued exact-head PR Actions run `51816597719` for commit `f5af8f7fbc1cdfbb06f252806ca3073df8f49a1d` has now completed as `failure`. Job `160193648147` returned an empty step list; the job-log download returned `BlobNotFound`. No checkout, dependency installation, syntax check, pytest, or frontend test step executed.
- The exact code/test-head run `51816544525` for `e852a07e451d85adb4d91d66d9b4ceaa108111f1` also failed with `steps: null`, `logs_url: null`; no test command executed. The failure is a pre-execution runner/provisioning blocker, not a test assertion failure. The connected GitHub tools do not expose a top-level failure annotation or the repository's Actions billing/runner eligibility settings, so the account-level cause remains unknown.
- Therefore the full suite and the two newly added HTTP-date Retry-After regressions remain **NOT EXECUTED / NOT VERIFIED**. Do not report any test pass for this PR head.
- The current branch is still a draft PR and production remains on the previously recorded Render deploy. No deployment or merge is authorized by this checkpoint.



## Runner investigation follow-up — 2026-12-25 16:46 UTC

- Latest PR branch head at this checkpoint: `de5d2b3706ec2a54bd87795f8d60076060c74a11`. Its Actions run `51816725926` failed; job `160194038763` has an empty steps list, `logs_url: null`, and the job-log endpoint returns `BlobNotFound`. No test step executed. This matches the repeated pre-execution failures on the preceding PR commits, including run `51816597719`.
- GitHub's official public status page currently reports **All Systems Operational** and no incident for 25 December 2026: https://www.githubstatus.com/ . This makes a published platform-wide Actions incident unsupported by the available evidence; it does not exclude an account-specific or isolated runner provisioning restriction.
- The workflow requests `runs-on: ubuntu-latest` (GitHub-hosted). The runner-version deprecation documentation/API found during research is specifically for **self-hosted runners**; it does not establish that a self-hosted runner-version expiry explains this repository's hosted-runner failures. Do not treat the Reddit claim about runner v2.337.0 as a confirmed cause.
- The connected GitHub integration cannot read the private run's top-level UI annotation or account-level Billing/Actions settings. Owner action required: open run `51816725926` in GitHub Actions and inspect the run/job Summary annotations; then inspect the personal account's Actions usage/budget/payment status and repository Actions policy. Do not raise spending limits or enable paid usage. If the annotation gives no cause and account settings look normal, contact GitHub Support with runs `51816725926`, `51816597719`, job IDs `160194038763` and `160193648147`, the empty steps lists, missing log blobs, and UTC timestamps.
- Until this is resolved, no full backend/frontend test suite can be claimed as executed. PR #121 remains draft/unmerged; no deployment has occurred.



## Provider eligibility gate — 2026-12-25

- [ ] Bybit public Spot use from the Singapore-hosted Render service confirmed permitted; no live requests have been made because the official restricted-jurisdiction list includes Singapore.
- [ ] Coinbase personal/research use through ChatGPT confirmed permitted; public coverage is documented for BTC/USDT, ETH/USDT, XRP/USDT and SOL/USDT, but not BNB/USDT in the current top-pair listing. BNB/USD is not a quote-equivalent substitute without an explicit conversion model.
- [ ] Kraken public-data use and Singapore hosting eligibility confirmed; official coverage lists all five requested USDT pairs and OHLC 1h/4h/1d, but no Render request has been made and Kraken states it is not licensed/regulated in Singapore.
- [ ] Select and implement only a provider whose terms permit this private non-commercial ChatGPT research use; verify source attribution, timestamps, candles and same-venue trades from Render after deployment approval.

No provider is production-verified until all four gates above are evidenced. Public API reachability alone is not a data licence.

## Autonomous mission checkpoint — 2026-12-25 16:52 UTC

### Binance 418 and exchange-request handling
- The owner-supplied evidence remains the only confirmed production 418 capture in this audit: Binance returned HTTP 418 for BTCUSDT, ETHUSDT, BNBUSDT, XRPUSDT and SOLUSDT across 1h/4h/1d, with zero completed candles and no fallback used. This is an IP-ban response, not successful market data. Binance's current Spot API documentation describes 418 as an IP auto-ban after continued requests without backing off from 429; it documents temporary ban windows of two minutes to three days and Retry-After as seconds until the ban expires. The triggering 429 sequence and exact egress IP were not captured here; do not infer more than the 418 response proves. See https://developers.binance.com/docs/binance-spot-api-docs/rest-api/general-api-information.
- The Binance adapter's one-process shared lock/cooldown covers all Binance endpoints and concurrent threads in the Render API process (the current service is one instance with the default single-process uvicorn app.main:app start command). It honors raw Retry-After seconds or HTTP-date and uses a conservative 259200-second cooldown when a 418 omits the header. It does not rotate addresses or retry a provider while the in-process cooldown is active. Important residual limitation: the cooldown is in memory and is reset by process restart; no persistent/free state store is attached. Do not claim restart-durable ban enforcement until a no-cost durable state mechanism exists.
- Binance and Bybit HTTP error-body capture now preserves valid JSON or full plain-text body up to 64 KiB and flags larger bodies as truncated; raw Retry-After is retained separately. The upstream error body is no longer silently reduced to a 1 KiB excerpt for ordinary-sized text responses. This code and its new tests are not yet executed.

### Multi-timeframe and signal correctness changes
- app/main.py now obtains exchange-server time before trusting Binance candles; on Binance 418 it makes no further Binance candle requests in that scan and attempts independently attributed Bybit Spot candles. Each timeframe validates venue/symbol/interval identity, requested versus actual count, timezone-aware server/receipt time, source age, interval alignment, continuity, OHLCV integrity, venue-specific close-time convention/finality, future timestamps and latest completed-candle age. Each successful timeframe reports its source, counts, latest completed candle and age, and cache status.
- Cache residence time is added to server and candle ages. Expired entries are invalidated and refreshed once; stale results are not promoted to fresh. Per-timeframe analysis failures remain partial/unavailable rows rather than aborting all other timeframe results. If timeframes use mixed venues, their provenance is explicit; a single-venue trade is not attached to mixed candle sources.
- app/analysis/market_signal.py now emits the actual selected venue in the signal's root exchange field rather than hard-coding Binance. Same-venue trade validation requires matching venue/symbol, a fresh event timestamp and receipt timestamp, consistent reported age, positive finite price/size.
- Regression tests were added/updated for no Binance candle call after 418, Bybit-only fallback attribution, discontinuous Bybit candles, exchange-server-time failure, per-timeframe deadlines/partial outcomes, signal exchange identity, and full bounded Binance/Bybit HTTP error bodies. They are additions only until executed by CI or a permitted local test environment.

### Provider suitability and restrictions
- Bybit V5 Spot documentation defines public /v5/market/kline and /v5/market/recent-trade endpoints, but no HTTP status, API error code, candles or trades were obtained for any of the five symbols from Render in this audit. Direct Bybit API access through the available web/container network was also inaccessible; this is not evidence of an API outage. The current Bybit service-restricted-jurisdiction notice lists Singapore as excluded for Bybit services/products. Render runs this API in Singapore. Treat Bybit as not cleared for production use from this runtime pending written clarification from Bybit that this specific public read-only market-data use from the Render Singapore region is permitted. Do not use routing/proxies to evade a regional restriction. See https://www.bybit.com/en/help-center/article/Service-Restricted-Countries/trade/spot and https://bybit-exchange.github.io/docs/v5/market/kline.
- Coinbase's public Advanced Trade endpoints can technically provide 1h/4h/1d candles and timestamped trades for products that are actually listed, but the existing adapter is not wired into the five-symbol research fallback. Current listing research supports four USDT products (BTC, ETH, XRP, SOL) but not BNB/USDT; do not assume BNB/USD is equivalent to BNB/USDT. Coinbase Market Data Terms restrict redistribution/dissemination to third parties without written consent. The intended flow to ChatGPT and the public API's access model require permission/terms clarification before enabling Coinbase as a source. Existing owner evidence for Coinbase BTC/ETH is spot observation only, not five-pair multi-timeframe coverage.
- OKX documents unauthenticated public Spot candle/trade endpoints and rate limits, but its API Agreement restricts market data to personal non-commercial use and forbids making it available to third parties without prior written consent; no OKX integration or live test is authorized on the available evidence. Kraken's current adapter returns an unverified ticker snapshot only, not an event-time trade plus validated 1h/4h/1d OHLCV series, so it is not a valid substitute yet.
- Provider policy references: https://www.coinbase.com/legal/market_data ; https://www.okx.com/en-sg/help/okx-api-agreement ; https://www.okx.com/docs-v5/en/ ; https://docs-legacy.kraken.com/api/docs/guides/global-intro/.

### CI, scheduling and production
- Latest code/test head in this checkpoint: 91376d2dcf18cf610e267744326a217699397983. Latest Actions run for that head: 51817376983; job 160196118588 concluded failure with an empty steps list, and fetching its log returned BlobNotFound. No checkout, install, Python tests or frontend tests ran. This is a pre-runner execution blocker, not a failing test suite and not a pass. The Actions connection cannot read the top-level Summary annotation or account billing/usage settings. Owner action: inspect run 51817376983 in the GitHub UI for the exact allocation annotation and review account/repository Actions policy and usage; do not enable paid usage. If unexplained, contact GitHub Support with the run/job IDs and empty-step/log evidence.
- Main's workflow remains workflow_dispatch only. The PR branch declares 17 * * * * UTC plus workflow_dispatch, a single concurrency group with cancel-in-progress false, and a 35-minute job timeout. No scheduled run has executed on main; the cron is not active until merged to the default branch. Render has no Cron Job service in this workspace. Render Cron has a minimum charge and is not an acceptable free replacement under the project constraints.
- Render API service srv-dcme15bl550s738dak50 remains Free, Singapore, one instance, branch main, auto-deploy off, start command uvicorn app.main:app --host 0.0.0.0 --port $PORT. Latest live deploy remains dep-dcn6puks728c73dd8d2g at f36c456d9daba2ee373a981953fba6f6c0f85a5e. No deploy or provider test was triggered. Recent logs show health and Coinbase spot observations, not a fresh five-symbol research scan.
- The PR remains open and draft. Issue #120 remains open. Production is not verified by this branch and no production deployment was authorized.

**Disposition: NOT VERIFIED COMPLETE.** The branch has meaningful reliability hardening, but exact-head tests, Render Bybit/provider reachability and policy clearance, all 15 production symbol/timeframe results, a real hourly scheduled run, restart-durable Binance cooldown, and production verification remain outstanding.


## Provider access safety gate and latest CI evidence — 2026-12-25 16:58 UTC

- Added explicit environment opt-in: BYBIT_DATA_ACCESS_ENABLED defaults to false. Bybit ticker and candle HTTP routes return HTTP 503 with data_status=unavailable when disabled; the multi-timeframe and single-timeframe research paths do not call Bybit fallback while disabled. This is a fail-closed release guard because the Render service is in Singapore and Bybit's current restricted-jurisdiction notice lists Singapore as excluded. It must remain disabled until Bybit clarifies in writing that the specific public read-only market-data use from this runtime is permitted. No provider probe or routing workaround was performed.
- Disabled fallback responses preserve the Binance ban's Retry-After in the HTTP response header as well as the nested upstream diagnostic.
- Added unexecuted tests for disabled Bybit direct endpoints, disabled 418 fallback in multi-timeframe and single-timeframe summary paths, and Retry-After propagation. Existing Bybit positive-path tests explicitly enable the flag in test setup. No tests have yet run on this exact code.
- Latest code/test head: 10fca0c40a7b5a65a21f09b1c0736fcc4ac6cf51. GitHub Actions run 51818165502, job 160198654294: conclusion failure, no step metadata (steps=null), and the job log artifact is missing (BlobNotFound). The run API records the failure but does not expose the top-level runner-allocation annotation or account/repository Actions settings. This is a pre-test infrastructure failure; exact reason remains unverified. Owner action: open https://github.com/subediujwal/crypto-live-data-network/actions/runs/51818165502 and inspect Summary/Annotations plus repository/account Actions policy and capacity. Do not enable paid usage.
- This does not change deployment: the live Render service remains on main commit f36c456d9daba2ee373a981953fba6f6c0f85a5e, Free plan, Singapore, one process, auto-deploy disabled. The Bybit gate is not deployed and the production behavior is unchanged.
- Disposition remains NOT VERIFIED COMPLETE: no exact-head test pass, no 15-cell live production scan, no provider clearance or live Bybit verification, no verified hourly scheduled run, and no restart-durable Binance cooldown.


## Final provider-terms review and current PR-head CI — 2026-12-25 17:00 UTC

- Coinbase Market Data Terms (last updated August 7, 2026) expressly limit market-data use to personal/research purposes; absent prior express written consent they prohibit redistributing/displaying/disseminating Market Data or Derived Works to third parties, building an end-user application, and using any Market Data or Derived Work for the research, development or operation of AI technologies. Because this network is specifically designed to deliver market data to ChatGPT, Coinbase must not be activated as a fallback without explicit written approval covering that use. See https://www.coinbase.com/legal/market_data, especially sections 2, 3.2, 3.5.
- OKX API Agreement (published March 26, 2026; updated July 28, 2026) permits certain authorized AI-agent read access in section 3.4, but section 9.4 independently restricts market data: even public-endpoint data may not be published, redistributed, made available to third parties, or used to build/operate a market-data service or analytics platform without prior written consent. The planned ChatGPT-facing network therefore must not use OKX without explicit written approval. See https://www.okx.com/en-gb/help/okx-api-agreement, sections 3.4 and 9.4.
- This supersedes any earlier shorthand that described Coinbase/OKX only as redistribution caveats: the Coinbase AI-technology restriction is explicit; OKX's public-endpoint and third-party data restrictions remain applicable notwithstanding AI-agent read-access language.
- Current PR head after documentation changes: 84f9739f536f1b20d3228277119f5db7c76d828f (documentation-only commit after the latest code/test head 10fca0c40a7b5a65a21f09b1c0736fcc4ac6cf51). Latest branch-head Actions run: 51818275670, job 160199019413, failed with steps=null and no log blob (BlobNotFound). The same code/test-head run 51818165502 was retried as attempt 2; it again failed before any step, job 160199101319, with no log blob. No tests were executed.
- Owner action remains: inspect run 51818275670 in the GitHub UI for Summary/Annotations and Actions account/repository policy/capacity; inspect the prior retry 51818165502 if useful. Do not enable paid usage. Exact runner/provisioning cause is unverified by the connector.


## Coinbase and Bybit access policy — final code-path gate (2026-12-25)

- The ChatGPT-facing project must not silently use exchange market data where the provider terms prohibit AI-technology use or third-party redistribution. COINBASE_DATA_ACCESS_ENABLED is now false by default; Coinbase recent-trade and candle endpoints return HTTP 503/unavailable when disabled. The private analyst endpoint will not schedule Coinbase trade requests unless the flag is explicitly enabled. This addresses Coinbase Market Data Terms sections 2, 3.2 and 3.5, which prohibit third-party display/redistribution and use related to AI-technology research/development/operation absent prior written permission.
- BYBIT_DATA_ACCESS_ENABLED remains false by default; direct Bybit Spot routes and research fallback remain fail-closed. The analyst endpoint no longer schedules Bybit trade requests while disabled. Enabling either source requires appropriate written provider clearance and owner authorization for the exact use and runtime.
- /api/v1/data-quality now declares Coinbase and Bybit unavailable, access_enabled=false, live_verified=false, and an empty available-data list by default. This is a policy gate, not a claim that upstream exchanges are technically offline.
- Added/updated tests for disabled Coinbase/Bybit direct routes, access flags, analyst trade-source omission, and existing positive-path tests now explicitly opt in to test adapters. These tests are added but remain unexecuted because GitHub Actions jobs continue to fail before any step and no local project checkout is available.
- Latest code commits: cd41ae75e118aa978b77bcc677d9732cce13ca07 (main provider gates and analyst scheduling); c898c93403c26e4029d226810ef0802e9a51eba1 (analyst gate test); 84d7f72881af62e7169943ffe69c524563947d17 and 8bcbe8a8dc797f2993e9d70f7e25490adcb52cfe (route/data-quality/default tests and stray EOF literal cleanup); 60eb4173568e38053eb09ac56074081f78e05e69 (deterministic disabled-default test).
- Bybit and Coinbase are not valid production fallback providers at this stage. No provider has been live-verified from Render for this five-symbol 1h/4h/1d use and cleared under the applicable provider terms. Do not turn on either flag without written permission.


## Latest branch verification — provider gates and Actions state (2026-12-25 17:06 UTC)

- The access-control gate now covers every exchange-specific call path identified in app/main.py: Bybit ticker and kline routes, Bybit multi-/single-timeframe fallback, Bybit analyst trade observations, Coinbase recent-trade and candle routes, and Coinbase analyst observations. BYBIT_DATA_ACCESS_ENABLED and COINBASE_DATA_ACCESS_ENABLED both default false. The analyst response reports disabled provider trade sources. /api/v1/data-quality calls the two sources unavailable with access_enabled=false and live_verified=false by default. The public endpoints fail with HTTP 503 rather than making a prohibited upstream request. Direct/analyst endpoint regression tests were added; tests were not executed.
- The current PR head at the time of this verification was fc0c2287c3d364d4c9f205fdcfc663f584769c77. Actions run 51819099943 on the branch head failed, job 160201603838 had steps=[] and no job log (BlobNotFound). Actions run 51818992973 for code/test commit 60eb4173568e38053eb09ac56074081f78e05e69 also failed, job 160201266772 had steps=[] and no job log. No tests ran. The connector does not expose the top-level runner annotation or account/repository Actions capacity/policy. Do not claim a specific underlying infrastructure cause without owner-side GitHub UI evidence.
- The main hourly workflow is confirmed to be workflow_dispatch only. The feature-branch hourly workflow declares 17 * * * * UTC, concurrency group hourly-market-research with cancel-in-progress=false, a 35-minute timeout, and publishes diagnostic latest/history before marking an incomplete run unsuccessful. last-successful.json is only updated when the five-symbol report is completed/fresh. However, the cron is not active on main and no scheduled run is verified.
- Production remains the prior Render main deployment f36c456d9daba2ee373a981953fba6f6c0f85a5e; Free plan, Singapore, one instance, autoDeploy=no. OpenAPI and /api/v1/data-quality were not fetchable via the available HTTP inspection tool. No market research endpoint was probed in production to avoid another Binance request while the historical 418 condition remains unresolved and to avoid any unapproved Bybit/Coinbase use. No deployment was made.
- The five-symbol evidence remains owner-supplied historical evidence only: BTCUSDT, ETHUSDT, BNBUSDT, XRPUSDT and SOLUSDT each returned Binance HTTP 418 for 1h/4h/1d, zero completed candles, fallback suppressed, no latest completed candle, no measurable candle age, and no verified recent-trade timestamp in that snapshot. The requested candle count was not included in the supplied evidence. All 15 cells remain production-unavailable/unverified; this is not a new live probe.
- No provider is currently both verified live from Render for this use and cleared by terms for the ChatGPT-facing data flow. Bybit remains disabled pending written clearance for Singapore runtime. Coinbase remains disabled pending written AI-use permission. OKX remains unsuitable pending written third-party data-service permission. Kraken's adapter still lacks validated candles plus event-time trade coverage. The Binance cooldown is in-process memory and resets on restart.

**Disposition: NOT VERIFIED COMPLETE.** Keep PR #121 draft/open and Issue #120 open. Owner actions: inspect GitHub Actions run 51819099943 Summary/Annotations and Actions settings without enabling paid usage; obtain written permission/clarification from any proposed provider; resolve the no-cost restart-durable Binance cooldown strategy; restore exact-head test execution; then verify all 15 live production cells and an actual hourly scheduled run before declaring done.


## Final exact-head CI confirmation — 2026-12-25 17:07 UTC

Final consistency read confirmed PR #121 remained open/draft at head 5de209207d02612932f1670189c1ff9bfb33b8bc. Actions run 51819248003 for that exact head failed; job 160202077512 has steps=[] and job log retrieval returns BlobNotFound. No test process executed. This is the latest verified CI result for the PR head at that time. The exact runner allocation cause remains unverified because the available GitHub connector does not expose the top-level Summary/Annotations or account/repository Actions allocation policy. Owner must inspect the GitHub UI run page before any CI diagnosis is called confirmed.


## Autonomous mission re-audit checkpoint — 2026-12-25 (latest available evidence)

**Disposition: NOT VERIFIED COMPLETE. No production deployment or provider probe was performed.**

### Fresh repository and PR state
- Repository scope remained exclusively `subediujwal/crypto-live-data-network`.
- Latest inspected PR #121 head: `5de209207d02612932f1670189c1ff9bfb33b8bc`; this head is a documentation-only handoff update. PR #121 remains open and draft; Issue #120 remains open.
- Latest recorded code/test changes include explicit default-off gates for Bybit and Coinbase, with the gates applied to direct routes, fallback paths, analyst trade requests and data-quality reporting. Both providers report unavailable rather than silently making requests unless separately authorized and enabled.
- Production main remains behind the feature branch. The current main commit is `f68c0899146cceadf22e15695b90d58fb5ed0d92`; the Render live deploy remains `dep-dcn6puks728c73dd8d2g` / `f36c456d9daba2ee373a981953fba6f6c0f85a5e`. Render service is Free, Singapore, one instance, branch `main`, auto-deploy disabled.

### Exact-head CI and local execution
- Exact-head workflow run `51819248003` was re-run once during this re-audit. The rerun again completed as failure before any job step: job `160205718322`, `steps=null`, no downloadable job logs. **No tests ran; this is not a test failure and not a test pass.**
- The GitHub connector does not expose the top-level Actions Summary/Annotations or account/repository runner-capacity policy. The underlying runner-allocation cause is therefore still unverified. Do not enable paid usage.
- A read-only local `git clone` attempt from the available execution environment failed because `github.com` could not be resolved. No project checkout was available for local pytest execution.
- Test additions remain **IMPLEMENTED BUT NOT TESTED**. Full backend/frontend suite and exact-head test pass remain blocked.

### Production and provider evidence
- Render service metadata and deploy history were rechecked. Filtered Render research-request logs returned no research-summary requests in the available window; the available application logs contain historical hourly research 503 responses from 2026-12-24 and ordinary health checks. No recent successful research scan is evidenced.
- No Binance market-data request was sent: the owner-supplied HTTP 418 ban evidence remains the latest explicit Binance evidence, and probing during an active/unknown ban window would be unsafe.
- No Bybit or Coinbase production probe was sent. The feature branch keeps both disabled by default: Bybit has an unresolved Singapore/jurisdiction permission issue; Coinbase's market-data terms do not clear this ChatGPT-facing AI use absent written permission. OKX also lacks required third-party market-data permission; Kraken does not currently provide the required validated candle plus event-time trade coverage.
- The Binance cooldown on the feature branch is shared within the running adapter/process, but it is in-memory and resets on process restart. A restart-durable no-cost shared store is not configured. This remains a critical limitation against the strict “never retry during an active ban” requirement after restarts.
- Historical owner-supplied evidence remains 5/5 symbols returning Binance HTTP 418 with zero completed candles for 1h/4h/1d. It is historical, not a current probe. Requested candle count, latest candle timestamp/age and same-venue recent-trade timestamps were not present in that supplied snapshot. Current production evidence remains 0/15 cells independently verified fresh.

### Scheduling
- `main` still has `workflow_dispatch` only. The feature branch declares `17 * * * *` UTC, concurrency group `hourly-market-research`, `cancel-in-progress: false`, and a 35-minute job timeout. GitHub scheduled workflows execute from the default branch; therefore the feature-branch cron is not an active production schedule until safely merged to main. No successful scheduled run is verified.
- Render Cron is not a permitted free replacement. No paid scheduler or external service was created.

### Current completion labels
- Binance 418 interpretation and fail-closed/cooldown code: **IMPLEMENTED BUT NOT TESTED** on PR branch; production main is not updated.
- Bybit/Coinbase safe default-off policy gates: **IMPLEMENTED BUT NOT TESTED**; neither provider is cleared/live-verified.
- Full automated test suite: **BLOCKED** before runner allocation; no tests executed on exact head.
- Five-symbol, 15-timeframe production scan: **BLOCKED / NOT PRODUCTION-VERIFIED** (0/15 fresh verified).
- Hourly schedule: **IMPLEMENTED BUT NOT PRODUCTION-VERIFIED** on feature branch; main remains manual-only.
- Restart-durable Binance cooldown: **BLOCKED** pending a permitted no-cost durable storage design.
- Production deployment: **NOT STARTED**; explicit owner approval is required and auto-deploy remains off.

### Exact owner actions needed to unblock
1. Inspect GitHub Actions run `51819248003` in the GitHub UI, including Summary/Annotations and account/repository Actions usage, policy and runner capacity. Do not enable paid usage.
2. Obtain written provider permission for the exact ChatGPT-facing data use and Singapore runtime before enabling Bybit, Coinbase or another source.
3. Decide/authorize a no-cost restart-durable cooldown mechanism, or accept a manual Binance re-enable procedure that prevents requests until the ban window has expired.
4. After a free runner is restored, run the full suite on the exact PR head; then verify provider access and all 15 production symbol/timeframe cells without probing a banned source or enabling uncleared providers.
5. Merge/activate hourly scheduling only after CI and review pass; verify an actual scheduled run. Request explicit production deployment approval separately.

No production state, secrets, paid resources, provider access flags, or trading functionality were changed in this checkpoint.



## Binance provider-terms gate — 2026-12-26
- The official Binance API Market Data Terms v1.0, updated 2026-12-04, cover API data including historical market data, order-book metrics and trade-flow data (section 2.1), as well as certain derived outputs (section 2.4). Section 3.3 says the API terms are additional to the CC BY-NC-SA license and that where both impose obligations the stricter obligation applies. Section 4.1 lists certain non-commercial research uses; section 4.3 separately prohibits several uses including hosting the datasets and derivative real-time/historical feeds. The combined wording requires written provider clarification for this hosted ChatGPT-facing service; this audit does not provide legal advice.
- Added `BINANCE_DATA_ACCESS_ENABLED=false` by default to the research feature branch. All Binance Spot and USD-M Futures direct routes, multi/single-timeframe analysis, signal and assistant research, hourly generation via summary, common cached analysis helper, and the private analyst report now fail closed with HTTP 503 before any Binance upstream request unless the flag is explicitly enabled.
- `/api/v1/data-quality` now reports Binance Spot and Futures as unavailable with `access_enabled=false` and no advertised data types while the flag is off. The provider flag is shown in `.env.example` and described in the README.
- The gate preserves adapter code and simulated/unit-test injection capability. A test-only pytest fixture enables the code paths for tests that use mocked adapters; dedicated policy-gate tests explicitly set the flag false and assert no upstream calls. No production environment variable was set.
- Official terms PDF: https://bin.bnbstatic.com/static/cms/cg08ou2ak0tn7mcplvfg/file/357e770240217327e18cb0709bffb5012253c00efaa7b52eb96add4d2fdb99c9.pdf
- Exact-head automated tests remain blocked by the previously recorded GitHub Actions runner allocation issue. These tests are authored but not executed in this session.


## 2026-12-26 — Binance source policy gate and exact-head CI checkpoint

- Feature branch: fix/research-scan-reliability; PR #121 remains draft and targets main. Latest PR head at this checkpoint: 4fd66ed464eb2c42c8bc2fef36a17fb303cf97a8. PR #129 remains a child repair PR targeting this feature branch; neither PR is merged.
- Official Binance API Market Data Terms v1.0 (updated 2026-12-04) include a separate hosting restriction in section 4.3 for datasets and derivative real-time/historical feeds. Because this hosted service would store/serve source-derived market data to ChatGPT, non-commercial intent is not treated as sufficient permission. Written clarification/permission is required before enabling. This is a conservative engineering gate, not legal advice.
- Added BINANCE_DATA_ACCESS_ENABLED=false as the application default and in .env.example. All Binance Spot direct routes, USD-M Futures research, multi-timeframe/signal research, single-timeframe summary, assistant HTML response, cached-analysis helper, hourly summary generation and private analyst path now fail closed with HTTP 503 before provider fetches. The private analyst route preserves its existing public-mode HTTP 403 check before the provider gate.
- /api/v1/data-quality reports Binance Spot and Futures as unavailable, with access_enabled=false and no available data categories while disabled. README and provider audit explain the gate. Bybit and Coinbase remain independent default-off gates.
- Added test-only tests/conftest.py enabling the flag only during pytest for existing mocked-adapter tests; new tests/test_binance_policy_gate.py explicitly sets it false and tests direct Spot/Futures routes, analysis/signal/assistant/analyst paths, HTTP 503s, no upstream calls/fallback, and data-quality metadata.
- Static call-site inspection found these adapter call groups: Futures route; Spot price, 24h stats, recent trade, candles; multi-timeframe server-time/candles; summary server-time/candles; common cached analysis helper. Each function/helper is now gated. This is source inspection, not runtime test evidence.
- Workflow push filters now include fix/** as well as main/feat branches. Exact-head PR run 51839128552 on 4fd66ed... completed failure before job steps; job 160265551081 has steps=null, no logs. No checkout, install, syntax check, pytest or frontend tests ran. Tests remain BLOCKED / NOT VERIFIED.
- No Binance/Bybit/Coinbase upstream probe, Render setting change, credential setup, paid resource, merge, deployment or trading action occurred. Current Render production remains on f36c456d9daba2ee373a981953fba6f6c0f85a5e and still does not contain these feature-branch gates; do not claim production is protected until an independently approved deployment.
- Remaining critical work: obtain written Binance hosting/AI-use clarification; restore free GitHub Actions runner allocation; run full exact-head tests; obtain Bybit/Coinbase written clearance if those feeds are needed; design a permitted independent source with 1h/4h/6h candles and fresh same-venue trades for all five symbols; resolve restart-durable ban cooldown; verify all 15 production symbol/timeframe cells and default-branch hourly publication only after permission/test/release gates.

Official terms: https://bin.bnbstatic.com/static/cms/cg08ou2ak0tn7mcplvfg/file/357e770240217327e18cb0709bffb5012253c00efaa7b52eb96add4d2fdb99c9.pdf


## 2026-12-26 — Provider terms comparison

Created docs/research/PROVIDER_DATA_LICENSE_REVIEW_2026-12-26.md. Official current terms/documentation reviewed for Binance, Coinbase, OKX, Gemini, Kraken and Bitstamp. No alternative exchange is cleared for hosted ChatGPT access. Kraken is the strongest technical candidate (public REST OHLC/trades and WebSocket trade-triggered ticker) but its current Global Terms require prior permission for other purposes and restrict third-party availability; seek written clearance at marketdata@kraken.com. Bitstamp needs written clarification at partners@bitstamp.net. Coinbase AI restrictions, OKX third-party market-data limits, and Gemini redistribution restrictions make them unsuitable without express agreements. No provider endpoints were probed and no new source enabled.


## 2026-12-26 — Trading signal timeframes aligned to 1h / 4h / 6h

- The user's established trading-analysis timeframe contract is 1h, 4h and 6h only. The public conditional signal had been using 1h/4h/1d; this mismatch is corrected in the feature branch.
- `app/analysis/market_signal.py` now requires TIMEFRAMES=(1h,4h,6h), validates 6h source-age tolerance using 21,600,000 ms, and uses 4h+6h structure votes. 4h remains the ATR/pivot and completed-candle activation reference; the report is still conditional research (not an execution instruction).
- `app/main.py` now requests 1h,4h,6h in `/api/v1/analysis/multi-timeframe/{symbol}` with the corresponding interval length map. The single-timeframe summary API still supports arbitrary fixed-duration intervals separately; the private five-timeframe analyst report remains a distinct broader research artifact and should not be used to make trading decisions against the user's 1h/4h/6h-only preference.
- Binance official Spot Kline documentation lists 6h as a supported interval: https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md. Bybit V5 Kline docs list interval 360 (six hours): https://bybit-exchange.github.io/docs/v5/market/kline. The existing Bybit adapter already maps 6h to 360 / 21,600 seconds.
- Tests updated: `tests/test_market_signal.py`, `tests/test_market_signal_api.py`; API fixtures now use 21,600,000 ms / 21,600 seconds, and a new regression confirms a daily candle cannot substitute for missing 6h evidence.
- Latest PR #121 head at this checkpoint: `dc01e4a0a5b8ff18b1459d39055be6cae56d6bd0`. Push run `51839798193` / job `160267687396` and PR run `51839801255` / job `160267696688` both failed before job steps with `steps=null` and no logs. No automated tests ran; exact-head verification remains BLOCKED / NOT VERIFIED.
- The Binance provider policy gate remains default-off, Bybit/Coinbase are not cleared, no exchange endpoint was called, and production remains unchanged. 6h interval support documentation establishes API capability only, not current source availability, permission or live data freshness.


## 2026-12-26 — Research summary restriction fallback hardening

- Production audit issue #131 identified that the single-timeframe AI research summary allowed Bybit fallback after a Binance 418 IP ban, even though the endpoint should not attempt a secondary provider after explicit access/rate restrictions.
- In `get_research_summary()`, Binance statuses 403, 418, 429 and 451 now return the source-specific HTTP response immediately with `fallback_attempted=false`; no Bybit candle request is made. This is fail-closed even when `BYBIT_DATA_ACCESS_ENABLED=true`. For non-restriction transient failures, existing fallback behavior still requires the separate Bybit flag and validates Bybit candle provenance before returning.
- Added parameterized regression `test_research_summary_never_falls_back_after_binance_restriction` covering 403/418/429/451; it patches Binance server-time acquisition to raise and asserts no Bybit adapter call, exact upstream status, and Retry-After forwarding.
- Latest PR #121 head: `5bda01c2088e505dd4c22d264a8a408b6e50de3a`. Push run `51840832783` / job `160270967759`; PR run `51840835530` / job `160270977283`. Both failed before steps (`steps=null`, no logs); no tests ran. This remains NOT VERIFIED.
- The outer Binance policy gate still defaults off; PR #121 remains draft/unmerged, and production is unchanged. No alternate provider was contacted and no live feed was requested.


## 2026-12-26 — GitHub Actions failure cause narrowed to account billing/usage

- The prior issue #112 comment records a check-run annotation on job `160247608766` (run `51833529047`): "The job was not started because recent account payments have failed or your spending limit needs to be increased."
- This supports an account billing / included-usage restriction rather than a repository YAML or test assertion failure. It does **not** distinguish a failed recent payment from an exhausted spending limit. Repository/account Actions administration and billing details are not available to this integration.
- Latest exact-head PR #121 jobs `160270967759` (run `51840832783`) and `160270977283` (run `51840835530`) both show `runner_id=0`, empty runner name, zero steps and no log URL. No checkout, package installation, Node syntax check, pytest or frontend tests executed.
- Required owner-side no-cost check: GitHub **Settings → Billing and plans** for payment status and Actions included usage/spending cap, plus repository **Settings → Actions → General** for enablement. Do not increase spending, change payment method, purchase runner minutes or create paid capacity without separate owner instruction.
- No local repository clone/runtime was available from this session; full test suite still BLOCKED / NOT VERIFIED. An authorized local runtime can run `python -m pip install -e ".[dev]"`, `node --check app/web/app.js`, `pytest -q`, and `node --test tests/frontend_market_data.test.cjs` at no additional runner cost.
