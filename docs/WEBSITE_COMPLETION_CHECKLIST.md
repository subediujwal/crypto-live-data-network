# Website Completion Master Checklist

**Last updated:** 2026-12-25  
**Repository:** `subediujwal/crypto-live-data-network`  
**Active development branch:** `feat/signal-hardening-release`  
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
- [x] Exact-head CI passed on feature-branch commit `a4030c59fbe61ed09eaac63aeeb7e25296dcb1dc` (run 51683336561); live runtime/browser verification remains open.

## Active work queue — execute sequentially

### Step 1 — Stabilize current feature branch (P0)
- [x] Re-ran exact-head CI after dashboard-order and source-inventory test corrections; run 51683336561 passed JavaScript syntax, all backend tests and all frontend regressions on `a4030c59fbe61ed09eaac63aeeb7e25296dcb1dc`.
- [x] Fixed the stale section-order, retired Top 10,000 navigation, CoinLore-only source inventory and upstream 5xx mapping test failures without weakening assertions.
- [x] Reviewed PR #75 and the active branch diff; removed Top 10,000/Top Gainers/Top Losers frontend references while retaining global search, Top 100 overview, coin profiles, chart and research navigation.
- [x] Frontend regression tests verify global CoinLore search suggestions, Enter-to-search fallback, profile routing in a separate tab and retry/error handling; browser-device testing remains open in Step 7.
- [x] Frontend regression tests confirm the Top 10,000 directory and Top Gainers/Top Losers pages are absent and the browser uses global search rather than the 100-page snapshot.
- [x] Top 100 is retained as a separate CoinLore market-cap preview; source code and backend tests verify the 100-row contract.
- [x] Recorded exact-head commit, run ID, test totals and the remaining warning in the work log below.

### Step 2 — Verify every research route and data contract (P0)
- [x] Audited the public signal route, supported quote/symbol validation, shared 6/60s request budget, 15-second candle cache, fresh per-request trade, source/event/receipt timestamps, upstream error propagation and response contract.
- [x] Audited `/api/v1/research/binance-futures/{symbol}`: all nine sections expose exact source URL, provider timestamp, response receipt time, freshness age/status and errors; cache-hit freshness is recalculated and route/adapter limits are documented. See `docs/research/BINANCE_FUTURES_RESEARCH_PROVENANCE_AUDIT_2026-12-25.md`.
- [x] Verified the Futures panel explicitly labels the data as descriptive USD-M Futures research, not Spot, latest-trade verification or a BUY/SELL signal.
- [x] Verified and tested same-symbol Binance Spot 1h/4h/1d candle requirements, fresh Binance trade and rejection of mixed-venue fallback.
- [x] Added Binance server-time lookup with a short monotonic-clock cache; candle finality uses the exchange clock. Local-clock fallback is explicitly labelled and ineligible for BUY/SELL.
- [ ] Verify HOLD/no-opportunity output for missing candles, stale trade, quote mismatch, insufficient sample, malformed source data and restricted upstream access. Unit/API tests have been added for these cases, including no Bybit fallback after HTTP 451; see `docs/research/MARKET_SIGNAL_ELIGIBILITY_AUDIT_2026-12-25.md`. Exact-head CI is pending because GitHub Actions jobs are failing before runner assignment.
- [x] Verified response and UI describe the evidence score as a deterministic weight, not a probability or win-rate estimate.
- [ ] Add/retain deterministic unit and API tests for every eligibility and rejection condition. Coverage has been added for malformed/non-finite inputs, insufficient samples, stale trades, invalid timestamps, process-level HTTP 451 blocking and HOLD/no-opportunity API output; mark complete only after a real runner executes the exact-head suite.
- [ ] Exercise read-only live public endpoints from the permitted environment; document HTTP status, source, receipt time and any regional/provider restrictions. Never bypass 451/region blocks.

