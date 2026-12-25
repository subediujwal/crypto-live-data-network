# AI Project Memory — Crypto Live Data Network

Last updated: 2026-12-25

## Mission and restrictions
Build a reliable, secure cryptocurrency market-data and research workspace for ChatGPT decision support. Research only: no automated trading or order placement. Never spend money, create paid resources, expose secrets, weaken security, or merge/deploy production without explicit owner approval. Never claim stale, fallback, cached, simulated or incomplete data is verified live.

## Current production baseline
- Main branch: `main`; repository: `subediujwal/crypto-live-data-network`.
- Website is served by FastAPI with native HTML/CSS/JavaScript.
- Existing Top 100 endpoint: `GET /api/v1/coins/top-market-cap` (aggregated CoinPaprika with labelled CoinLore fallback).
- Existing venue-native BTC/ETH price endpoints: `GET /api/v1/last-trade/coinbase/{product_id}?max_age_seconds=30`.
- Existing homepage previously showed only a workspace introduction. Existing research sections include Global Coin Search, Top 100, Coinbase candles, exchange comparison, Technical Analysis, Futures research and conditional BUY/SELL/HOLD scenarios.
- Existing conditional signal evidence scores are not probabilities. The homepage must not imply predictive accuracy.

## Owner priority: homepage redesign
- Feature branch: `feat/homepage-market-dashboard-20261225` based on main.
- Dark, responsive market-dashboard layout inspired by owner screenshots from CoinMarketCap, Binance, Kraken and Polymarket.
- Displays Coinbase BTC/ETH latest-trade prices and status labels; Top 100 market leaders; Top 100-scoped 24h gainers/losers; research, charts and search shortcuts.
- Market movers use the existing Top 100 aggregated response only, exclude known stablecoins, and show source/receipt time. They are not represented as universal market movers or executable exchange prices.
- No total global market-cap figure is invented; no hardcoded sample prices; no new provider/API key; no background polling or trading features.
- Modified: app/web/index.html, app/web/app.js, app/web/styles.css, tests/frontend_market_data.test.cjs, plus project docs.
- Frontend regression tests are authored but exact-head execution remains pending. Do not call them passed until CI or local test execution proves it.
- No production merge/deployment performed.

## Existing unresolved work
- Hourly research page previously returned HTTP 503 / not scheduled in owner screenshots; production still requires separate diagnosis.
- Top 10,000 page previously stuck at 0/100; its browser UI is retired in current main. Do not restore the heavyweight directory.
- Technical Analysis candle finality metadata needs server-time verification and better provenance UI.
- GitHub Actions has previously failed before runner allocation with empty steps; if repeated, document as infrastructure failure, not test failure.
- Public data redistribution/licensing must be cleared before commercial/public release.

## Next steps
1. Inspect exact homepage feature diff and run node --check, frontend test suite, and full backend pytest on the exact branch head.
2. Fix any test or UI regressions; add test evidence to this memory, checklist and handoff.
3. Perform browser smoke checks at iPhone and desktop widths, including provider failures and stale data.
4. Create/update a draft PR for owner review. Keep production merge/deployment blocked until explicit approval.
5. Resume other website checklist items sequentially after homepage review.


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


## Homepage data-integrity follow-up — 2026-12-25
- Reviewed the homepage market-board renderer on the correct feature branch.
- Found that JavaScript numeric coercion treated a missing 24h percentage change (null) as zero, which could display a false 0.00% change and allow incomplete records into the movers pipeline.
- Updated renderHomeMarketBoard() to treat null, undefined, empty and non-finite 24h changes as unavailable; missing-price rows are excluded rather than coerced to zero. Movers now use the same validated change parser for filtering and sorting.
- Added a focused frontend regression test covering null change, null price, stablecoin exclusion and correct positive/negative movers.
- Exact-head automated execution is still required; previous GitHub Actions failures occurred before runner allocation and did not execute tests. No merge or production deployment.


## Exact-head CI result after homepage integrity follow-up — 2026-12-25
- Updated feature head: 71ed79b8f58bb76b6d557bf9581250e3c5cf23f1.
- Push workflow run 51766064172 completed as failure; its job 160032180353 has steps=null and no runner execution. No dependency installation, JavaScript syntax check, frontend test or backend pytest ran.
- This is another runner provisioning/infrastructure failure, not a code test failure. Exact-head automated verification remains NOT VERIFIED.
- Do not spend money or upgrade Actions. Keep PR #100 draft and production unchanged until the owner approves release and CI can execute.


