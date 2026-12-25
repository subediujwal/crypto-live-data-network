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


### 2026-12-25 — Hourly research provider provenance and refresh semantics

- [x] Re-audited the actual API, Binance/Bybit candle adapters, browser workspace, process-local cache/history and manual archival workflow. The live report is generated on demand; complete snapshots cache 3600 seconds, partial 300 seconds, unavailable 60 seconds. The GitHub archive workflow is manual-only with no cron schedule.
- [x] Binance Spot candles now use Binance server time for completed-candle classification and include the finality reference/timestamp. HTTP 403/418/429/451 do not trigger Bybit fallback.
- [x] Bybit Spot can be used only for other Binance availability failures, remains separately attributed, and uses its own Bybit response server time. Bybit 403/418/429/451 restrictions retain their own status, Retry-After and primary-source failure details.
- [x] Hourly report cards use actual candle venue and only display a trade observation when both venue and symbol match the candle window. Historical candles remain live_verified=false.
- [x] Browser refresh is a single TTL-based recheck while the Hourly Research view remains open and browser visible; it pauses off-view/hidden. UI, README and data-contract wording now say on-demand/cache rather than automatic/scheduled.
- [x] Per-symbol history records actual venue, source URL, source timestamp, finality reference/time, receipt time, fallback state and cache metadata. Added mixed-venue history tests.
- [x] Added backend regressions for exchange-clock forwarding, no-fallback on Binance restrictions, Bybit fallback restriction preservation; frontend regressions for venue matching/no cross-venue trade, TTL scheduling and manual-only workflow; hourly history tests for mixed sources.
- [x] Added docs/research/HOURLY_RESEARCH_AUDIT_2026-12-25.md, updated README and DATA_CONTRACT, and updated Priority 4 in the website completion checklist.
- [ ] Exact-head tests remain NOT VERIFIED. Latest push run 51803858409 / job 160153040752 failed before runner allocation: runner_id=0, empty runner_name, steps=[]. No pytest, JavaScript syntax or frontend test ran.
- [ ] Live Binance/Bybit data and desktop/iPhone rendering remain NOT VERIFIED. No deployment, merge, paid service, secret or trading feature was used.



## 2026-12-25 — Hourly research source-integrity takeover

- Draft PR #117: https://github.com/subediujwal/crypto-live-data-network/pull/117, branch feat/hourly-research-refresh-provenance-20261225, exact code/documentation head 1f21e6ba3235ebfa55a81319090f8f2eef115158 at this checkpoint. It remains open/unmerged.
- Reworked /api/v1/research/summary so every request obtains/uses the selected venue's exchange clock, even on the 15-second raw-candle cache path. Cached windows are revalidated before indicator calculation; indicators are recalculated from recomputed completed candles.
- Binance is primary. HTTP 403/418/429/451 still stop fallback. Other Binance availability/data-integrity failures may use separately attributed Bybit Spot candles after obtaining Bybit V5 server time. Binance trade data is never mixed with Bybit candles.
- Shared candle validators now enforce venue/symbol/timeframe identity, fixed-interval alignment, contiguous spacing, Binance inclusive vs Bybit exclusive close boundaries, OHLCV integrity, at least 34 completed candles, latest-close age no more than one interval + 15 seconds, and receipt age no more than 30 seconds (5-second future tolerance).
- Binance kline open/close timestamps and trade counts, plus Bybit server/kline timestamps, reject boolean/fractional coercions. Bybit server time has a 5-second cache.
- Source timestamp now identifies the last completed candle close, with venue-specific semantics; completion_time_timestamp separately identifies the exchange clock. Hourly history preserves source semantics, freshness and completed/raw/requested counts.
- UI now shows last completed close, completed/raw candle counts, candle age at snapshot and "TRADE VERIFIED AT SNAPSHOT" rather than implying that an old cached snapshot is currently live.
- Removed the inaccurate scheduled_interval_hours claim. This branch has no background collector, GitHub Actions archival workflow or cron schedule. Separate draft PR #118 proposes scheduled persistence; it is not adopted, merged or deployed, and must not be enabled without confirming no-cost quota and owner authorization.
- Regression coverage added/updated for Binance and Bybit timestamp validation, Bybit server clock, stale cache revalidation, Bybit fallback provenance, history metadata, hourly UI and on-demand metadata. Exact-head Actions run 51807377977 / job 160164252926 failed before runner allocation (runner_id=0, steps=[]); no checkout or test command ran. All tests remain NOT VERIFIED.
- No live public endpoint request, production change, merge, deployment, paid resource, secret or trading capability was used.



### Exact-head verification checkpoint — 2026-12-25
- Latest PR #117 head after the memory/handoff/checklist/audit updates: `ffb1d6429c3526b03f4492cfc80760670ace6a29`.
- Exact-head PR Actions run `51807615154` / job `160164986742` completed failure before runner allocation: `runner_id=0`, `steps=[]`. No checkout, dependency installation, pytest, Node syntax check or frontend test ran.
- The earlier code-head run `51807377977` / job `160164252926` had the same no-runner result. No test pass is claimed.
- The on-demand hourly source-integrity implementation is committed, but remains draft and unmerged. Provider licensing, live public-endpoint verification, desktop/iPhone visual review and exact-head test execution remain open.
