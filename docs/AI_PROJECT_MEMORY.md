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