- Follow-up exact-head push run 51766162647 on commit 19ff69b2351881a6d17bd70a643b09998dd31a09 also terminated before runner allocation; job 160032497461 returned steps=null. No commands ran. Automated tests remain NOT VERIFIED.

- Documentation-only head 9996dd3a1c3ef162bbfe456a714518979ea08e87 also triggered workflow 51766230563; job 160032717007 completed failure with steps=null. This confirms runner allocation remains unavailable; no tests ran.


## 2026-12-25 — Homepage dashboard release (owner-authorized)
- Owner explicitly authorized merging PR #100 and deploying to the original production URL: https://crypto-live-data-network-api.onrender.com/.
- Confirmed repository: subediujwal/crypto-live-data-network; PR #100 (feat: redesign homepage as dark crypto market dashboard) was marked ready and squash-merged successfully.
- Merge commit: 5d40f46b5c4d5525d1bfde9d41b88ff7fb0c5b6d. The exact merged commit was checked out by the original Render service from branch main.
- Original Render service: srv-dcme15bl550s738dak50; autoDeploy remains disabled. Manually triggered deploy dep-dcn3tv56e07s73eoa8lg. Render build succeeded and deploy status is live; deploy-ended event reports succeeded at 2026-12-25T10:02:15Z.
- Release contents: responsive dark market-dashboard homepage, Coinbase BTC/ETH latest-trade cards, source-labelled Top 100 market leaders and movers, explicit freshness/provenance, coin profile navigation, and nullable price/change integrity handling.
- Verification limitation: GitHub Actions exact-head run 51766287625 failed before runner allocation; job 160032903888 has steps=null. Automated tests were NOT executed and must not be reported as passed. Prior source-level syntax/static checks remain the only local verification.
- Post-deploy discrepancy requiring follow-up: the web retrieval inspection of the public root URL still returned the previous research-first homepage content even after Render reported the new commit live. This may be retrieval/cache staleness, but end-user browser rendering has not yet been independently confirmed. Ask owner to hard-refresh / use a private tab and capture screenshot if old view persists; then inspect actual response/cache/static asset paths before further changes.
- Do not redeploy for documentation-only commits; Render autoDeploy is off. Do not modify the separate New-research repository.


### 2026-12-25 — Technical Analysis Binance kline integer-integrity audit
- Independent source review found the Binance Spot kline adapter used `int()` directly on open/close timestamps and `trade_count`. This could coerce booleans, truncate fractional floats, and allow a malformed trade-count conversion to escape as a raw ValueError (which the single-timeframe route could misclassify as client HTTP 422).
- Fixed adapter parsing to require integer-shaped timestamps/counts, reject booleans and fractional floats, and reject negative trade counts. Invalid provider metadata now raises ExchangeDataError so the API classifies it as an upstream-data failure. Added six parameterized adapter regressions covering boolean timestamps/count, malformed count text, negative count and fractional count.
- Commit: `2f935791af021089f33beb2a677968e0e767a862` on `fix/technical-analysis-server-time`, PR #115 remains draft/open/unmerged.
- Exact-head PR Actions run `51802432042` / job `160148505729` failed before runner allocation: `runner_id=0`, empty runner name, `steps=[]`. No test executed. CI remains NOT VERIFIED; exact evidence and no-cost help are recorded in issue #112.
- Static source inspection confirms the strict integer parser and regression cases are present. A separate review of the candle-window status found it intentionally reports whether the requested raw input window was returned; completed candle count is separately disclosed and indicators filter to `is_closed=True`. No change made to that status semantics.
- Next: continue independent TA route/cache/UI review, then verify exact-head full pytest/Node suites on a functioning no-cost runner. Do not merge/deploy or purchase resources.



### 2026-12-25 — Technical Analysis completed-window status correction
- Independent route review confirmed the indicator function filters candles with `is_closed=True`, but the API's `window_status` was computed from raw candle count. A response containing the requested number of raw rows but one still-forming candle could therefore be labelled `complete` even though the completed indicator window was one candle short.
- Changed completeness to compare `len(completed)` against the requested limit. A raw 60-row response with 59 completed candles now reports `partial_candle_window` / `freshness.status=partial`, while the indicator sample remains 59 completed candles.
- Added an isolated-symbol API regression asserting raw count, completed count, indicator sample size and partial status.
- Commits: `0d5c0bad59257c68b65a3dfcef45a74949b00172` (route) and `58a7ee1c2ada26e8a1a9f49892e280bab884198c` (regression), on `fix/technical-analysis-server-time`; draft PR #115.
- Exact-head push/PR Actions attempts continue to fail before runner allocation. Run `51804189148` / job `160154101881` and run `51804207596` / job `160154162889` show `runner_id=0` and `steps=[]`; no test command executed. This fix is source-reviewed but NOT TEST-VERIFIED.
- No live Binance call, production change, merge, deployment, paid resource or trading action.



