# Website Completion Master Checklist

## Active provider migration checkpoint — 2026-12-25

## 2026-12-25 — Top 100 partial-row and OHLC-volume correctness follow-up

- Top 100 adapter now validates every row's identity and rejects a malformed response rather than silently returning fewer than 100 assets. Valid rows preserve nulls and list missing rank, price, market cap, volume, 24h change and source timestamp fields.
- Top-level Top 100 response now reports partial aggregated status and a count of rows with missing fields; individual rows carry partial status and missing_fields. Dashboard renders PARTIAL · NOT LIVE-VERIFIED and names the missing fields.
- CoinGecko OHLC volume is null (not zero), and profile chart label is OHLC rather than OHLCV.
- Added deterministic adapter tests for partial Top 100 fields and malformed rows, plus frontend coverage for partial Top 100 display. These tests are not yet executed.
- Source/test commits: adapter 7083952a5fc61dcd2221bed2a20b47a35522f3bc; UI 3ebd8897c92a10fa95369973a7e1ca5d14d9f5a0; adapter tests 861e421539ed7d46ab49c7de2e1c672638adb457; UI tests 7883a20c6ce1956f0ed172b4c3436928eacc17e0.
- Latest branch head: 7883a20c6ce1956f0ed172b4c3436928eacc17e0. Actions run 51727916397 was queued with no runner assigned at the last check; earlier attempts in this series failed with runner_id=0 and zero steps. No tests can be claimed as run.


- [x] Replaced the legacy CoinLore/CoinPaprika directory route usage on the active feature branch with CoinGecko-backed directory and profile routes.
- [x] Migrated profile URL/API validation from numeric IDs to lowercase CoinGecko slugs.
- [x] Disabled legacy Top 10,000 API routes with HTTP 410; no automatic fallback to the retired provider.
- [x] Added explicit partial/unavailable status for missing market quote fields and profile quote sections.
- [x] Updated dashboard provider attribution and added visible partial-data warnings; missing values are not inferred.
- [x] Added regression tests for partial directory batches, unavailable market rows, partial profile quote fields, slug routing and UI labels.
- [ ] Exact-head backend and frontend tests remain unverified: Actions runs 51727509623 and 51727516520 failed before runner allocation (runner_id=0, zero steps). No test assertions ran.
- [ ] CoinGecko website display, API re-hosting and third-party AI-feed rights must be confirmed before public/ChatGPT data access. Attribution alone is not a redistribution licence; non-commercial intent alone is insufficient.
- [ ] Render API is still on main with auto-deploy disabled; no deployment/live verification has occurred.
- [ ] PR #90 remains draft and must not be merged/deployed until exact-head tests, independent review and provider-rights gate pass.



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
- [x] The heavy Top 10,000 browser directory remains retired. Separate Top 10 Gainers and Top 10 Losers panels and Global Coin Search inside Market are implemented in subediujwal/New-research PR #5 (draft); exact-head website CI passed, but live browser/iPhone verification and production release remain open.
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
- [ ] Integrate the existing global search into the Market section so users can search from the market view; avoid creating a duplicate search implementation.
- [ ] Search across the supported global coin catalogue by name, ticker, slug and provider ID where supported.
- [ ] Preserve identity disambiguation, pagination, loading/error/empty states and separate-tab profile navigation.
- [ ] Verify search results resolve to the correct coin and profile, including ambiguous tickers and numeric IDs.

