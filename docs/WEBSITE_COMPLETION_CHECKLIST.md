# Website Completion Master Checklist

## 2026-12-26 — Private AI memory security continuation

- Draft PR #116 remains on `feat/private-ai-memory-workspace-20261225`, exact head `b7baf9c7ee22e5df7a4043e5643f4dcb0ce164c6`, base main as currently recorded at `69b7a359d9eedda99ad4870e6d3076c95fa8c687`. Comparison to current main reports 104 commits ahead / 2 behind (diverged); do not merge/rebase blindly. No production merge or deployment.
- A static security review found that setting cache headers on successful FastAPI route responses was not sufficient to guarantee that authentication, CORS preflight, request-budget, validation and handled storage error responses also had no-store headers. Added `PrivateMemoryNoStoreMiddleware` and registered it outermost after the CORS middleware; it removes previous cache directives and sets `Cache-Control: no-store` and `Pragma: no-cache` for the private-memory path.
- Added test coverage for 422 validation errors, 503 storage errors, public-mode 404 hidden routes, Basic-auth 401 responses and CORS preflight cache headers. The tests are authored but NOT EXECUTED.
- Exact-head GitHub Actions for `b7baf9c...`: push run `51837856734` / job `160261500734`, PR run `51837862475` / job `160261520304`. Both completed as failure with `steps=null` and no logs. No checkout, installation, pytest or Node command ran. This is runner provisioning failure, not an assertion failure or test pass.
- Static source review reconfirmed: Fernet authenticated encryption before GitHub storage; repository-private visibility is checked before accessing the contents; a missing encrypted file is accepted only after the target branch is verified; token and key are read from server environment variables; no plaintext fallback or browser storage is implemented; entry/snapshot limits are bounded; SHA conflicts fail closed.
- Access control is app-wide HTTP Basic in private mode, using constant-time credential comparisons. Failed attempts are throttled to 8 per 60 seconds per ASGI peer with a 2,048-key cap; this is process-local and not MFA or distributed identity protection. Memory read/search budgets are 30/minute and writes 12/minute per process. The mutation header blocks simple cross-site forms; CORS remains limited to GET/OPTIONS and does not allow the mutation header.
- Known retention/security limits remain: deleted values persist in earlier encrypted Git commits; deletion is not cryptographic erasure. Losing the Fernet key makes data unrecoverable. No automatic key rotation exists. The shared Basic password has no MFA, and a reverse proxy that collapses visitors to one ASGI peer may create a shared throttle bucket.
- No real token, encryption key or password has been configured in Render; no hosted memory write or encrypted round-trip has been performed. The whole dashboard is protected if `APP_ACCESS_MODE=private`, so switching it is a deployment-wide access decision that requires explicit owner approval. Production remains public and unchanged.
- ChatGPT integration is not yet direct: connected GitHub access can read project documentation, while the private-memory REST API has no verified supported connector/MCP connection in this account. Do not claim ChatGPT can currently query/decrypt this store automatically.
- PR #129 / #121 research-scan work remains a separate P0 blocker. The latest known PR #129 repair branch CI attempts failed before steps; no exact-head test suite has run.

**Next:** restore a no-cost executable Actions runner or obtain an owner-authorized local runtime; run focused private-memory tests and the full suite; review the 2-commit main divergence and reconcile carefully; then request owner-side credentials/configuration and deployment approval only after security/test review. Keep PR #116 draft and the service in public mode until then.

---