## 2026-12-25 — Private multi-timeframe analyst candle-finality hardening
- Independent audit found the private five-timeframe analyst path still called the candle cache without a Binance server-time reference. The adapter classified candle closure using local receipt time; the report then trusted `completed_candles_only` and did not independently revalidate candle continuity, OHLCV, source age or receipt age. This was weaker than the single-timeframe Technical Analysis path.
- The analyst route now obtains one Binance server-time reference before launching its five timeframe jobs. If the clock is unavailable/restricted/invalid, it fails closed before fetching candles; it never falls back to local time.
- Each timeframe now revalidates exact fixed-interval alignment and Binance inclusive close boundaries, full-window continuity, finite/positive OHLCV, completed-candle count, latest completed-candle age (one interval + 15s), and response receipt age (30s). It recomputes `is_closed` from the shared exchange clock even on cache hits and calculates indicators only from completed candles.
- Analyst output now preserves the finality reference, completion clock, raw/completed counts and source/receipt freshness per timeframe; the API contract also exposes the shared Binance server-time timestamp.
- Added API regressions for no local-clock fallback when Binance server time is restricted, 249 completed observations from a 250-row window with the forming candle excluded, and per-timeframe finality/freshness metadata. Updated existing analyst fixtures to provide realistic contiguous, timestamped OHLCV windows.
- Additional Technical Analysis correction: a raw candle count equal to the requested limit is no longer sufficient to label a window complete; completeness is based on completed candles, with a regression for 59 completed out of 60 raw rows.
- Code/test commits include `cf31a9d08f6dd43b4a648611f26d1176923c60af`, `aeb51777214106005e43548b4de54b7e15a47e58`, `23d8e44b09ae68f86b4204f2a333cfcdb4644c7c`, `8bdc58824005da2ecc7ac3b9a02644659a267494`, `9b19f362b98fc16161fb458d773fba70cb018894`, `46d9cd5ffe9181e09ceaf50dd92efe25f17548cd`, `19cf01a81fbd608cf421b7c64f7b744c21a6a3ed`, and `dce89b0e44aa648840d58fd948b082d0bfb3138e`, on `fix/technical-analysis-server-time`; draft PR #115.
- Exact-head PR Actions run `51804639921` / job `160155541531` failed before runner allocation (`runner_id=0`, `steps=[]`). No pytest, JavaScript syntax or frontend regression command executed. All new and existing tests remain NOT VERIFIED.
- Source-level review only; no live Binance request, production change, merge, deployment, paid resource or trading action.



### 2026-12-25 — Analyst partial-window coverage semantics and exact-head CI
- Refined analyst coverage semantics: all five timeframe analyses may be usable with 249/250 completed candles each, but the report's `candle_coverage_status` is now `partial` when any required timeframe's requested candle window is missing a completed candle. Conditional scenarios remain possible only because each timeframe still has at least 34 validated completed observations; this is not labelled complete coverage.
- Added API assertions for per-timeframe input/completed counts, freshness, finality metadata and partial aggregate coverage.
- Latest feature head: `71c41558bd274b8d26653fd450cd9a789ac9b61c`. Exact-head PR Actions run `51804792492` / job `160156032509` completed failure before runner allocation (`runner_id=0`, `steps=[]`). No test command executed.
- Private analyst clock/finality changes and the aggregate partial-coverage correction remain source-reviewed only; tests NOT VERIFIED. PR #115 remains draft/open/unmerged and production is unchanged.