### Priority 3 — Repair Technical Analysis
- [ ] Trace the complete technical-analysis flow from UI controls through frontend requests, API routes, adapters, candle normalization and indicator calculations.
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
  - Implemented and merged: PR #86 added exact numeric provider-ID lookup via CoinLore `/price/?ids=...`; main now contains the adapter/API implementation and fixtures for name/ticker/slug/ID/ambiguous/zero results. PR #86 exact-head Actions run `51687850163` failed before runner allocation (zero steps, no logs), so the tests are present but unexecuted. Do not reimplement this feature; keep the verification checkbox open until the exact current main head is tested and search behavior is verified end-to-end.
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
- [ ] Audit the current hourly research workflow and establish whether it is manual-only or scheduled; do not assume the schedule works.
- [ ] Evaluate free-tier workflow limits, quotas, concurrency, artifact expiry and persistence before relying on GitHub Actions or Render Free.
- [ ] Add durable history only with verified retention and recovery semantics.
- [ ] Monitor source failures, stale data, rate limits, job duration and missed schedules without exposing secrets.
- [ ] Add a documented recovery procedure for failed scheduled reports and stale last-good snapshots.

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

- `.github/workflows/hourly-research.yml` has `workflow_dispatch` only; there is no cron schedule.
- `scripts/publish_hourly_research.py` writes `docs/research/latest.json` and history into the private API repository. The public React repository cannot read this private archive directly.
- Current main's `/api/v1/research/hourly/latest` and `/history` endpoints use an on-demand process-local cache/history. Render Free sleep/restarts clear that state.
- The old API web UI describes a scheduled report and next scheduled check, although the workflow is manual-only and the API endpoint is on-demand. The labels are misleading.
- The committed `docs/research/latest.json` currently reports an unavailable snapshot generated 2026-12-24 17:52 UTC; its five requested market summaries each returned HTTP 503. Render request logs around the same period show 503 responses from the summary endpoints. This is a real production-data blocker, not proof of an indicator calculation defect.
- Do not add a public hourly schedule or publish more market data until provider redistribution terms and the private/public repository boundary are reviewed. No paid cron service or subscription is authorized.

### Technical Analysis audit evidence

- Current main's public `/api/v1/analysis/binance/{symbol}` path uses the shared Binance analysis payload built without an explicit Binance server-time reference and without candle continuity/interval-close validation.
- `/api/v1/research/summary/{symbol}`, which feeds hourly research, likewise requests candles without exchange server time and does not apply the strict continuity check before indicator analysis.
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


## 2026-12-25 — PR #90 Technical Analysis and Hourly Analysis takeover

- API PR #90: https://github.com/subediujwal/crypto-live-data-network/pull/90
- Branch: `feat/technical-hourly-data-integrity`; code head at first CI attempt `40c7f60077bc64ba0b7f542fb42ada74be4cc6cb`; later commits add completed-candle response metadata and matching regression assertions.
- Technical Analysis public route `/api/v1/analysis/binance/{symbol}` now obtains Binance server time, passes it to the candle adapter, and rejects non-contiguous/misaligned/malformed fixed-interval candle windows before calculating indicators. Monthly `1M` is explicitly rejected until calendar-boundary validation exists.
- AI research summary `/api/v1/research/summary/{symbol}` now uses Binance server time, validates Binance candle continuity, and validates Bybit fallback candles using Bybit's response-level server time and exclusive close boundary. Venue provenance remains separate; Binance trades are never mixed with Bybit candles.
- Research/technical responses expose the completion-time reference, completed-candle count and last completed candle close boundary.
- Added `app/analysis/candles.py` plus unit/API tests for interval alignment, close-boundary conventions, gaps, duplicates, out-of-order windows, server-time propagation, and fail-closed behaviour.
- Hourly Analysis audit found the endpoint is on-demand with process-local cache, while the separate GitHub Actions archive workflow is `workflow_dispatch` only. The previous UI incorrectly claimed an hourly schedule and estimated a “next scheduled check.” The UI now describes on-demand snapshots, cache TTL/age and process-local history. The archive metadata now says manual-only; no hourly schedule is claimed.
- Exact-head Actions run `51712848323` failed before runner allocation: job had `runner_id=0`, zero steps and no logs. No backend/frontend repository test results are claimed from this run. Isolated Python checks passed for the new continuity logic.
- PR #90 remains draft; do not merge or deploy until full backend tests and browser/API smoke verification are possible.
- Important remaining hourly limitation: the process-local report cache/history are cleared by Render Free sleep/restart. The manual archive workflow is not an automatic hourly publisher. Durable scheduling/persistence remains open and must not be described as already operational.