### Step 3 — Make research discovery and coin coverage dependable (P1)
- [ ] Test global search across common names, tickers, provider IDs, ambiguous tickers, pagination and zero-result queries.
- [ ] Verify search result identity and profile routing cannot silently map a ticker to the wrong asset.
- [ ] Verify each profile labels provider, market venue, quote currency, timestamp, history interval and missing fields.
- [ ] Test the profile's daily candlestick chart, empty state, range selector, resize behaviour and keyboard accessibility.
- [ ] Add a clear path from a selected coin profile to the matching venue-native Spot pair research; never guess pair symbols.
- [ ] Document the supported asset universe and provider coverage. Do not claim all 10,000+ coins are covered unless the global provider actually returns them.
- [ ] Verify provider attribution and licence/redistribution terms for every displayed field before public exposure.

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
| 2026-12-25 | Baseline audit | Active branch `feat/global-search-market-signals`; Global Coin Search, asset profiles, Futures research and 1h/4h/1d conditional signal UI/API found in source | Baseline recorded; later exact-head CI passed on a4030c59 |
| 2026-12-25 | CI regression correction | Commits `6fb98d11210f7171ba46212b166c93a6db3db071` through `a4030c59fbe61ed09eaac63aeeb7e25296dcb1dc` | Resolved stale section-order, Top 10,000 navigation, CoinLore-only inventory and upstream 5xx assertions; exact-head CI passed |

**Rule for future sessions:** Start at the first unchecked item in Step 1. Before editing, inspect the current branch, exact file contents and latest CI. After each discrete task, run relevant tests, audit the diff, update this checklist and the handoff, then proceed. Do not skip ahead while a P0 failure blocks reliable verification.


### 2026-12-25 verification update — conditional signal workspace

- Top 10,000 directory removal is implemented in PR #75; Global Coin Search and individual asset profiles remain.
- The public three-timeframe signal route is on-demand and bounded at 6 requests/60 seconds process-wide. It returns BUY/SELL only after strict same-venue, completed-candle, freshness, trend, momentum and structure gates; otherwise HOLD.
- Added visible Binance Spot attribution, official API Market Data Terms and CC BY-NC-SA 4.0 links to the signal workspace. Commercial/monetized use remains prohibited without separate written licensing permission.
- Exact-head CI run 51682404051 passed on commit 3e12cb93f3b007230d82cf46a8d9f91542781ff4, then the exact attribution-enabled PR head ab6cdd50b33f59cbdbc42180a67851bf98f4dfbe passed CI runs 51682557174 and 51682551765: backend tests, JavaScript syntax and frontend market-data regressions all passed.
- PR #75 is source-only. Do not deploy until the remaining P0 access/licensing gate is resolved, including Binance market-data public redistribution and non-commercial licensing clarification and the public/private access decision.


| 2026-12-25 | PR #75 exact-head verification | Commit ab6cdd50b33f59cbdbc42180a67851bf98f4dfbe; CI 51682557174 and 51682551765 | Passed backend tests, frontend syntax and frontend market-data regression suites; attribution and license notice included. Source merge may proceed after review; production deployment remains blocked by P0 access/licensing gate. |


## Source licensing review — 2026-12-25 (release-critical)

- CoinLore's official API page states that its API is free for personal and commercial use, does not require a key or monthly quota, recommends steady polling around one request per second with caching, and asks for a visible link attribution. Apply this only to API-sourced data and preserve the attribution in the UI. See https://dev.coinlore.com/cryptocurrency-data-api.
- Binance's official API Market Data Terms version 1.0, last updated 4 December 2026, place Datasets under CC BY-NC-SA 4.0, require the same license and attribution for redistributed derivative work, exclude commercial use without a separate written enterprise license, prohibit hosting or commercial exploitation of raw/derivative data feeds, and prohibit signal distribution to third parties for direct or indirect compensation. See https://bin.bnbstatic.com/static/cms/cg08ou2ak0tn7mcplvfg/file/357e770240217327e18cb0709bffb5012253c00efaa7b52eb96add4d2fdb99c9.pdf.
- **Release gate:** do not monetize, sell, sponsor, advertise, or distribute paid/compensated signals using Binance-derived data. Before public release, obtain written clarification that the planned non-commercial public website display of derived signal scenarios and chart/candle data is permitted, or replace the signal source with a provider whose API license clearly permits the intended public redistribution. This is a compliance gate, not a code/test failure.

### Recent verification notes