**Last updated:** 2026-12-25  
**Repository:** `subediujwal/crypto-live-data-network`  
**Active development branch:** `feat/private-ai-memory-workspace-20261225` (private memory feature branch; draft PR #116; current main homepage fix preserved)  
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
- [x] Identify the local-clock/cache-finality and missing-provenance defect on the single-timeframe route; implement exchange-server-time revalidation and explicit response provenance. Historical candles are not latest-trade verification.
- [x] Add fixed-interval candle continuity, Binance inclusive close-time, timezone, numeric OHLCV and minimum-completed-history validation. Reject boolean market fields and fail closed on malformed provider shapes.
- [x] Revalidate cached candle finality against Binance server time on each single-timeframe response; invalidate cached server time after upstream access/rate restrictions.
- [x] Calculate single-timeframe indicators only after the validated candle set is finalized; separate the strict raw-candle cache from the legacy precomputed analyst cache.
- [x] Add explicit symbol/timeframe controls and UI loading, unavailable, stale, restricted, rate-limited and provenance/freshness/cache metadata rendering.
- [x] Add unit/API/frontend regression tests for normal, malformed, insufficient, stale, restricted and unavailable data, including an independent EMA20 fixture and raw/analyst cache separation.
- [ ] Execute exact-head focused/full backend pytest and Node frontend regressions. Isolated copied helper test harness: 26 passed; this is not full repository testing. GitHub Actions runner assignment remains unresolved; run 51802236320 was queued at last check, earlier jobs failed with runner_id=0 and no steps.
- [ ] Independently verify live Binance server-time/candle behavior and inspect desktop/iPhone Safari rendering. Do not bypass provider restrictions or claim candle data is a latest-trade.

### Priority 4 — Restore and verify Hourly Analysis
- [x] Trace the Hourly Research UI/API/Binance primary/Bybit fallback/cache-history and manual archive workflow; see docs/research/HOURLY_RESEARCH_AUDIT_2026-12-25.md.
- [x] Use Binance server time for Binance candle finality and Bybit response time for Bybit fallback finality; expose completion-time reference/timestamp and receipt time.
- [x] Stop Bybit fallback after Binance 403/418/429/451 restrictions; preserve Bybit's own restriction and Retry-After if the fallback itself is blocked.
- [x] Preserve actual venue/source/fallback data in current reports and process-local history; never mix a Binance trade with Bybit candles.
- [x] Display true candle venue, finality time, cache status/age, partial/unavailable state and trade verification only for same-venue/same-symbol observations.
- [x] Make UI recheck at cache TTL only while the section is open and browser visible; correct UI/docs to state on-demand cache, not scheduled hourly job. GitHub archive is manual-only.
- [x] Add backend/history/frontend regression tests for provider clocks, restriction no-fallback, mixed-venue provenance, TTL recheck and manual-only archive workflow.
- [ ] Run exact-head focused/full backend and frontend tests. Latest observed push run 51803980169 / job 160153425032 failed before runner allocation (runner_id=0, steps=[]); PR run 51804050531 was queued at last check. No test result claimed.
- [ ] Verify permitted live Binance/Bybit timestamps and review desktop/iPhone Safari states. Provider licensing and separate deployment approval remain gates.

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


### Priority 0 — Private AI Memory Workspace (feature branch)
- [x] Confirm the main application had only documentation memory and no persistent private-memory API/store.
- [x] Audit current access control: the API defaults to public mode; existing opt-in HTTP Basic middleware protects all routes except GET health in private mode.
- [x] Implement a dedicated private-only FastAPI memory API for status, list, search, get, create, update and delete.
- [x] Encrypt the complete bounded memory snapshot with Fernet before writing to a private GitHub storage branch. Never persist plaintext to local disk or an unencrypted fallback.
- [x] Use a fine-grained GitHub Contents API token from server environment only; use GitHub blob SHA optimistic concurrency and reject stale writes with HTTP 409.
- [x] Require APP_ACCESS_MODE=private plus HTTP Basic authentication for all memory routes; require X-CLDN-Memory-Request: 1 for mutations; add no-store response headers and bounded read/write request budgets.
- [x] Add a dedicated Private AI Memory website workspace with create, list, search, edit (PATCH) and delete actions; render user content safely and avoid browser storage.
- [x] Add deterministic storage/API/frontend regression tests and document owner setup, key backup, token scope, commit-history retention and ChatGPT integration constraints.
- [ ] Execute focused storage/API tests, full backend pytest, JavaScript syntax and frontend regressions on exact branch HEAD. GitHub Actions runner allocation is still blocked; no test pass is claimed.
- [ ] Complete independent source/security review, including Basic-auth brute-force exposure, GitHub token scoping, concurrency and encrypted Git history retention.
- [ ] Owner to configure private-mode credentials and separately approve a deployment before any hosted authentication or end-to-end memory verification. Production currently remains public and unchanged.
- [ ] Validate direct ChatGPT MCP integration only if the account/workspace plan supports custom MCP connections. The currently observed Free plan uses the connected GitHub app for project documentation; no direct custom MCP connection is claimed.


## 2026-12-25 — Private memory PR #116 and exact-head CI checkpoint

- Draft PR #116: https://github.com/subediujwal/crypto-live-data-network/pull/116, base main, branch feat/private-ai-memory-workspace-20261225, exact head 637238f42fc102e79372da267a1c7be802547e55. PR is open and unmerged; production remains untouched.
- Compare against main: 29 commits ahead, 0 behind, 23 changed files. The diff includes the encrypted private store/API, private memory UI, dedicated tests, dependencies, request budgets and setup/documentation updates.
- Exact-head push run 51800950816 / job 160143802227 completed failure before runner allocation: runner_id=0, runner_name empty, steps=[]. No checkout, install, pytest, Node syntax check or frontend test ran.
- Exact-head PR run 51801121750 / job 160144355854 was queued at the latest status check, with runner_id and steps not yet assigned. Recheck it before reporting; no CI pass is claimed.
- Required owner assistance remains a no-cost check of repository/account Actions enablement and hosted runner capacity, or an authorized local checkout/runtime capable of Python 3.11+ and Node 22. Do not purchase capacity or change billing/secrets.


### Continuation audit — missing branch and private route fail-closed corrections (2026-12-25)
- [x] The encrypted store now treats a missing file as a new empty store only after verifying that the configured GitHub repository branch is accessible. A missing/inaccessible branch returns a storage-unavailable error rather than falsely reporting a healthy empty store.
- [x] Added a regression for inaccessible storage branch and updated the fake GitHub transport to model the branch preflight.
- [x] Reordered PATCH and DELETE dependencies to check private mode before the mutation header, matching POST. Extended API regression coverage to require HTTP 404 for all private-memory route families while app mode is public.
- [ ] These regression tests remain NOT VERIFIED because GitHub Actions still fails before runner allocation. Do not claim code-test success until a runner executes them.


### Latest CI evidence after memory branch-validation and access-order fixes — 2026-12-25
- Current documented feature head: fdd352590275f9e97d074e10c89cb627143ea0be.
- PR #116 remains draft/open/unmerged. The latest inspected push run 51801446896 / job 160145379219 completed failure before runner allocation; the raw job has runner_id=0, empty runner_name and steps=[]. The most recent PR run 51801431699 / job 160145332410 showed the same result.
- No checkout, dependency installation, pytest, Node syntax validation or frontend test ran. The exact branch test suite remains NOT VERIFIED. This is the existing repository/account Actions runner allocation blocker, not an assertion failure.
- The next unblock is owner-side verification of repository/account Actions settings and hosted-runner availability at no cost, or an authorized local checkout/runtime with Python 3.11+ and Node 22. Do not buy runner capacity or modify billing/secrets.


### 2026-12-25 — Private-memory search privacy hardening
- Changed private-memory search from GET query parameters to POST JSON body so potentially sensitive search terms are not placed in request URLs, browser history, proxy access logs or URL telemetry.
- Added a dedicated private-only 30/minute search budget; search is read-only and does not consume the 12/minute mutation budget. Existing frontend sends the search phrase in the JSON body; legacy GET returns 405.
- Added API regression assertions for POST search, an empty request URL query string, legacy GET rejection, and request-budget coverage.
- Source-level change only at this checkpoint. GitHub Actions exact-head attempts for PR #116 continue to fail before runner allocation; no Python or Node tests have executed. Do not claim tests passed.
- Current branch before this commit: c0c1064b807dcbb779f648dcf8443649f8afcece. PR #116 remains draft and unmerged; production is unchanged. No secrets, Render settings, paid resources or trading actions were touched.
- Next: verify this exact commit through a functioning no-cost test runner, then continue the independent security review (including token permissions, shared-password brute-force controls, Git-history retention and cross-instance concurrency).

### Exact-head continuation result — 2026-12-25
- Private-memory search privacy hardening committed as `d40bf2c72de5a09aebfc0ef6c91fc580906abda3` on `feat/private-ai-memory-workspace-20261225`; PR #116 remains draft/open/unmerged.
- Exact-head push run `51801979232` / job `160147047502` and PR run `51801985182` / job `160147065759` both failed before runner allocation. Both report `runner_id=0`, empty runner name and `steps=[]`; no test command executed.
- Static source audit re-fetched the exact head and confirmed POST-only search route, JSON-body query, frontend POST call without query-string interpolation, regression assertions for empty URL query and legacy GET 405, and dedicated private-only 30/minute search budget. These are source checks, not executed tests.
- Exact CI evidence and no-cost unblock request recorded in GitHub issue #112. No blind retry, paid runner, billing or secrets changes, merge or production deployment.
- Next priority: obtain no-cost executable test runtime, then complete independent security review of encrypted store and authentication. Keep PR #116 draft until full tests and owner security review are complete.

## Current PR and runner checkpoint — 2026-12-25

- PR #115 Technical Analysis remains draft/open/unmerged on fix/technical-analysis-server-time at head 4c0e93efa050ebb802e3313e0ccbdeef862bc9d1 (43 commits ahead, 0 behind main; 11 changed files). The branch now includes boolean OHLCV rejection, cache invalidation on Binance restrictions, post-validation indicator calculation, distinct raw/analyst caches, malformed provider response handling, corresponding regression tests, and docs/research/TECHNICAL_ANALYSIS_AUDIT_2026-12-25.md. Comment with details posted on PR #115.
- Exact-head PR Actions run 51802236320 / job 160147874647 completed failure before runner allocation; raw job reports runner_id=0, empty runner_name and steps=[]. No checkout, install, pytest, JavaScript syntax or frontend tests ran. Only a copied-source candle-helper harness reported 26 passed; this is not full repository validation. Live Binance and browser/device checks are also NOT VERIFIED.
- PR #116 private-memory feature remains draft/open/unmerged. Its latest observed PR run 51802371388 / job 160148319249 and push run 51802374404 / job 160148329410 both failed before runner allocation with runner_id=0, empty runner_name and steps=[]. No tests ran on the updated global documentation head.
- No-cost unblock remains a functioning GitHub-hosted runner or owner-authorized local checkout/runtime with Python 3.11+ and Node 22. Do not buy runner capacity, change billing, or weaken workflow/security settings.
- Both PRs remain drafts; production main/Render configuration remain unchanged. No secrets, spend, orders or deployment have occurred.


### 2026-12-25 — Private-memory storage error classification
- Corrected encrypted GitHub snapshot write handling: HTTP 409 is treated as a SHA/concurrent-write conflict; HTTP 422 and other non-success statuses now fail closed as storage unavailable instead of incorrectly telling the user to reload and retry.
- Added regression coverage for HTTP 422 on an existing encrypted snapshot. Existing 409 conflict regression remains.
- Commit: `a2b445a4e28626496235486b406c2cd263da32bb` on `feat/private-ai-memory-workspace-20261225`, draft PR #116.
- Exact-head GitHub Actions run was not visible at audit time. Prior exact-head jobs failed before runner allocation; no test execution is claimed. Full pytest/Node verification remains NOT VERIFIED.
- Evidence and blocker recorded in issue #112. No merge, deployment, spending, secrets or production changes.



## Private AI Memory — security continuation (2026-12-25)

- [ ] Verify private storage backend: current GitHub repository is PUBLIC; the memory branch inherits public visibility and the encrypted file is absent. Runtime guard correctly refuses access. Owner must create a separate private repository before storage can be enabled.
- [x] Audit middleware order and identify why route budgets do not protect failed Basic-auth attempts.
- [x] Add bounded per-ASGI-peer authentication failure throttling (8 attempts / 60 seconds, HTTP 429 + Retry-After, successful-login reset, bounded peer map, no forwarded-header trust).
- [x] Add focused regression tests for threshold, peer isolation and successful-login reset.
- [x] Record the design, caveats and evidence in docs/PRIVATE_AI_MEMORY.md and docs/AI_PROJECT_MEMORY.md.
- [ ] Execute new security tests, private-memory storage/API tests, complete pytest suite, Node syntax and frontend regressions. Latest exact-head Actions run failed before runner allocation; no tests are verified.
- [ ] Verify Render/ASGI peer-address behavior; if visitors share a proxy peer address, throttle buckets may be shared. Do not enable private mode before this is understood.
- [ ] Complete remaining security review: GitHub token scope, encrypted Git history retention, cross-instance write conflicts, secret/key rotation and owner authentication/MFA limitations.
- [ ] Owner configures secrets and separately approves deployment only after review and tests. PR #116 remains draft/unmerged.



### Exact-head CI recheck — 2026-12-25 15:01 UTC
- Latest branch head at this checkpoint: `bca80a6c011be14a5998d7744df5daff8c2312db`.
- Push run `51803704227` / job `160152548973` and PR run `51803711706` / job `160152570453` both completed failure before runner allocation. Both job records show `runner_id=0`, empty runner name and `steps=[]`.
- No checkout, dependency installation, Python tests, Node syntax check or frontend tests executed. New authentication-throttle regression tests remain NOT VERIFIED.
- No runner rerun was initiated; repeated attempts without runner-capacity change have consistently failed before job steps. No spending or billing changes.



## 2026-12-25 — Private AI Memory security and UI continuation

- Verified through GitHub repository metadata that subediujwal/crypto-live-data-network is private; verified that private-ai-memory-store exists. The branch inherits the repository's private visibility. No Render credentials or Fernet key are configured and no hosted memory write has occurred.
- Hardened GitHubEncryptedMemoryStore to check repository metadata before reading/writing memory and fail closed unless GitHub returns private=true. Successful privacy verification is cached for 60 seconds; unavailable metadata also fails closed. Added a regression proving a public repository is rejected before the contents path or branch is accessed.
- Fine-grained token setup now documents GitHub-required Metadata read plus Contents read/write. No token, encryption key or password was created or exposed.
- Completed the website memory CRUD surface: create, list, search, edit, cancel edit and delete. Edit loads the authenticated entry and saves via PATCH with the existing same-origin mutation guard. Memory content is escaped before rendering and is not persisted in browser storage.
- Added frontend contract assertions for the edit/PATCH flow and updated checklist/README/PRIVATE_AI_MEMORY documentation.
- PR #116 remains draft/open/unmerged. Exact-head commit a04023894696431c6db1fa2393c74695832c8ca7; Actions run 51808404188 / job 160167500529 failed before runner allocation (runner_id=0, steps=[]). No checkout, pytest, Node syntax check or frontend test ran; tests remain NOT VERIFIED.
- Security review still has open items: shared Basic-auth/no MFA, per-process rate limiting, Git-history retention of old ciphertext, and live private-mode end-to-end verification after owner configuration. Production remains public and unchanged; no deployment, paid resource or trading action occurred.



### Exact-head private-memory verification checkpoint — 2026-12-25
- Latest PR #116 head after private-repository guard, edit UI, and documentation updates: 59f9f0f0927ce3ee3d3a5a3e6f76e1e115c950e1.
- Exact-head Actions run 51808633418 / job 160168226571 failed before runner allocation (runner_id=0, steps=[]). No checkout or test command ran. The previous exact-head run 51808404188 / job 160167500529 had the same result.
- Static source audit confirms the repository privacy guard executes before Contents API access; public repositories are rejected; same-origin mutation header is not CORS-allowed cross-origin; app CORS credentials are disabled; HTTP Basic uses hmac.compare_digest and per-peer failure throttling; memory content is HTML-escaped and not placed in browser storage.
- PR #116 remains draft/open/unmerged. The owner still must configure secrets, confirm password/key backup and separately approve private-mode deployment before runtime verification. No deployment has occurred.


## 2026-12-26 — Private memory visibility blocker

- [x] Recheck repository metadata and storage branch: project repository is public; private-ai-memory-store branch is public by inheritance; private-memory/store.enc is absent.
- [x] Confirm source code fails closed on public repository visibility; no private-memory write can occur against this repository.
- [ ] Owner creates a separate private repository for encrypted memory storage.
- [ ] After owner-provided repository exists, configure the environment variable through the approved secure interface only after code review and explicit deployment approval.
- [ ] Re-run full tests and verify encrypted round-trip, auth, conflict, no-store and failure paths against the separate private backend.


## 2026-12-26 — Private memory code verification

- [x] Reconcile private memory feature branch with current main; compare shows zero commits behind.
- [x] Exact-head CI on merge commit fbed65db1cfd6b02eff9e50d9147e336c734b922: 307 backend tests passed (1 warning), 30 frontend tests passed, app.js syntax check passed.
- [ ] Re-run CI after latest documentation-only updates and record final head.
- [ ] Owner creates a separate private repository; current project repo remains public and memory store fails closed.
- [ ] Perform real encrypted storage round-trip only after owner-approved secrets and deployment, without exposing credentials.