## 2026-12-25 — Technical Analysis UI completion and provider licence gate

- Canonical backend/API implementation is PR #90: https://github.com/subediujwal/crypto-live-data-network/pull/90, branch feat/technical-hourly-data-integrity. It includes strict fixed-interval candle continuity, exchange-time finality, separate Binance/Bybit close-boundary semantics and truthful on-demand hourly UI.
- Additional UI audit found the Technical Analysis button was not wired and timeframe changes refreshed only the chart. The canonical PR #90 branch now wires the Run button and timeframe changes, rejects API responses unless completed_candles_only=true and at least 34 completed candles are confirmed, safely handles missing numeric values, and displays source/pair/timeframe/completed count/last close/completion reference/receipt/cache metadata.
- Hourly cards now show the actual venue and last completed candle close, not a provider server timestamp mislabeled as a candle close. Existing API cache/history remain process-local; archive workflow is manual-only. No automatic hourly schedule is claimed.
- PR #90 exact-head Actions runner availability remains blocked; latest tests must be rechecked on its current head. Do not claim repository tests passed until the job actually executes.
- A separate duplicate PR #91 was created during the audit and is being closed after transferring its unique UI/docs findings into PR #90. Continue only on PR #90 to avoid duplicate changes.
- CoinLore API documentation allows website use with attribution, but its separate Terms of Service prohibit copying/redistributing content without express written consent. Public display rights are ambiguous; written clarification is required before merging/deploying CoinLore-backed Global Coin Search (frontend PR #5 remains draft).
- CoinPaprika Free is personal-use only and customer-facing redistribution requires Enterprise; no paid plan is authorized. Non-commercial intent alone does not settle public display rights.
- Binance Spot market data is separately documented under CC BY-NC-SA 4.0 for non-commercial use with attribution; do not apply that licence to other providers.


## 2026-12-25 — PR #90 exact-head CI and UI follow-up

- Current PR #90 head: d1d646208f9427416fbc35c9cb5f8bded5d1cac9. GitHub reports structurally mergeable=true; PR remains draft.
- Latest exact-head Actions run: 51713861370. It failed before runner steps; job contains zero steps and no retrievable logs. No repository tests ran. Earlier run 51712848323 also failed before runner allocation.
- Additional UI fixes now present on PR #90 branch: Run Technical Analysis button is wired; changing timeframe refreshes both chart and indicators; UI requires completed_candles_only=true and at least 34 completed candles; missing indicator values are rendered safely; source/completion/cache provenance is shown.
- Hourly report cards now show the actual source venue and last completed candle close. These changes are covered by new frontend source regressions, but those tests have not run due runner allocation failure.
- Duplicate PR #91 is closed, unmerged; its unique useful changes were transferred into PR #90. Continue only on PR #90.
- Keep PR #90 draft. No merge/deploy until no-cost exact-head CI executes and passes; no paid resources.


## 2026-12-25 — Binance public hosting licence clarification

- Binance API Market Data Terms version 1.0 (updated 2026-12-04) applies to datasets made available through Binance developer documentation, including but not limited to Spot REST market-data endpoints; it also covers derived charts, models and analytical indicators.
- The terms grant CC BY-NC-SA 4.0 non-commercial use, require attribution and share-alike for redistributed derivative work, and exclude commercial use without a separate written enterprise licence.
- The same terms prohibit compensated third-party signal distribution, commercial order generation, and licensing/selling/renting/leasing/hosting the datasets or derivative real-time/historical data feeds. The text's broad scope appears relevant to Futures, but does not expressly enumerate every USD-M Futures endpoint.
- A public, non-monetized website hosting live market observations or derived feeds may raise a clause 4.3 issue. The project's non-commercial purpose is not by itself proof that public hosting is permitted. Request written clarification from data.licensing@binance.com before public release; keep read-only/no-orders/no-compensation safeguards.
- Updated docs/research/SOURCE_PROVIDER_AUDIT.md. This is a release-scope uncertainty, not a conclusion that Binance has denied permission.


## 2026-12-25 — Cross-repository hourly archive publisher status

- The separate New-research hourly archive publisher was merged in PR #6 (merge commit 691c2b7928a5e281e632045827a1f52626377dc0); its unit suite passed in run 51713652329. It writes latest/history/status JSON to New-research main and does not deploy the Render website.
- A later main-branch commit f6346c2a38aa9b7961b088c3597ec7f65549f819 explicitly paused the hourly schedule. The current workflow is workflow_dispatch only (manual); there is no active hourly schedule.
- The publisher filters to same-symbol Binance Spot rows with exchange_server_time finality, completed_candles_only=true and at least 34 completed candles. The currently deployed API commit predates PR #90's strict server-time/candle-continuity changes, so re-enabling the schedule before API verification could produce no eligible archive rows.
- Keep the schedule paused until PR #90 passes exact-head tests, is merged and separately deployed with authorization, and a manual live archive run confirms eligible data and correct source/licence provenance. Do not describe hourly automation as currently active.


## 2026-12-25 — PR #90 follow-up source audit and regression fix

- PR #90 latest reviewed code head: `8707ea662070a96635ecb84a83f7b54163f87bfd`. The PR remains draft and must not be merged or deployed until its exact-head test suite passes and release gates are cleared.
- A second source review found an additional defect in `/api/v1/analysis/multi-timeframe/{symbol}`: the successful result builder referenced `fallback_used` before it was assigned inside the loader, and duplicated completion timestamp keys. This could raise an exception for an otherwise successful candle response.
- Fixed the result builder to derive fallback provenance from the per-timeframe primary error, preserve the provider's completion-time reference, and avoid duplicate dictionary keys.
- Corrected timestamp semantics: provider response/server timestamps are now kept distinct from the last completed candle close. The response exposes `last_completed_candle_close_time` separately and retains the provider's own timestamp semantics instead of labelling a server clock as a candle close.
- Added regression assertions for Binance primary and Bybit fallback timestamp provenance, completion references, and last completed candle close. These tests were added but have NOT yet executed.
- Exact-head Actions run `51714374721` failed before any steps executed; the job returned no steps/logs. This is not a code test result. The previous exact-head run `51714127478` also failed before runner allocation.
- Static source review only; full backend pytest, frontend Node tests, compile checks, browser/provider verification and iPhone verification remain outstanding. Keep PR #90 draft.
- No schedule was enabled, no paid services were used, no secrets/trading/orders were introduced, and no production deployment occurred.


## 2026-12-25 — Hourly archive release gate

- The public New-research hourly archive publisher is merged, but its cron is intentionally paused; workflow remains manual-only.
- The publisher now rejects reports unless the Binance candle window declares `completion_time_reference=exchange_server_time`, `completed_candles_only=true`, at least 34 completed candles and a last completed close timestamp.
- Current Render API deployment `b59541ace443f72e92504773c18f96427c7bc421` uses local receipt time for candle completion and does not return the required exchange-server-time metadata. It must not be used for a “verified hourly” public archive.
- API PR #90 adds the required server-time and continuity metadata. Its full test suite has not run because the private repository runner failed before steps. Do not deploy or re-enable the hourly schedule until PR #90 is fully tested and explicitly approved for deployment.


## 2026-12-25 — Render/API deployment gate for hourly archive

- Rechecked Render API service crypto-live-data-network-api (srv-dcme15bl550s738dak50): Free plan, one instance, Singapore, autoDeploy=no, public access allowlist, branch main.
- Latest live Render deploy remains commit b59541ace443f72e92504773c18f96427c7bc421, created 2026-12-24 17:42 UTC. It does not contain PR #90's strict server-time/continuity changes.
- The separate New-research hourly archive workflow is currently manual-only (workflow_dispatch); its hourly schedule was explicitly paused in New-research main commit f6346c2a38aa9b7961b088c3597ec7f65549f819 pending API verification.
- Do not merge/deploy API PR #90 or re-enable the hourly schedule without exact-head tests, explicit production deployment authorization, and a successful manual archive run confirming exchange-server-time completed candles. No deployment performed.


## 2026-12-25 — Cross-repository frontend and API deployment gate reconciliation

- Frontend PR #5 in `subediujwal/New-research` latest head `839433ac84e9a875736c6bc87f0941a32eabad85` passed run `51714492678` (npm install, npm test, npm run build). This covers the Market movers/search UI, Technical Analysis frontend checks and Hourly Analysis archive view. Production smoke and browser/iPhone verification were not run.
- API CORS PR #85 is merged into API main at `094985a14ff4256ab362757a46ea6ae0f69b70df`; the allowlist is present in main source. The Render API service `srv-dcme15bl550s738dak50` has `autoDeploy=no` and still runs deployed commit `b59541ace443f72e92504773c18f96427c7bc421`. CORS is therefore not yet live; do not claim browser-origin Global Coin Search works until an explicitly authorized API deployment and browser smoke.
- API PR #90 remains draft. Latest source-code head reviewed `8707ea662070a96635ecb84a83f7b54163f87bfd`, branch head after docs `2f4c55b5008d91d44b0a8a2740d22237b86d86cd`. Actions run `51714374721` failed before steps (zero steps/no logs), so full backend tests remain unrun. Static review fixed the multi-timeframe fallback reference and separated provider server time from completed candle close time; tests were added but not executed.
- API Render service remains Free, Singapore, one instance, auto-deploy disabled. No production deployment was performed. Website static service auto-deploys commits to `website`; keep frontend PR #5 draft because provider licensing and release gates remain unresolved.
- CoinLore redistribution permission and Binance public-hosting scope require written clarification; non-commercial purpose alone does not establish public redistribution rights. No paid plan is authorized.


## 2026-12-25 — Static-site CORS regression coverage

- PR #90 includes exact-origin CORS for `https://new-research-market-dashboard.onrender.com`, GET/OPTIONS only, no credentials, and Retry-After exposure.
- Added tests that the deployed website origin's preflight is allowed and an unlisted origin is not granted CORS.
- The currently deployed Render API commit `b59541ace443f72e92504773c18f96427c7bc421` does not include this middleware. Browser Global Coin Search remains blocked until PR #90 passes exact-head tests and is deployed with explicit authorization.


## 2026-12-25 — Required server-time failure must not downgrade to local time

- A further static audit of PR #90 found that `get_multi_timeframe_analysis(require_server_time=True)` could continue requesting Binance candles with `server_time_ms=None` after a non-restriction server-time error. The Binance adapter would then mark candle completion using local receipt time, violating the route's exchange-clock requirement.
- Fixed the route to fail closed: when required Binance server time is unavailable, all three timeframe rows are marked unavailable, no Binance or Bybit candle request is made, and the 503 response includes the server-time error. Local receipt time is not accepted as a substitute.
- Added a regression test for a Binance server-time HTTP 503; it asserts no candle/fallback calls, all three rows unavailable, and no fallback authorization. Test added but not executed.
- Latest PR #90 code/test head: `ca47a494f157d558c06df437f0d2c3aae6bb74ca`. Actions runs `51715524827` and `51715522391` were queued at the time of this record; no test result is claimed.
- PR remains draft. Full backend tests, frontend tests, compile checks and live verification remain open. No production deployment.


## 2026-12-25 — Latest canonical PR #90 runner status

- Current PR #90 branch head after documentation updates: 944b74988f1086097870cfc1a25a8687fdb969b1. PR remains draft and GitHub reports structurally mergeable=true.
- Exact-head Actions run 51715591836 failed before runner allocation; job record has no steps and no retrievable logs. This is not a test failure or a passing result. Earlier API-repository runs have the same runner-allocation issue.
- Keep PR #90 draft. Do not merge/deploy or re-enable the New-research hourly publisher schedule until a no-cost exact-head CI run executes and passes, the API deployment is separately authorized, and a manual archive run verifies completed candles by exchange server time.


## 2026-12-25 — Latest frontend verification checkpoint

- New-research frontend PR #5 exact tested head `5b2d7649febe45949f6ab647e723837ecf3c4daa` passed Actions run `51715921018` (npm install, npm test, npm run build). It includes Market Top 10 movers, embedded Global Coin Search, Technical Analysis frontend checks, Hourly Analysis archive view, and source/licensing disclosures. Production smoke and live browser/iPhone checks remain unperformed.
- Frontend source confirms the catalogue API is CoinLore-backed. Public display rights remain pending written consent or a licensed replacement. Binance public feed-hosting scope also requires written clarification; the user's non-commercial intent does not by itself establish redistribution permission.
- API CORS PR #85 is merged into API main, but Render API auto-deploy is disabled and the live service still runs `b59541ace443f72e92504773c18f96427c7bc421`. Browser-origin search is not live until a separately authorized API deployment and browser verification.
- API PR #90 remains draft. The multi-timeframe undefined fallback reference, provider timestamp semantics and required server-time downgrade path have been statically fixed with regression tests added; none of these latest backend tests have run because Actions jobs fail before runner allocation. No production deployment or schedule activation.


## 2026-12-25 — Official provider-terms review (public feed licensing gate)

- Binance API Market Data Terms v1.0 (updated 4 Dec 2026): sections 3.1–3.3 provide CC BY-NC-SA 4.0 non-commercial rights, but section 4.3 expressly prohibits hosting the Datasets or derivative real-time/historical data feeds; section 3.3 says stricter obligations apply. The current public API/site feed architecture is not cleared by the non-commercial grant alone. Obtain written Binance permission or replace the source before public hosting. Source: https://bin.bnbstatic.com/static/cms/cg08ou2ak0tn7mcplvfg/file/357e770240217327e18cb0709bffb5012253c00efaa7b52eb96add4d2fdb99c9.pdf
- CoinLore Terms of Service section 6 prohibits copying or redistributing content without express written consent. The current public global catalogue/profile API is CoinLore-backed; public release remains blocked pending written consent or replacement. Source: https://dev.coinlore.com/terms-of-use
- CoinGecko support guidance says data can be used on websites/research with attribution and states free API limits of 30 requests/minute (10/minute for /coins/list). Its API Terms nevertheless make rights plan-dependent, prohibit redistribution/syndication of API access, set cache/deletion requirements, and do not permit AI model training or public dataset creation. It is a possible attributed display-only alternative, not an automatic license for re-serving data to ChatGPT or a public API. Confirm the precise server-side and AI inference use before migration. Sources: https://support.coingecko.com/articles/4315804955-can-i-use-coingecko-data-and-screenshots-for-my-website-book-etc and https://www.coingecko.com/en/api_terms
- No paid provider plan is authorized. Do not infer public-feed or AI-feed rights from non-commercial intent or attribution alone.


## 2026-12-25 — Hourly archive provenance gate

A follow-up review found that the API repository's manual hourly archive publisher accepted any correctly named research-summary response, even if the response did not prove exchange-clock candle finality or a sufficient completed-candle sample. That could archive an otherwise well-formed but unverified snapshot.

Implemented on PR #90 branch:
- The research-summary API now exposes the candle completion reference and exchange timestamp alongside the last completed candle close.
- The archive publisher now rejects responses unless the timeframe and symbol match, completion is based on exchange server time, both the candle window and indicator analysis confirm completed-candle-only data, at least 34 completed candles and indicator samples exist, the last completed close timestamp is timezone-aware, and historical candles remain explicitly not live-verified.
- Added publisher tests for valid provenance, missing exchange-clock proof, incomplete candle-only claims, insufficient samples and timezone-naive close timestamps.

Commits: API response metadata `4ad2910bbfc97f9513b83c230c8bfd9cbb373a46`; publisher gate `a192edf805069f426fb95de3d234ca69854bc535`; regression tests `4d08f4abd9c407c470d45fa7cb0ff4fa4829bc8b`.

Verification status: static source review only. No workflow run was returned for the new exact head at the time of this record; the latest known backend Actions attempts failed before runner allocation. The new tests have not been executed. PR #90 remains draft, unmerged and undeployed. The manual archive workflow must remain manual-only until exact-head tests pass and deployment is separately authorized.


## Follow-up — exchange completion timestamp cross-check

The hourly publisher gate was tightened one step further: it now requires the exchange completion-time timestamp itself, validates that both the completed-candle close and exchange timestamp are timezone-aware, and rejects a last completed candle close that lies after the exchange-time reference. This prevents a response from passing based only on a string label such as exchange_server_time.

Commits: publisher `9949dfcd8b7fc202abecbe8adb4ae870c4a6358b`; regression tests `4a3d497e004bc854ecb11616d28abe9ff8fbf633`.

The exact latest head has no returned Actions run yet. These tests remain unexecuted. PR #90 remains draft, unmerged and undeployed; no production deployment or schedule activation.


## Follow-up — preserve last successful hourly archive

A further failure-path review found that the API repository's publisher always overwrote latest.json, even when all five market requests failed. That could replace usable research with an empty unavailable report.

Implemented on PR #90:
- latest.json is now updated only when at least one market report succeeded, or when no prior latest.json exists.
- A fully unavailable collection attempt is still appended to the bounded history with zero completed symbols and all failures recorded.
- Added a regression test proving the previous successful latest report survives a subsequent all-symbol failure while the failed attempt remains visible in history.

Commits: publisher `7094cdc763ea3df7a136c6201267561c418d9c1a`; regression test `230e90f958541e24cc6f9c750c21d71537ae3e40`.

Verification remains static only; no Actions run was returned for this exact head. Tests remain unexecuted. PR #90 remains draft, unmerged and undeployed.


## Latest exact-head CI result — 2026-12-25 (hourly archive safeguards)

- Latest PR #90 head: `0b7832502fcc5b8388fcb4da28f51d8ca4a9db3d`.
- GitHub Actions run `51716580638` reached completed/failure, but its job had zero executed steps and no retrievable logs; the step list is empty. It did not run the newly added archive tests or the backend suite.
- No code test result can be claimed. Keep PR #90 draft and do not merge/deploy. Continue static review and seek a no-cost runner; do not purchase or upgrade GitHub/Render services.


## 2026-12-25 — Additional provider licensing screen

Official terms screening added to docs/research/SOURCE_PROVIDER_AUDIT.md:
- Coinbase Market Data restricts use to personal/research purposes and prohibits third-party redistribution/display of data and derived works absent written permission.
- DefiLlama terms prohibit mirroring and republishing data without permission.
- CoinGecko permits attributed website/research display under applicable plan terms, but separately restricts reusable redistribution/API access; a public ChatGPT-facing feed is not cleared by display permission alone.
- CoinCap API v3 free access is a limited trial (500 credits/month, 5 calls/minute, bearer key, no free websocket); its terms say trial access is not intended for long-term use.
- Kraken has public unauthenticated market-data endpoints, but the reviewed documentation did not establish redistribution rights.

No new provider was integrated. No free long-term public reusable feed is cleared by this review. Keep public data-feed deployment blocked until written permission or a compliant private/internal architecture is confirmed. Sources and detailed distinctions are in SOURCE_PROVIDER_AUDIT.md.


## 2026-12-25 — CoinGecko adapter activation status

- The repository contains `app/exchanges/coingecko.py` and adapter tests, but active `app/main.py` does not import or instantiate `CoinGeckoAdapter`; the `GET /api/v1/coins` and asset profile routes remain backed by `CoinLoreAdapter`.
- The existing CoinGecko adapter requires `COINGECKO_DEMO_API_KEY` and raises an explicit configuration error if it is absent. No key has been supplied or added to Render, and no paid plan is authorized.
- Therefore the frontend must continue to label current global catalogue responses as CoinLore until a deliberate backend migration, free-key configuration with user authorization, provider-rights review, and exact-head tests are completed. Do not relabel the current CoinLore response as CoinGecko.
- CoinGecko's website-display guidance does not automatically authorize re-serving its API as a public JSON or ChatGPT feed; confirm the exact intended inference/data redistribution use before migration.


## 2026-12-25 — Binance-only hourly archive provenance hardening

- A static audit found that the publisher could accept a Bybit fallback summary if it contained a server timestamp, despite the archive's explicit Binance Spot-only scope. The API now labels Bybit response time as `bybit_response_server_time`; the publisher requires `request.exchange == binance`, `fallback_used is False`, `candle_window.exchange == binance`, and `completion_time_reference == exchange_server_time`.
- Publisher validation also requires completed-candle-only flags from both the candle window and analysis, at least 34 completed candles and indicator samples, timezone-aware close and exchange timestamps, close not later than exchange time, and a last completed 1h close no more than 3,660 seconds old. Historical candles must remain `live_verified=False`.
- Added regression tests for valid Binance provenance, missing exchange clock, Bybit fallback rejection, insufficient sample, naive timestamp, stale hourly close, and preservation of last-good latest report. Fixed the timezone test to match the validator's actual error text.
- Latest API source/test head: `bc8e124daf82d740e655521c78cb9319278362b7`. Actions run `51717579412` was queued; preceding run `51717572869` failed before any steps/logs. No backend tests are claimed as executed.
- Keep hourly archive workflow manual-only. PR #90 remains draft and undeployed until exact-head tests run, API deployment is authorized, and a manual archive validates against live provider data.


## 2026-12-25 — Cross-repository backtest status

- New-research PR #5 adds a local-only Binance USD-M Futures chronological-holdout evaluator and CLI. Exact frontend source/test head `81141daacdbbb0a81b42eb66adfb4a74e5087e04` passed run `51718624807` (npm install, npm test, npm build).
- The engine requires explicit Binance Futures aggTrades provenance, same-symbol/same-venue events, completed 1h/4h/1d candles and a source as-of cutoff; synthetic fixtures are test-only. It is not wired into the website UI and no real licensed historical trade-tape/candle dataset has been collected or supplied.
- Backtesting is still incomplete: no walk-forward/regime validation, survivorship-complete universe, funding, liquidation/margin, exact fee tiers or depth/spread impact. No empirical performance or profitability conclusion is available. Do not mark the checklist backtesting section complete.

## Top 100 data-quality follow-up — 2026-12-25

- [x] Top 100 row-level missing fields and overall partial-row count are now visible in the UI.
- [x] Malformed identity rows are rejected instead of producing a misleading short Top 100 list.
- [ ] Exact-head tests remain unverified; current code head at this note is 8ebdcb4db21b25d8919db011880dd68c82d4c30f.

## Profile coverage follow-up

- [x] CoinGecko profile response now exposes 12 named section objects, including explicit unavailable records and reasons for unsupported markets/liquidity/social/community/developer/derivatives/on-chain/news sections.
- [x] UI renders unsupported profile sections as unavailable instead of omitting them silently.
- [ ] Exact-head tests still required.

## Provider rights update — 2026-12-25

- [x] Rechecked official CoinGecko and CoinMarketCap terms for AI-feed and redistribution scope.
- [ ] CoinGecko standard/free access does not include redistribution/syndication; CoinMarketCap Basic permits integrated product use for end users but not standalone data-feed distribution. Neither is currently confirmed for the requested third-party ChatGPT feed.
- [ ] Obtain written rights or adopt a provider-approved private/internal integration before enabling ChatGPT access. No paid plan is authorized.