- **Step 1 exact-head CI:** commit `a4030c59fbe61ed09eaac63aeeb7e25296dcb1dc`, run [51683336561](https://github.com/subediujwal/crypto-live-data-network/actions/runs/51683336561): JavaScript syntax passed; backend 254 passed / 1 warning; frontend 22 passed / 0 failed.
- **Step 2 signal-level review:** commits `8e422fee82acf70595c2e7b48bbac87616be8178` and `de2b90e42937ca5f55a9dab8e9da670f30e68120`, CI runs 51682651775 and 51682658575: BUY/SELL invalidation pivots now sit on the correct side of the verified trade; tests passed.
- **Step 2 exchange-clock finality:** commits `92c362f4d8fdfcf2124217417ee2873b43f1a429` through `a4030c59fbe61ed09eaac63aeeb7e25296dcb1dc`, run 51683336561: Binance server time controls candle completion; local-clock fallback is ineligible for directional scenarios.
- **Source licensing review:** CoinLore API terms require visible attribution; Binance API Market Data Terms v1.0 (2026-12-04) impose CC BY-NC-SA 4.0/non-commercial and redistribution restrictions. Public display clarification remains a P0 gate.



## Branch and PR continuity — 2026-12-25

- PR #75 is merged into `main` at `0e824bc1812378bb3fa7cc7d148483065f5a7151`. Its main-branch code includes Global Coin Search, separate coin profiles, Top 10,000 frontend retirement and conditional BUY/SELL/HOLD research UI/API.
- Follow-up hardening is isolated on `feat/signal-hardening-release`, created directly from the latest main commit `b107e885e0d8dd03b3b1b9c8b509116c67437745` as a clean one-commit branch. It contains 20 reviewed file-level changes relative to the latest main tree; the current main README, data contract and continuation audit are preserved. The older `feat/global-search-market-signals` branch is historical; do not continue work there.
- Next release workflow: exact-head CI on `feat/signal-hardening-release`, review the resulting PR #76 diff, then merge only after CI and licensing/access gates are clear. Production deployment remains a separate action.


### 2026-12-25 — Futures provenance/freshness audit complete

- Audited all nine Binance USD-M Futures sections and documented endpoint URLs, timestamp fields, receipt semantics, freshness thresholds, cache behavior, section states and request limits in `docs/research/BINANCE_FUTURES_RESEARCH_PROVENANCE_AUDIT_2026-12-25.md`.
- Corrected section receipt timestamps to be captured after each response; error source links now retain the exact query parameters.
- Cache hits now recompute section age/status/coverage without mutating the cached report, preventing stale data from remaining labelled fresh inside the 60-second cache.
- Candle finality now prefers Binance server time, accepts only a fresh premiumIndex timestamp as an explicit fallback, and rejects stale fallback timestamps. The UI displays the finality reference.
- HTTP 451 now blocks further Binance Futures requests for the process lifetime; no retries or region bypasses are attempted. The UI displays upstream HTTP status.
- Added tests for receipt time, source URLs, cache freshness, finality fallback, stale fallback rejection and 451 no-retry behaviour.
- Exact-head CI run 51684610716 passed on 9fc3793df13801c2148550616dbddeec7e35f439: 259 backend tests passed (1 existing warning), JavaScript syntax passed, and 22 frontend regressions passed.


### 2026-12-25 — Spot signal restriction hardening and CI runner incident

- Added process-lifetime HTTP 451 blocking to the Binance Spot adapter. No further Binance requests are sent after a regional/provider restriction.
- Changed the multi-timeframe loader to avoid Bybit fallback after Binance HTTP 451 and to return explicit unavailable timeframe rows rather than raising a generic 503 when no source data is available. The signal API can therefore return HOLD/no-opportunity with upstream status and reasons.
- Added upstream status/retry metadata to timeframe reports, HOLD reasons and UI rows.
- Added unit/API tests for malformed candle timestamps, non-finite momentum inputs, malformed trade price, insufficient candle sample, stale trade, HTTP 451 no-fallback and no-opportunity response.
- The last passing exact-head CI run for the Futures provenance audit is 51684610716 on 9fc3793df13801c2148550616dbddeec7e35f439 (259 backend, syntax and 22 frontend tests).
- Newer GitHub Actions runs 51685424925 and 51685642247 failed before any step ran: GitHub reported runner_id=0, no runner_name and an empty steps list. This is a runner-allocation/infrastructure failure, not a test assertion result. Do not claim the new Spot signal tests passed until a runner executes them.
- The Render API service remains on older live commit b59541ace443f72e92504773c18f96427c7bc421; auto-deploy is disabled. No production deploy was triggered. Direct endpoint access through the current web inspection environment was unavailable, so live provider checks remain open.