## 2026-12-25 — Research Summary and Hourly Analysis finality follow-up
- Extended exchange-server-time finality beyond the single-timeframe Technical Analysis route to `GET /api/v1/research/summary/{symbol}`, which also feeds the hourly research report. The route obtains Binance server time, validates fixed-interval alignment and close-boundary convention, continuity, OHLCV integrity, at least 34 completed candles, and latest completed close age (one interval + 15 seconds). Indicators receive only completed candles.
- If Binance candle evidence is malformed/stale/unavailable, a separately attributed Bybit Spot candle fallback is allowed. Binance 403/418/429/451 restrictions are never bypassed. Binance trade observations are never combined with Bybit candles. Cached candle age is added before response; stale cache is rejected.
- Added fixed interval configuration including Monday-UTC weekly offset; calendar-month intervals are rejected. Added regressions for exchange-clock use, restriction no-fallback, fresh Bybit fallback, stale Bybit rejection, monthly interval rejection and weekly alignment.
- Corrected Hourly Analysis semantics: this is an on-demand 1h research snapshot cached in process memory, not a cron-scheduled hourly job. Removed the misleading `scheduled_interval_hours` field, added an explicit no-cron limitation, and changed the UI to show cache refresh eligibility instead of a scheduled next-run time.
- Updated the remaining limited-trade regression fixture to use timestamped candles and the server-time adapter signature.
- Current code/test commit for the fixture correction: `6f0ef5572e5a09229c86da0a4faf8181681af530` on `fix/technical-analysis-server-time`, draft PR #115. This branch also contains the concurrent analyst finality work documented above.
- Exact-head PR run `51804915657` / job `160156413398` failed before runner allocation: `runner_id=0`, empty runner name, `steps=[]`. No pytest, Node syntax or frontend test executed. All full-suite verification remains NOT VERIFIED; this is the same GitHub Actions infrastructure blocker, not a code-test failure.
- Static source re-fetch confirms the new routes, weekly interval helper, on-demand UI copy and updated test fixture are present. No live provider call, merge, deployment, paid runner or trading action.



### 2026-12-25 — Analyst contract requires explicit Binance exchange-clock finality
- Hardened the pure analyst report normalizer so a timeframe is not counted as successful merely because its analysis contains 34+ samples. It now requires both `completed_candles_only=true` and `finality_reference=binance_server_time`; rows based on local receipt time or missing finality metadata are excluded and listed as missing.
- The aggregate quality summary now exposes `exchange_clock_finality_timeframes`, allowing downstream consumers to verify the number of accepted timeframes with explicit exchange-clock provenance.
- Added unit regressions for false completed-candle metadata, local-receipt finality and missing finality references; added API regressions for stale/gapped cached analyst candle windows.
- Latest exact feature head `979c40cb4219b8741b4bde750c254201d526f8b5`; PR run `51805142319` / job `160157122074` failed before runner allocation (`runner_id=0`, `steps=[]`). No test command ran. The stricter analyst contract remains NOT TEST-VERIFIED.


### Remaining public multi-timeframe API risk — 2026-12-25
- Separate public `GET /api/v1/analysis/multi-timeframe/{symbol}` still defaults `require_server_time=false`. The Binance adapter uses local receipt time when no `server_time_ms` is supplied, so direct API consumers can receive locally-finalized candle evidence through this legacy endpoint.
- Website source audit found the frontend does not call this endpoint directly; it calls the public signal endpoint, and the private analyst/signal paths explicitly require exchange-server time. This does not remove the risk for direct API consumers.
- The legacy multi-timeframe candle cache also needs source-age/finality revalidation on cache hits. Required follow-up: make exchange time mandatory and reject explicit false; validate each timeframe's continuity, OHLC, completed-candle count and source age; add cache-age revalidation; prohibit fallback after Binance 403/418/429/451; add regression tests for default/false mode, clock failure, stale cache and fallback provenance.
- Finding recorded in GitHub issue #112. No code changed for this audit finding; no merge/deployment. Keep this endpoint out of decision-grade claims until fixed and tested.


### Public multi-timeframe local-clock bypass closed — 2026-12-25
- Commit `f4afbe1807f53be1e9f1dcaf2df1cb69bb137168`: public `GET /api/v1/analysis/multi-timeframe/{symbol}` now defaults to `require_server_time=true` and rejects explicit false with HTTP 422.
- If Binance server time fails transiently, Binance klines are not called with `server_time_ms=None` (the adapter's local-receipt-time path). Separately attributed Bybit candles may be used with Bybit response server time. Binance 403/418/429/451 restrictions still stop fallback.
- Added regressions for default server-time mode, explicit local-clock rejection, transient clock failure with Bybit fallback, and no fallback after Binance 429.
- Exact-head push run `51805812503` / job `160159232659` failed before runner allocation (`runner_id=0`, `steps=[]`). No test command executed; NOT TEST-VERIFIED.
- Remaining public multi-timeframe follow-up: validate continuity/OHLC and latest completed candle age for every timeframe, then add cache-age/finality revalidation on cache hits. The local-clock bypass is closed, but the route is not yet release-cleared for decision-grade use.
- Evidence recorded in issue #112. No merge/deployment.
