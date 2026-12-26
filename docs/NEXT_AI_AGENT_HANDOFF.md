# Next AI Agent Handoff — Crypto Live Data Network



## 2026-12-26 — Provider terms comparison

Created docs/research/PROVIDER_DATA_LICENSE_REVIEW_2026-12-26.md. Official current terms/documentation reviewed for Binance, Coinbase, OKX, Gemini, Kraken and Bitstamp. No alternative exchange is cleared for hosted ChatGPT access. Kraken is the strongest technical candidate (public REST OHLC/trades and WebSocket trade-triggered ticker) but its current Global Terms require prior permission for other purposes and restrict third-party availability; seek written clearance at marketdata@kraken.com. Bitstamp needs written clarification at partners@bitstamp.net. Coinbase AI restrictions, OKX third-party market-data limits, and Gemini redistribution restrictions make them unsuitable without express agreements. No provider endpoints were probed and no new source enabled.

## Highest-priority new blocker — Binance provider terms (2026-12-26)

Binance API Market Data Terms v1.0, updated 2026-12-04, include a standalone prohibition on hosting datasets or derivative real-time/historical feeds (section 4.3). The license/terms interaction in section 3.3 and non-commercial research language in 4.1 make written clarification essential. Do not enable Binance or deploy the branch until written permission/clarification covers the hosted API and ChatGPT-assisted research use.

On `fix/research-scan-reliability`, a default-off `BINANCE_DATA_ACCESS_ENABLED=false` policy gate now blocks all Binance Spot and USD-M Futures direct endpoints and research/analysis paths before upstream calls. It returns 503 with policy-gate diagnostics. /data-quality now shows both Binance sources unavailable while off. `.env.example`, README, and provider audit were updated. Tests were authored but not executed; CI runner issue remains.

Official terms: https://bin.bnbstatic.com/static/cms/cg08ou2ak0tn7mcplvfg/file/357e770240217327e18cb0709bffb5012253c00efaa7b52eb96add4d2fdb99c9.pdf


## P0 — Latest runner/scheduling handoff

## P0 — Hourly research scan: runner and schedule blocker

**NOT VERIFIED COMPLETE.** Detailed trace is in `docs/research/RESEARCH_SCAN_RELIABILITY_AUDIT_2026-12-25.md`.

- Latest exact-head GitHub Actions run inspected: `51812577070`, job `160180785115`, head `99d70e3bff6805f77b7130bd91007c931af2fc46`. Job data has `runner_id=0`, empty runner/group names, `runner_group_id=0`, requested label `ubuntu-latest`, `steps=[]`, and no downloadable logs (`BlobNotFound`); it failed within 9 seconds before checkout or tests.
- One rerun of the previous exact-head job also failed with the same runner/group zero and no steps. This is a hosted-runner allocation failure, not a code/test failure or test pass. GitHub public status showed Actions operational/no public Dec 25 incident; account/workspace budget, billing, policy or runner backend cause remains unknown.
- Owner action: check GitHub account/organization Billing & licensing, Actions included usage/budgets, spending caps and payment/policy notices. If no visible cause, contact GitHub Support with run `51812577070`, job `160180785115`, `runner_id=0`, empty runner group, `steps=[]` and `BlobNotFound`. No paid upgrade or runner change is authorized.
- Local isolated harness: 25 publisher/cache/cached-report tests passed. It is a copied source/test subset, not full repo pytest or exact-head CI.
- Render Cron is not free (Render free service types exclude Cron; Cron service minimum $1/month). Free external HTTP schedulers can only ping the API; they cannot run this Python publisher or commit the durable `latest.json`/history archive, and their timing is not guaranteed. No external scheduler account was created or configured.
- GitHub hourly cron remains declared only on draft PR #121. Main remains manual-dispatch-only. No actual scheduled run on main is verified.
- Historical Render evidence still supports—but does not prove—a Binance 418/429 shared-cooldown root cause. Current live endpoint results for the five symbols remain unverified. Issue #120 remains open; production remains unchanged and auto-deploy disabled.


## Latest P0 handoff — Hourly research scan reliability (2026-12-25)

**Not verified complete.** Detailed audit: `docs/research/RESEARCH_SCAN_RELIABILITY_AUDIT_2026-12-25.md`. Issue #120 and draft PR #121 remain open.

- Scope: only `subediujwal/crypto-live-data-network`, active branch `fix/research-scan-reliability`. Do not inspect or modify `subediujwal/New-research`.
- PR #121 now includes structured upstream diagnostics, bounded retry/Retry-After, fail-closed restriction handling, venue-specific cooldowns, strict candle integrity/freshness validation, same-venue fresh-trade checks, exact scan accounting, stale cache invalidation, bounded scan/report locks, request budget, report history and an hourly cron declaration.
- New historical Render evidence: deployed commit `b59541ace443f72e92504773c18f96427c7bc421` returned HTTP 503 twice for each of five symbols on 2026-12-24; each retry followed ~8 seconds later. That deployed route was Binance-only and mapped upstream 418/429 to public 503. Shared Binance cooldown (120s for 418 / 60s for 429 without Retry-After) makes a Binance rate-limit/IP restriction the strongest hypothesis, not a confirmed upstream status.
- Old publisher discarded response bodies and Retry-After; old logs have only Uvicorn status completions, no error detail. Exact upstream 418 vs 429 cannot be recovered.
- Focused local isolated harness: 25 tests passed (publisher/cache/cached-report helper subsets under `/tmp/cldn-check`). Not full repository pytest or exact-head CI.
- Exact-head Actions still fails before test steps (`steps: null`, no logs). Full backend/frontend suites have not run successfully.
- Current Render and direct Binance/Bybit API reads are blocked by DNS/request access from this execution environment. No current live result is claimed for any symbol.
- Cron is present only on PR #121; `main` remains manual-dispatch-only. Do not call scheduling fixed until an actual scheduled run occurs on main.
- Render production remains on `f36c456d9daba2ee373a981953fba6f6c0f85a5e`, free plan, auto-deploy disabled. No merge, deployment, paid resource, secret operation or trade occurred.

Next contributor: re-check current PR head/Actions, obtain a free runner execution, test the five live summary endpoints, verify a real scheduled archive, sequence overlapping PRs #119/#118/#117, and only deploy after explicit approval. Keep Issue #120 open.


**Current status — 2026-12-25 (verified from GitHub main)**

**Market search and Technical Analysis audit — 2026-12-25**

- The original website's Global Coin Search is already integrated inside section#markets. It supports CoinLore text search and numeric provider-ID lookup, pagination, loading/empty/error states, and separate-tab research profiles. Avoid building a duplicate search component. Ambiguous-ticker correctness still needs a dedicated regression fixture.
- The Technical Analysis flow is traced. The main issue is that /api/v1/analysis/binance/{symbol} does not pass Binance server time into get_klines, so candle finality uses local receipt time. The API also omits latest completed candle close/finality metadata, and the frontend hides source/cache/freshness details.
- PR #88 already includes candle-continuity work relevant to this path; inspect and reuse it rather than duplicating validation. PR #88 remains draft/unmerged and its CI is unverified.
- Full audit: docs/research/MARKET_SEARCH_AND_TECHNICAL_ANALYSIS_AUDIT_2026-12-25.md. No application code changed in this audit.

- Repository: `subediujwal/crypto-live-data-network`; active branch: `main`.
- Latest completed website stabilization: PR #75 merged as `0e824bc1812378bb3fa7cc7d148483065f5a7151`. Exact-head CI run `51682692783` passed. Global Coin Search, separate-tab profiles, Top 100, and conditional BUY/SELL/HOLD workspace remain; Top 10,000 and Gainers/Losers frontend paths are retired.
- Latest Futures provenance correction: PR #77 merged as `a6ad9a0fa81254d55eb837ddc4e902c2ea29f8a8`; exact-head CI `51683051986` passed 243 backend tests / 1 warning and 22 frontend regressions. Receipt time is captured after the upstream response.
- Latest Spot signal integrity correction: PR #78 merged as `114cd6e41735571da47e3386f5bf551af798af03`; exact-head CI `51683629862` passed 249 backend tests / 1 warning and 22 frontend regressions. The directional signal requires Binance server-time-verified candle completion; if `/api/v3/time` fails, local-clock candles cannot produce BUY/SELL.
- Latest bounded-fetch correction: PR #80 merged as `2469cdf6fea76aef9162cbd0cc694ba5f359691c`; exact-head CI `51684280392` passed 251 backend tests / 1 warning and 22 frontend regressions. Server time plus the three candle requests share a 12-second aggregate deadline.
- Latest restriction-handling correction: PR #81 merged as `65b5f401f37795a7fdc92dc5962993c528839b8c`; exact-head CI `51685040168` passed 261 backend tests / 1 warning and 22 frontend regressions. Binance 403/418/429/451 no longer trigger Bybit fallback; the signal returns HOLD and Futures stops section requests after restrictions.
- Step 2 audit: public signal route budget 6/60 seconds; Futures route budget 12/60 seconds. Signal candles are cached 15 seconds while the Binance recent trade is refreshed per request. Futures research caches per symbol/interval/limit for 60 seconds, uses bounded 8-second per-request timeouts and shared upstream cooldowns, and reports section-level source/freshness status.
- Remaining work: PR #83 (malformed Spot/mixed-venue HOLD test) and PR #86 (CoinLore numeric provider-ID search plus name/ticker/slug/ambiguous/zero-result tests) are open and blocked by GitHub Actions runner allocation failures (`runner_id=0`, no steps/logs). Do not merge or mark complete until exact-head CI executes successfully. Then continue Step 2 live endpoint limitations and Step 3 profile/coverage checks.
- Continue sequentially from the first unchecked checklist item. After each task, inspect source first, add focused tests, run exact-head CI, review the diff, and update the checklist, this handoff, project step record and continuation audit report.
- No production deployment is authorized. Render auto-deploy remains disabled; do not deploy, change access settings, expose secrets, spend money, add paid resources, or introduce exchange account/order functionality.

Historical project chronology follows. Older sections may refer to completed or superseded branches and must not override the current status above.

Last updated: 2026-12-24

## Current mission
Restore and verify real current market data visibly displayed on the production dashboard. Read CLAUDE.md, README.md, docs/PROJECT_STEP_RECORD.md, docs/ARCHITECTURE.md, docs/DATA_CONTRACT.md, and docs/FRONTEND_AND_ANALYSIS.md before further edits.

## Branches and PRs
- Production default branch: main.
- Isolated production hotfix branch: fix/coinbase-live-dashboard.
- Draft hotfix PR #5: https://github.com/subediujwal/crypto-live-data-network/pull/5 (base main).
- Feature branch feat/primary-analysis-signal-strip and its PR #4 remain separate and untouched by this hotfix.
- PR #2 remains open and broad (45 files); do not merge it merely to fix the production market-data display.
- PR #4 is stacked on PR #2; do not merge it for this narrow hotfix.

## Confirmed production baseline defects
- Production main has an unguarded listener for a missing #refresh element in app/web/app.js. This aborts top-level script initialization before dashboard startup loaders.
- Production main already has Coinbase recent-trade and candle API routes in app/main.py, and Coinbase adapter contract tests exist.
- Production main dashboard currently uses Binance for BTC/ETH cards and the candlestick chart, despite production reports that Binance routes fail and Coinbase routes work.
- Static DOM audit of main found only one missing literal element ID: refresh. The new listener guards it.

## Hotfix implementation
- app/web/app.js commit 5f6bd543891e96c84abf7d4f4eb176afc1140049:
  - Guard missing optional refresh button.
  - Use Coinbase BTC-USD and ETH-USD recent trades with max_age_seconds=30.
  - Show event timestamp, server receipt time, event age, and LIVE-VERIFIED / STALE / NOT LIVE-VERIFIED / UNAVAILABLE.
  - Clear old displayed price on failure.
  - Use Coinbase USD products for chart; show candle bucket times separately from server receipt time.
  - Refresh latest chart every 30s, serialize refreshes, queue symbol/timeframe changes, discard outdated responses.
  - Null values stay unavailable rather than formatting as zero.
- app/web/index.html commit 0c2ced04daae0d0e4857dcaa32dd4aa16d1a611e.
- tests/frontend_market_data.test.cjs commit b52eb62440a0b5c02946c258910bcfc3f3d4fc77.
- tests/test_app_features.py commit 500551108c91b615d27a3c6f65b19f705c3ec529.
- .github/workflows/tests.yml commit 484bb0f57bb55b82188f35dfd43d092619ed3e65.
- Documentation commits: see latest PR #5 branch and docs/PROJECT_STEP_RECORD.md.

## Verification state
- Static DOM audit: only absent ID is optional refresh, now null-guarded.
- PR #5 CI: recheck exact latest PR head; tests were not yet verified when this handoff was first created.
- No live production response payload, actual browser display, two consecutive advancing exchange event timestamps, or screenshot has been verified by this agent.
- Production Render service tracks main and auto-deploy is OFF. No deploy has been triggered.

## Next steps
1. Check current PR #5 head and Actions checks. Fix any failing tests.
2. Inspect PR #5 diff only; keep scope to market data recovery.
3. Merge PR #5 only after CI and diff review. This does not deploy because Render auto-deploy is OFF.
4. Stop and obtain explicit owner authorization before manually triggering the Render production deploy.
5. After authorized deploy, inspect production browser console/network and ensure actual BTC/ETH prices and BTC-USD candles render.
6. Request Coinbase trade endpoint twice, at least 30 seconds apart, and verify source_timestamp advances; confirm UI refresh updates without reload.
7. Confirm chart labels and product mapping; test stale/error UI; capture an unmodified production screenshot only after acceptance gates pass.
8. Save screenshot in docs/evidence/ and update docs/PROJECT_STEP_RECORD.md and this handoff with capture metadata.
9. If any criterion fails, continue investigate/fix/test/record. Never call the mission complete based on CI or HTTP 200 alone.

## Safety
No spending, subscriptions, paid services, secret access, exchange keys, automated trading, or orders. Do not merge PR #2/#4 for this isolated repair. Do not deploy without separate explicit approval.


## 2026-12-24 — PR #5 final CI result and next production gate
- Final isolated hotfix PR #5: https://github.com/subediujwal/crypto-live-data-network/pull/5
- Branch fix/coinbase-live-dashboard; latest code/test head 315e39872a71e0c7fc899c7113c688e031b26c6f; base main; PR ready for review and mergeable.
- CI run 51599173748 on that exact head: JS syntax check passed, pytest 72 passed / 1 warning, Node frontend market-data tests 5 passed / 0 failed.
- The first CI run failed one stale test assertion that expected Binance's chart placeholder; updated it for Coinbase. The next CI run passed.
- Chart now displays Coinbase OHLC candles plus volume bars; chart metadata distinguishes forming/closed candle, bucket open/close times and server receipt time. Candle data remains explicitly not latest-trade verified.
- PR scope: 9 files; focused on the missing startup guard, Coinbase BTC/ETH recent trades, Coinbase USD candle chart, tests and relevant docs. Do not merge broad PR #2 or stacked PR #4 for this recovery.
- Production still tracks main and Render auto-deploy is OFF. No deploy has occurred. No live browser, live payload, two consecutive event timestamp advancement or screenshot is verified.
- Next: merge PR #5 if final review is satisfactory. Then stop and ask owner for explicit approval to manually deploy the merged main commit to Render. Only after approval, verify live page and repeat Coinbase recent-trade polls at least 30 seconds apart to confirm source_timestamp advances. Capture original screenshot under docs/evidence/ only after the acceptance gates pass. If any fail, continue fixing and retesting.
- Mission status remains IN PROGRESS.


## 2026-12-24 — final exact-head CI checkpoint for PR #5
- Latest verified source/test head before this handoff update: 7fae29bd3b31e37318f626317cd201bfd7b8b2e6.
- GitHub Actions run 51599336706 passed on that exact head: JavaScript syntax check passed; pytest 72 passed / 1 warning; Node market-data regression tests 5 passed / 0 failed.
- Node tests cover Coinbase native trade endpoints, fresh/stale/unavailable UI states, clearing old prices, overlap guard, optional refresh startup guard, DOM ID audit, Coinbase chart source, 30-second refresh lock and volume bars.
- PR #5 is isolated, base main, ready for review, mergeable. Do not merge PR #2/#4 for this hotfix.
- Render auto-deploy is OFF; no production deploy or screenshot yet. After merging PR #5, request separate explicit owner authorization before manually deploying. Then verify production browser, live prices/candles, two advancing source_timestamp observations at least 30 seconds apart, and only then save an original screenshot under docs/evidence/.
- Mission remains IN PROGRESS.


## 2026-12-24 — PR #5 merged; waiting for production deploy authorization
- Isolated market-data hotfix PR #5 merged to main via squash.
- PR: https://github.com/subediujwal/crypto-live-data-network/pull/5
- Merge commit: 8932b84bdecae1b4fdaf5479202d2dd7f0d5e018.
- Final PR-head CI run 51599454541 passed: JavaScript syntax check, pytest 72 passed / 1 warning, Node frontend tests 5 passed / 0 failed.
- Render read-only configuration: service srv-dcme15bl550s738dak50; connected branch main; Free plan; Singapore; autoDeploy OFF.
- Latest production deploy is still dep-dcmg71u1egvs73ecg5g0 at commit 6f2d2b91ae054a43128f37521ead7be8e4eb2aff. The merged fix is not yet deployed.
- Do not trigger deployment without separate explicit owner approval. Once approved, deploy the merged main commit, verify actual browser-rendered Coinbase prices/candles, poll recent trades twice >=30 seconds apart and confirm source_timestamp advances, then save an unmodified screenshot under docs/evidence/ and update this record.
- Mission remains IN PROGRESS; no production screenshot or end-to-end live verification exists yet.


## 2026-12-24 — Top-ten market-cap dashboard feature (new work)
- User request: add the top ten cryptocurrencies to the website. Defined ranking as CoinGecko market-cap descending.
- Feature branch: `feat/top-ten-market-cap`, created from main commit dce34639e8ef829f705a458d555eb18e979b2112.
- Implemented endpoint `GET /api/v1/coins/top-market-cap` using CoinGecko Demo API `/coins/markets` with USD, market_cap_desc, 10 rows and 24h change. Response preserves market-cap rank, market cap, price, volume, 24h change, provider last_updated and service received_at; status remains aggregated and `live_verified=false`.
- Server caches successful top-ten payload for 60 seconds to reduce free Demo API quota usage. No expired cache is passed off as current on provider failure.
- Dashboard adds Top 10 navigation and section with rank, asset, USD price, market cap, 24h change and explicit aggregated/unverified status; refreshes each 60 seconds while visible.
- Tests added in `tests/test_app_features.py` and `tests/frontend_market_data.test.cjs`; docs updated in README, DATA_CONTRACT, FRONTEND_AND_ANALYSIS, ROADMAP and PROJECT_STEP_RECORD.
- CI status: pending verification. Recheck current branch head and Actions runs before opening/merging a PR.
- Production status: not deployed or verified. Render auto-deploy is disabled; do not deploy without separate explicit owner approval. No paid resource or new secret was created.


### 2026-12-24 — Top-ten feature CI result
- PR #6: https://github.com/subediujwal/crypto-live-data-network/pull/6; feature branch `feat/top-ten-market-cap`.
- Final verified head at this checkpoint: `9484b28165f7718e8adb59ff7e60d9b88944a4d9`.
- Actions run 51603196530 passed: JS syntax check, pytest 75 passed / 1 warning, Node frontend tests 6 passed / 0 failed.
- An earlier run failed only because the Node test harness extraction boundary and startup-sequence expectation were stale; both were corrected before the passing run.
- Production remains NOT DEPLOYED/NOT VERIFIED. CoinGecko API availability still depends on the free `COINGECKO_DEMO_API_KEY` being configured. Render auto-deploy is OFF; obtain explicit owner approval before manual deploy.


### 2026-12-24 — Top-ten feature merged to main; deploy gate remains
- PR #6 merged to main via squash; merge commit `8bd6d3d479c988c45f7e54319631b3d55fb9bc94`.
- CI run 51603375527 passed on exact PR head `6ef591a2d46e979af9af4cdcbf66b81d3b9ed220`: JS syntax; pytest 75 passed / 1 warning; Node tests 6 passed / 0 failed.
- Render service remains on Free plan, branch main, auto-deploy OFF. Latest live deploy is still pre-feature commit `dce34639e8ef829f705a458d555eb18e979b2112`; Top 10 feature is not yet visible in production.
- Render direct environment-variable names list was empty; linked environment-group variables are excluded by that tool. Verify whether free `COINGECKO_DEMO_API_KEY` exists in service or linked group before deployment. Never expose or request the key in chat.
- Do not trigger a Render deploy without separate explicit owner approval. After approval and key confirmation, verify API response and rendered table.


## 2026-12-24 — Top-ten feature deployed; production data check still open
- Owner explicitly authorized manual production deployment.
- Render deploy `dep-dcmin7942hec73eo12bg` for service `srv-dcme15bl550s738dak50` completed with status `live` at `2026-12-24T14:27:22.992284Z`.
- Deployed main commit: `02b635edc927cb6e57777fd6b6dfd1ae121ea95d`.
- Build/package installation succeeded; Render reported deploy live. Service remains Free plan, auto-deploy OFF. No paid resource or secret was added.
- `app/web/index.html` on GitHub main contains the `Top 10` nav link to `#top-coins`; `app/web/app.js` contains the `/api/v1/coins/top-market-cap` client integration.
- Direct Render env key-name listing returned no direct keys, but linked environment-group values are excluded. Presence of `COINGECKO_DEMO_API_KEY` is unknown, not confirmed absent.
- Web inspection could open the production root page but could not retrieve JSON endpoints `/api/v1/coins/top-market-cap` or `/api/v1/health`. Its extracted root-page text did not show the Top 10 table. Do not claim ten names are visibly rendering yet.
- Next: verify whether free `COINGECKO_DEMO_API_KEY` is set directly or via linked env group. If missing, guide owner to add it securely in Render Dashboard; never request the value in chat. Then test the top-market-cap endpoint and actual browser-rendered table for ten ranked rows, descending market cap, USD prices, 24h changes and timestamps. Record API/browser evidence and any failures.
- Status: DEPLOYMENT LIVE; API AND UI DATA ACCEPTANCE PENDING.


## 2026-12-24 — PR #7: keyless Top 10 and mobile layout
- User screenshot confirmed Top 10 was blocked by missing `COINGECKO_DEMO_API_KEY`, and its six-column table did not fit the iPhone viewport.
- PR #7: https://github.com/subediujwal/crypto-live-data-network/pull/7, branch `fix/top-ten-keyless-mobile`, initial head `07725cb5211353da7ec5412838fbbc60af1ebe56`.
- New `app/exchanges/coinpaprika.py` calls keyless `https://api.coinpaprika.com/v1/tickers?quotes=USD`, filters invalid rows, sorts market cap descending, returns ten normalized records, converts `last_updated` to UTC, preserves receipt time and `live_verified=false`, caches 300 seconds, and never presents expired cache as current.
- Top-ten API route now uses CoinPaprika. Existing CoinGecko global catalogue/search route is unchanged and still needs its Demo key.
- UI includes required “Powered by CoinPaprika” attribution and personal-use limitation. Provider free plan: 20,000 requests/month/IP, max 2,000 assets, average 5-minute updates; personal use only. Source: https://coinpaprika.com/api.
- Top 10 polling interval changed to 5 minutes. Mobile table hides verbose 24h-change/status columns and fits rank, asset, price and market cap.
- New adapter tests plus API/data-quality test updates are in PR #7. CI run 51605190739 was queued at last observation; verify exact PR head and run result before merge.
- No paid services, keys, secrets, Render settings or production deploy changes.
- After green CI, merge and deploy; owner has authorized code changes/merges and separately approved deployment in this conversation. Verify endpoint payload has exactly ten assets and confirm mobile rendered names before reporting success.


## 2026-12-24 — PR #7 merged and deployed; end-to-end data confirmation remains
- PR #7: https://github.com/subediujwal/crypto-live-data-network/pull/7.
- Exact final-head CI run 51605545612 on `692783c668c23592f0d55019d9f71f2357137921`: JS syntax passed; pytest 81 passed / 1 warning; Node frontend tests 6 passed / 0 failed.
- Merged by squash to main as `996b23e561b59192f7574760009962985e9c6d14`.
- Render deploy `dep-dcmiqgdckfvc73f92pvg` completed status `live` at `2026-12-24T14:34:19.304158Z`; build successful and new Uvicorn process started. Free plan and auto-deploy OFF unchanged.
- Top 10 endpoint now uses keyless CoinPaprika `/v1/tickers?quotes=USD`; sorts valid USD market caps descending; normalizes provider update and service receipt timestamps; labels all data aggregated and `live_verified=false`; caches/polls at five minutes; UI includes required attribution and mobile layout rules.
- CoinGecko remains the separate source for global coin directory/search and still requires its free Demo key. Top 10 no longer depends on that key.
- Provider free tier limitations: 20,000 calls/month/IP, up to 2,000 assets, average five-minute updates, personal use only, attribution required. Do not incur paid costs; do not use free tier for commercial redistribution.
- API endpoint couldn't be fetched with the available web inspection tool. Production root extraction returned old-looking content even though GitHub's deployed-commit HTML contains Top 10 and CoinPaprika attribution. Do not infer API success or visible ten rows from a live deploy alone.
- Next: ask user to refresh/reopen production page and verify the Top 10 names. If absent, inspect Render logs for `GET /api/v1/coins/top-market-cap` and upstream response errors. Confirm ten rows and descending market cap, timestamps, then test phone layout and capture real evidence.



## 2026-12-24 — PR #8 expands Top 10 to Top 100
- User confirmed **100 coins total**.
- PR #8: https://github.com/subediujwal/crypto-live-data-network/pull/8; branch `feat/top-100-market-cap`.
- Adapter and endpoint now return exactly 100 valid CoinPaprika USD ticker rows ranked by reported market cap descending. Adapter accepts limit 10–100, default 100, and rejects incomplete/invalid data instead of inventing rows.
- Dashboard title “Top 100 cryptocurrencies”; 20 rows/page with five-page Previous/Next pagination. Shows rank, name/symbol, USD price, market cap, 24h change, provider update and service receipt timestamps. Explicit aggregated / not-live-verified status remains.
- CoinPaprika free API keyless; existing 5-minute cache/poll cadence retained. Corrected source label to CoinPaprika and stale README/API contract wording.
- Tests cover 100 rows, sorting, incomplete and malformed payloads, cache, route and pagination. Earlier exact test run 51609531434 passed on head `8fc160474c8dcc6f898926acab658ea9ecfd0c03`: pytest 81 passed / 1 warning; JS syntax and frontend test step passed. Latest branch head after docs fixes: `421904530e63da7db4d90048ff877da65945416d`; run 51609604311 queued; verify latest exact-head result.
- PR #8 not merged/deployed yet. No paid resource, secret, key, or Render setting changed.
- Free provider restriction: 20,000 requests/month/IP, up to 2,000 assets, average five-minute updates, personal use only and attribution required. Public website use may need a terms review before deployment. Do not incur a paid plan.
- After green exact-head CI, review and merge. Do not deploy without separate explicit approval. After authorized deployment, verify API has exactly 100 rows and dashboard shows five pages and mobile usability.



## 2026-12-24 — Top 100 PR #8 merged; production deploy gate remains
- PR #8 merged by squash: https://github.com/subediujwal/crypto-live-data-network/pull/8.
- Main merge commit: `ae6e691cbdb6510162e42a3c659eb7d2d8a1ed43`.
- CI run 51609614816 passed on code/test head `69d1a72e4f18b5b3113af3b19b5eda8a943ae9fc`: JS syntax passed, pytest 81 passed / 1 warning, frontend regression suite passed including Top 100 pagination. The final documentation-only commits were not separately re-run; merge expected latest PR head `a80a7885e9188eecb201db2688295ba3d6078c24`.
- API returns 100 valid CoinPaprika market-cap-ranked USD assets; frontend paginates 20 per page across five pages. Five-minute cache/poll, provider/receipt timestamps, aggregated/not-live-verified labels and attribution retained.
- Production deployment NOT triggered. Existing explicit deployment approval gate remains; obtain user's explicit approval before manual Render deployment.
- No paid resources, secrets, API keys, Render setting changes or plan upgrades.
- Review CoinPaprika free tier personal-use-only terms before public website deployment.
- After authorized deploy, verify endpoint returns 100 rows, five pages of 20, descending market-cap order and responsive phone layout.


## 2026-12-24 — ChatGPT-readable market snapshot bridge

- User's intended workflow: ChatGPT should read the project's own live Binance market data directly; user should not need to copy prices or screenshots.
- Existing canonical data endpoint: `/api/v1/research/summary/{symbol}?interval=15m&limit=100`. It returns recent Binance trade plus candle window and analysis, with explicit trade freshness and candle-not-live-verified semantics.
- The current web retrieval client could not read the production JSON endpoint (internal access error). This is a client transport limitation observed during this audit, not proof that the API route itself is down.
- Feature branch adds `/assistant/market/{symbol}`, an uncached HTML representation with a visible formatted JSON block and embedded application/json, intended to let a browser reader inspect the same snapshot.
- New regression test checks response body and Cache-Control no-store.
- Next: run CI on exact branch head; inspect test and source diff; merge only if green. Render auto-deploy is disabled and production deployment needs separate explicit user approval. After authorized deploy, test both the JSON route and HTML bridge using the actual retrieval client. If the HTML route remains inaccessible, do not claim ChatGPT is connected; investigate a supported custom MCP/connector path and disclose plan/availability limits.
- Do not add paid services, API keys, trading permissions, or order execution.


## 2026-12-24 — Top 1,000 market-cap directory implementation (feature branch)
- User asked to expand the market-cap directory to Top 1,000 and delegated source selection to the assistant.
- Provider research: CoinPaprika free API is personal-use-only; CoinGecko Demo is not the right licensed production source. CoinMarketCap's official pricing page lists Basic as free with 15,000 monthly credits and commercial use; its official commercial terms permit content to be displayed as part of one registered product, prohibit standalone data-feed distribution, require prominent attribution, and specify personal/non-commercial end users. This is subject to the owner registering the product and accepting the terms. Official sources: https://coinmarketcap.com/api/pricing/ ; https://coinmarketcap.com/legal/pro-api-terms-commercial/ ; https://coinmarketcap.com/api/documentation/pro-api-reference/cryptocurrency/.
- Feature branch: `feat/top-1000-market-cap-directory` (from main). Added `app/exchanges/coinmarketcap.py`, API route `GET /api/v1/coins/top-market-cap-1000`, data-quality inventory entry, and a dashboard Top 1,000 section with local name/symbol/ID filtering and 50 rows per page.
- The adapter requests 1,000 USD listings sorted by market cap descending, validates exactly ranks 1–1,000, preserves provider quote and service receipt timestamps, marks data aggregated and `live_verified=false`, and caches successful responses for 20 minutes. It requires server-side `CMC_PRO_API_KEY`; no API key has been requested, copied, or committed.
- Quota estimate: 1 credit per 250 rows means 4 credits per 1,000-row request. At one successful upstream refresh every 20 minutes, estimated use is 8,640 credits per 30-day month, under the current 15,000 Basic allowance before any other API calls. The 20-minute dashboard cadence is deliberately quota-conscious; provider data itself updates faster.
- Existing Top 100 endpoint remains unchanged. This new route does not fall back to CoinPaprika or stale cached data when CMC is unavailable.
- PR #10: https://github.com/subediujwal/crypto-live-data-network/pull/10; merged by squash to main as `1ef41c23abca2b66a7c4e6ad988ce55c6e192d72`.
- CI run `51613840293` passed on exact PR head `b320ca6e24f1e8d8fb4d7c2bf56d6b3d1f6c7c1b`: JavaScript syntax passed; pytest reported 87 passed / 1 warning; frontend market-data regression tests passed. Earlier failures were stale source-count assertions; corrected in `tests/test_health.py` and re-run green.
- Full diff review confirmed Top 100 route remains unchanged, Top 1,000 feed is hidden from public OpenAPI schema and only used by the dashboard, missing key produces a clear unavailable/setup state, no expired cache fallback is used, and attribution/quota/terms are documented.
- Production deployment NOT performed. Render auto-deploy remains OFF. No `CMC_PRO_API_KEY` has been configured, no CMC account or terms acceptance has been performed on the owner's behalf, and no paid resource or plan upgrade has occurred.
- Next: owner registers the website with CoinMarketCap, reviews and accepts current terms (one product, personal/non-commercial end users, attribution, no standalone data-feed redistribution), and securely adds a free Basic API key in Render as `CMC_PRO_API_KEY`. Then owner must explicitly authorize manual production deployment. Never ask the owner to paste the key into chat.


## 2026-12-24 — Top 1,000 source switched to CoinLore (keyless replacement)
- Owner authorized proceeding independently and selecting another source if CoinMarketCap required owner-side setup.
- Researched CoinLore's current official API documentation and OpenAPI specification: https://www.coinlore.com/cryptocurrency-data-api and https://api.coinlore.net/api/v2/openapi/openapi.json.
- CoinLore documents its v2 API as keyless, no registration, free for personal and commercial projects with visible attribution, no monthly quota, and fair-use guidance of about one request per second with caching. Market cap, prices and volumes refresh every few minutes; each response includes provider sync metadata. The tickers endpoint is market-cap ordered and supports 100 rows per page.
- Replaced the CoinMarketCap Top-1,000 integration with app/exchanges/coinlore.py: fetches ten sequential pages of 100 in USD, validates each page, pagination offsets, exact ranks 1–1,000 and descending market-cap values, retains per-row provider sync time and service receipt time, caches successful responses for 300 seconds, and marks all rows aggregated / live_verified=false.
- Dashboard now identifies CoinLore and attributes it with a visible link; refresh cadence is five minutes. Existing Top 100 remains untouched.
- Updated API data-quality provider inventory, README, data contract and tests. Added adapter tests for pagination, exact 1,000 rows, sorting, cache and invalid responses. Removed unused CoinMarketCap adapter and its tests from the branch.
- Network limitation: the assistant runtime could not resolve external DNS to directly probe CoinLore's live endpoint; official API docs/OpenAPI were inspected, but a live response and production data are not yet independently confirmed. Do not claim 1,000 records until a successful API response is observed.
- This is a source/provider switch, not exchange-native trade data. Aggregated market cap and quotes remain live_verified=false.
- Feature branch: feat/top-1000-coinlore-no-key. Next: run exact-head CI, fix failures, review and merge, then deploy to Render (auto-deploy is disabled). Verify the endpoint returns exactly 1,000 ranked records and confirm the table renders. No key, payment, subscription, plan change or paid resource is needed.


### Top 1,000 CoinLore migration — CI and merge checkpoint
- PR #11: https://github.com/subediujwal/crypto-live-data-network/pull/11.
- Final exact-head commit tested: 1fd7315206787d9f434c5067ea7d945aa68568f4.
- GitHub Actions run 51614868984 completed successfully on that exact head: frontend JavaScript syntax, full backend pytest suite, and frontend market-data regression suite all passed.
- PR #11 merged by squash to main as 0b40d14514c7ee2105211fe63dfbfa20e5ca4907.
- The adapter observes CoinLore's fair-use pacing by waiting one second between page requests; successful results are cached five minutes.
- Production deploy is now authorized by the owner but has not yet been triggered at this checkpoint. Render auto-deploy remains disabled. After deployment, verify the live Top-1,000 endpoint and rendered dashboard before claiming the data is available.


### 2026-12-24 — CoinLore Top 1,000 production deployment
- Owner explicitly authorized the deployment; manually triggered Render service srv-dcme15bl550s738dak50 deployment dep-dcmjkibtqb8s738jg6d0.
- Render reported deployment status live at 2026-12-24T15:29:58Z on main commit 598209dab38c51692d8e4d1f5a5ef980a7207023. Build succeeded, Uvicorn started, and Render health checks to /api/v1/health returned HTTP 200.
- Service remains on Render Free plan; auto-deploy remains OFF. No environment variables, API keys, paid services, subscriptions, or plan changes were made.
- The available external HTTP/browser inspection tools could not retrieve the production URL/API route, and no GET to /api/v1/coins/top-market-cap-1000 was observed in Render request logs during this verification. Therefore deployment is confirmed live, but 1,000 live rows and their visible rendering are NOT YET independently verified. Next acceptance check: open https://crypto-live-data-network-api.onrender.com/ and confirm the Top 1,000 table populates; if it does not, inspect the endpoint response and Render logs. Do not claim live rows until this check succeeds.


## 2026-12-24 interface redesign handoff

A market-first visual refresh is in progress on `feat/coinmarketcap-inspired-interface`. The HTML section order now places market overview and Top 1,000 first, followed by Top 100, charts, exchange comparison, catalogue, and analysis. CSS is a responsive light market dashboard with horizontal scrolling for wide tables on mobile. Chart canvas colors were updated for the light palette. Existing API calls, DOM IDs, pagination/search logic, source labels, attribution, and freshness disclaimers were preserved. No backend contracts changed. GitHub Actions CI passed on commit `a511e3ca2cdfc980bc3ff25a44c976d09928586e`: JavaScript syntax check, 88 backend tests, and 7 frontend regressions passed. HTML structure and required element IDs were checked. Browser-level visual review is still pending. Production deployment has NOT been performed; Render auto-deploy is disabled. Do not claim the new interface is live until a production deploy is explicitly authorized, completed, and checked. See the latest interface entry in `docs/PROJECT_STEP_RECORD.md` and `docs/FRONTEND_AND_ANALYSIS.md`.


### Merge status — 2026-12-24

PR #12 was squash-merged to `main` as `7bd777d5ee11b1be4bb35969d806b09aeac97637`. Final CI run `51616466072` passed: JS syntax, 88 backend tests, and 7 frontend regression tests. The redesign is merged but has NOT been deployed to Render. Auto-deploy remains disabled; production deployment requires explicit authorization and post-deploy verification.


## Production interface deployment — 2026-12-24

The CoinMarketCap-inspired interface is deployed on Render. Deploy `dep-dcmjpgbrjlhs73c4muv0` for commit `2f2f5f8e3b78e006e44d1c0bae6c6f8842a1ae40` reached `live`; build and startup succeeded, health and homepage returned HTTP 200. Top 100 and Top 1,000 API endpoints returned HTTP 200. Auto-deploy remains off. One separate global catalogue endpoint `/api/v1/coins` returned 503 because its CoinGecko Demo adapter requires `COINGECKO_DEMO_API_KEY`; service-level env-var key listing was empty (no values accessed). Do not add a paid dependency or ask for a key by default; investigate replacing this catalogue with a keyless source or reusing CoinLore Top 1,000. Browser visual review is still pending; see `docs/PROJECT_STEP_RECORD.md` for details.


## 2026-12-24 — Cryptocurrency logos across dashboard directories
- User requested cryptocurrency logos for all coins listed on the website.
- Feature branch: `feat/crypto-logos-all-directories` from `main`.
- Added a shared frontend coin-logo renderer to Top 100, Top 1,000 and global catalogue rows, plus Bitcoin and Ethereum overview cards.
- Logo lookup is presentation-only: try CoinCap public icon CDN by sanitized ticker; on failure try the CC0 `cryptocurrency-icons` collection on jsDelivr; if both fail, retain a visible ticker badge. Lazy image loading and accessible labels are used. No market-data source, values, API contracts, exchange routing, or freshness labels are changed.
- Added visible disclosure that third-party artwork may be unavailable and the fallback is a ticker badge. Documented logo-source limitations in README.
- Added frontend regression assertions for directory render paths and fallback chain. Exact-head CI and code review remain pending.
- No paid resources, API keys, secrets, Render settings, or production deployment changes. Render auto-deploy remains disabled; do not deploy until the owner explicitly approves a manual production deploy.


### PR #13 merge and CI result — 2026-12-24
- PR #13: https://github.com/subediujwal/crypto-live-data-network/pull/13 was squash-merged to `main` as `2d25d339a0bb014a785cb7e2033c4eaca5e60de4`.
- Exact final PR head `6388bc9e1d342ad938a7c7a4d939153fb903a07b` passed GitHub Actions run `51617695516`: JavaScript syntax, backend pytest, and frontend market-data regression suite all passed.
- Logo rendering is now merged into Top 100, Top 1,000 and global catalogue rows, plus BTC/ETH overview cards. Primary icon URLs use the verified CC0 cryptocurrency-icons jsDelivr collection; CoinCap's public icon CDN is the secondary fallback; generic CC0 artwork and then ticker badge are final fallbacks. Lazy loading, alt labels and sanitized ticker paths are implemented.
- No market-data/API contracts or freshness semantics changed. Third-party logo image availability has not yet been verified in the production browser.
- Production deployment NOT performed. Render auto-deploy remains OFF. Owner must explicitly authorize a manual production deploy; do not deploy on the basis of merge alone.


### Production deployment — cryptocurrency logos — 2026-12-24
- Owner explicitly approved manual production deployment in chat.
- Render service `crypto-live-data-network-api` deployment `dep-dcmjsorl550s738ulht0` is `live`; deployed commit `5ad7bae01b2b0db0ed782ea1d3f1dba5607194ea`, which includes merged PR #13 logo implementation and documentation follow-up.
- Render build completed successfully; application startup completed; Render health-check requests to `/api/v1/health` returned HTTP 200. Post-live homepage request returned HTTP 200. Static CSS and JS requests returned 304 (valid cache responses).
- Important pre-existing issue remains: `GET /api/v1/coins?page=1&limit=50` returned HTTP 503 during post-deploy traffic. This is the previously identified CoinGecko Demo-backed global catalogue dependency; do not report the global catalogue as fixed or its coin logos as verified until that endpoint is repaired. Top 1000 is separate and CoinLore-backed.
- Render auto-deploy remains disabled; free plan retained; no paid resources, API keys, or secrets added.
- External browser visual verification and individual third-party icon CDN availability have not been confirmed. Ask owner to hard-refresh the live website and visually review logo loading on iPhone.

## 2026-12-24 — Hourly research dashboard implementation handoff

Feature branch: `feat/hourly-background-research-dashboard`. The user requested automatic background market research and a research date every hour. The implementation reuses the existing `/api/v1/research/summary/{symbol}` API for five Binance Spot pairs (BTCUSDT, ETHUSDT, BNBUSDT, XRPUSDT, SOLUSDT), 1h timeframe, 100 candles. A GitHub Actions workflow is scheduled at minute 17 UTC hourly and supports manual `workflow_dispatch`. It writes `docs/research/latest.json` and a rolling 24-run `docs/research/history.json`; the website reads those static files from raw.githubusercontent.com and refreshes the view every five minutes. No Render worker/database, secret, paid resource, or trade execution is introduced.

Important constraints: GitHub scheduled workflows are best-effort and may be delayed/skipped; Render Free can sleep, so cold starts can delay collection. Dashboard next-run time is an estimate, not a guarantee. Recent-trade verification is separate from historical candle analysis; candle data remains `live_verified=false`. The first report is not available until the workflow runs once. Check CI and review the workflow's contents-write permission and scheduled commit behavior. After merge, manually dispatch the workflow once if desired, inspect the published JSON and action logs, then seek explicit user approval before manual Render production deployment (auto-deploy is OFF). Do not claim hourly reports are visible until a first report exists and the website deployment has been verified.

### Blocker: private repository cannot serve public report JSON

PR #14 is open as DRAFT. Repository metadata confirms the source repo is private, so anonymous visitors to the public Render website cannot fetch `docs/research/latest.json` or `history.json` from raw.githubusercontent.com. The current branch's report URL design is not production-viable. Do not merge/deploy it as-is. Ask the owner to choose between a separate public data-only repository (requires a narrowly scoped owner-configured write credential for cross-repo publishing) and browser-side hourly refresh while the dashboard is open (not true server-side background scheduling, and no shared durable history). Do not change source repo visibility, create/store secrets, expose credentials in frontend code, or add an unauthenticated write endpoint.


## 2026-12-24 — Private research report proxy architecture

- Replaced browser requests to private raw GitHub URLs with same-origin `/api/v1/research/hourly/latest` and `/api/v1/research/hourly/history` endpoints.
- Added a strict allowlist proxy in `app/main.py`; it uses server-only `GITHUB_RESEARCH_READ_TOKEN` and can read only `latest.json` or `history.json` from `docs/research/` in the private source repository. No arbitrary file path, write action, or credential exposure is available.
- Required owner setup: create a fine-grained GitHub token scoped to this repository with Contents: read only, then add it as `GITHUB_RESEARCH_READ_TOKEN` in Render service Environment. Never paste the token into chat or commit it.
- After secret configuration, manually dispatch the scheduled workflow once to create the first report, verify proxy JSON responses, run CI and review the feature branch. Production deployment remains separately approval-gated; Render auto-deploy is disabled.


## Mobile-app-style resource home and universal search (2026-12-24)
- Added a resource-launcher home screen as the first page view, with direct links into the existing full feature sections: hourly research, overview, Top 1,000, Top 100, global coin search, charts, exchange comparison, technical analysis, API docs, and data-quality principles.
- Added a top-level universal search. It searches resource names/descriptions and the currently loaded Top 1,000 assets; Enter forwards the query to the global coin catalogue. The catalogue retains its existing provider requirements and error states.
- Added mobile bottom navigation for Home, Markets, Research and Charts, plus responsive card layout and safe-area padding.
- Existing API endpoints, market-data adapters, provider labels, source/receipt timestamps, and freshness semantics are unchanged. No new data source or credential is introduced.
- Implementation is on branch feat/mobile-app-home-navigation; tests, PR review, merge and production deployment remain pending. Production deployment has not been triggered.


## Next task — Top Gainers / Top Losers
- Feature branch: `feat/top-gainers-losers-dashboard`.
- New resource views use the existing CoinLore Top 1,000 payload; no extra provider request is introduced. `change_24h_pct` is converted to a finite number, positive movers sorted descending and negative movers ascending, top 20 displayed in each view.
- Both views show USD price, percentage change, provider/source timestamp and receipt timestamp, with explicit aggregated / not live-verified status.
- Verify `RESOURCE_ITEMS`, CSS view routing, empty/error states, and frontend regression tests. Run exact-head CI before review/merge.
- Render production deployment has not been authorized for this feature. Do not deploy until explicit approval; auto-deploy remains disabled.


## 2026-12-24 — Homepage navigation and market research signal refinement
- Moved the homepage resource shortcuts into a left-side three-dot slide-out menu; menu contents are generated from the shared resource index so search/navigation remain consistent.
- Added a homepage Binance Spot research panel for a user-selected pair (defaults to BTCUSDT). It uses the existing multi-timeframe analysis API (1h, 4h, 1d) and only emits BUY RESEARCH or SELL RESEARCH when all three timeframes agree on trend, MACD direction and a bounded RSI range. Otherwise it displays HOLD / NO QUALIFIED SIGNAL; partial data yields NO QUALIFIED SIGNAL.
- The panel labels its inputs as historical candle research, includes generation/receipt context, and never claims candle data is live-verified or executes trades.
- These are code changes on the existing Top Gainers/Losers PR branch; run frontend and backend CI against the exact head before merge. Production remains unchanged pending verified tests and deployment approval.


## Release status — 2026-12-24
- PR #16 (Top Gainers/Top Losers, left three-dot resource menu, and homepage multi-timeframe research panel) was merged to `main`.
- PR #18 corrected the homepage signal-panel wrapper markup; PR #19 hardened signal validation so null, undefined and empty RSI/MACD inputs cannot be coerced to zero.
- GitHub Actions passed for the feature and both follow-up corrections. The latest deployed commit is `9c767b95d0b13403ff4dab423ff49f3589e96c2d`.
- Render deployment `dep-dcmkiarrjlhs73c79oj0` is `live`; the service health endpoint returned HTTP 200 during rollout. Production URL: https://crypto-live-data-network-api.onrender.com
- Render auto-deploy remains disabled. Future production deploys still require explicit approval.
- The homepage signal defaults to BTCUSDT and evaluates Binance Spot 1h/4h/1d candles. BUY/SELL RESEARCH require full three-timeframe alignment; incomplete inputs produce NO QUALIFIED SIGNAL. Candle research is not live-trade verification and no orders are placed.


## 2026-12-24 — Top 10,000 market-cap directory implementation (in progress)
- Created feature branch `feat/top-10000-market-cap-directory` from `main`.
- Updated the CoinLore adapter target from 1,000 to 10,000 assets: 100 sequential 100-row pages, continuous provider ranks 1–10,000, descending reported market-cap validation, per-page source timestamps, one service receipt timestamp, and five-minute in-process cache.
- Added `/api/v1/coins/top-market-cap-10000`; retained the old `/api/v1/coins/top-market-cap-1000` path as a compatibility alias returning the same 10,000-row snapshot.
- Updated the existing directory UI and frontend validation to display/search/page through 10,000 rows; Top Gainers/Losers now derive from the same Top 10,000 snapshot.
- CoinLore data remains aggregated and `live_verified=false`; this is not evidence that each asset is listed on any particular exchange.
- Cold refresh requires 100 sequential API requests and about 99 seconds of intentional pacing. The current cache is in-process memory only and can be lost when the free Render service restarts or sleeps. This latency/persistence limitation must be resolved or explicitly accepted before claiming production-ready reliability.
- Changes are on the feature branch only. Tests, CI, PR review, merge and production deployment have not yet been completed. Render production deployment remains approval-gated.

- Follow-up validation hardening: provider asset IDs must be present and unique across the full snapshot; added a regression test for duplicate IDs. Corrected the 100-page cache test expectation (100 upstream calls on cold fill, no additional calls on cache hit).
- Updated API tests to expect 10,000 rows on the canonical endpoint and test the canonical provider-unavailable response. Updated the source inventory and Top Gainers/Losers labels to say Top 10,000.
- An earlier CI run completed 93 tests successfully and failed only because the cache test still expected 10 requests; this mismatch is corrected in the current branch. New exact-head CI is pending. Do not merge or deploy until it passes.

- CoinLore's current v2 reference explicitly allows `rank: null` and documents `/tickers/` as market-cap ordered. The adapter now derives the directory's one-based rank from the provider's ordered page position, preserves nullable source `rank` as `provider_rank`, and adds a regression test. It still validates descending market-cap values and full 1–10,000 coverage.


- Final re-audit on 2026-12-24 caught a stale test fixture assertion that had drifted to 1,000 upstream calls and 10 calls after cache reuse, despite the adapter's actual 100-page design. Corrected both assertions to 100 and 100 respectively in commit `f258a9a14650d85b8378b7068d26618807fdfd25`. Require exact-head CI to confirm this correction; prior CI status is not transferable.


## Top 10,000 cold-start refresh flow (2026-12-24)
- Dashboard now uses GET /api/v1/coins/top-market-cap-10000/status. The first request starts one daemon-thread refresh and returns immediately with status and completed-page count; the browser polls every three seconds. The `snapshot` field is present only after all 10,000 rows have passed validation.
- POST /api/v1/coins/top-market-cap-10000/refresh is the explicit retry path after a failed refresh. Do not auto-retry a failed provider request in a tight loop.
- CoinLoreAdapter refresh state, worker thread, and 300-second cache are process-local. A Render restart/sleep can interrupt the job; the next dashboard request starts a fresh 100-page collection. No partial snapshot or stale fallback is returned.
- Original GET /api/v1/coins/top-market-cap-10000 remains synchronous for compatibility and API consumers; the dashboard no longer uses it for cold loads. Legacy /api/v1/coins/top-market-cap-1000 is still a compatibility alias.
- Added adapter background-refresh test, API status/retry tests, and frontend regression assertions. Run CI against the exact latest PR head; do not rely on prior runs. The most recent known failing run was caused by the old request-count test expecting 1,000 requests instead of the actual 100 and is corrected in commit f258a9a14650d85b8378b7068d26618807fdfd25.
- Before merge, inspect concurrency/error handling in the adapter and verify frontend polling/retry. Do not merge or deploy until exact-head CI is green and review is complete. Production deployment still requires explicit approval.


- Final UI/cache refinements: API fetch helper uses `cache: no-store`; expired Top 10,000 rows are removed from both directory and movers while background refresh is running or unavailable; cache age is calculated after the snapshot lock is acquired. README and data contract now describe the 10,000-row feature and background status/retry routes. Latest CI must include these commits.


- Cache-expiry edge case fixed: when the 300-second cache expires, the previous `ready` state is treated as `idle` so GET /status starts a new background refresh. Regression test covers the restart. Confirm this test on exact PR head.


## 2026-12-24 — Top 10,000 deployment and coin research profiles
- PR #21 is merged; main commit b388ea9cfafe86b8f79762d4fe99e510f44b7fcc is deployed to Render service srv-dcme15bl550s738dak50 via deploy dep-dcmku061egvs73eq6c10 (status live). Render confirmed successful build and homepage/health HTTP 200. Auto-deploy remains off.
- Do not claim the 10,000 live snapshot has been fully verified from this environment: container DNS/network and web-open access to the Render JSON API were unavailable. On first website visit the browser starts `/api/v1/coins/top-market-cap-10000/status`, polls every 3 seconds, and displays the full directory only after 10,000 assets pass validation.
- Current follow-up branch: feat/top-10000-coin-research-profiles. Main code additions: CoinLoreAdapter.get_coin_research(coin_id), `/api/v1/coin-research/{coin_id}`, `/asset/{coin_id}` shareable page, links from every Top 10,000 table row, profile detail cards with raw provider JSON and previous/next rank navigation.
- Nine provider endpoints are queried on demand: `/ticker/`, `/coin/info/`, `/coin/markets/`, `/coin/liquidity/`, `/coin/social_stats/`, `/coin/ohlcv/`, `/coin/technicals/`, `/performance/`, `/coin/forecast/`. CoinLore official API docs describe these fields and no-key API; source may omit data for an asset.
- All CoinLore requests now share a serialized approximate 1 request/second gate. Per-section process-local caches use TTLs; HTTP 429 stops remaining requests and retains Retry-After. Render restarts/sleep clear caches. Do not bulk-prefetch 10,000 profiles (would mean up to 90,000 API calls); on-demand detail pages support every ranked asset and expose missing coverage honestly.
- Tests added in tests/test_coinlore_adapter.py, tests/test_app_features.py, tests/frontend_market_data.test.cjs. Run exact-head CI; fix failures, then merge only if green. Do not deploy profile branch until tests pass. Production deploy of the Top 10,000 directory already completed under the user's explicit instruction.

- The profile API now has eleven sections (not nine): ticker, profile, markets, liquidity, social stats, 365-day daily OHLCV, 24-hour intraday history, 1-year sparklines, technicals, performance, and forecast. CoinLore history uses `/coin/history/?id=...&interval=1h&limit=24`; sparklines uses `/sparklines/?ids=...&period=1y`. Tests and coverage labels were updated.

- Request-gate hardening: CoinLore HTTP 429/503 now stops the current profile fetch, and numeric or HTTP-date Retry-After is enforced as a shared process-local cooldown before any later CoinLore call. The UI displays Retry-After on unavailable sections; a regression test verifies a 5-second cooldown.

- The CoinLore request gate honors both numeric Retry-After seconds and HTTP-date Retry-After values; tests cover the HTTP-date cooldown. Research array sections render a readable first-page preview (24 rows, up to 10 columns) while preserving the complete raw provider response for inspection. Quote overview now includes circulating/total/max supply and 1h/24h/7d percentage changes when supplied.

- Readability refinement: array-valued source sections now render a compact scrollable table (up to 24 rows and 10 columns) while retaining every provider row in the expandable raw response. The quote overview now includes total/maximum supply and 1h/7d change where supplied. CSS table colors use existing theme tokens.

- Rank provenance correction: profile overview displays validated Top 10,000 directory position separately from raw CoinLore provider rank; a null provider rank remains unavailable rather than being replaced with a derived rank.


## Coin profile navigation and candlestick chart
- Selecting a coin from the Top 10,000 directory or global coin search opens its shareable `/asset/{coin_id}` profile in a separate browser tab, preserving the directory/search tab.
- Each profile includes a responsive daily candlestick chart drawn from the same on-demand CoinLore `/coin/ohlcv/` response already requested for research. The chart offers 30/90/180/365-day views and only plots validated provider OHLCV rows; it retains source timestamp and service receipt provenance and explicitly labels the feed as aggregated USD daily candles, not exchange-specific live trades.
- CoinLore documents daily OHLCV as open/high/low/close/volume in USD, up to 365 days, newest first, with daily completed UTC days. Intraday series are separate data and must not be conflated with this daily candlestick chart.

- Candle chart formatting uses significant digits for price-axis labels to avoid rounding very small token prices to zero; a frontend regression asserts this.


## Deployment update — 2026-12-24
- PR #22 is merged to main at 2c1e6e081a18ae898649549959c6e58fded29bca. Exact-head push CI run 51632196296 passed all backend and frontend checks.
- Render deployment dep-dcml617lot8c73a635ug is live on crypto-live-data-network-api. Build success, app startup complete, GET / and GET /api/v1/health returned HTTP 200. Render Free plan, auto-deploy remains off; no paid resources or credentials were added.
- The website now exposes the Top 10,000 directory from the homepage and provides new-tab profiles from directory, mover and search results. Each profile has eleven CoinLore REST sections and a daily candlestick chart; previous/next navigation follows validated directory rank #1–#10,000.
- Profiles are on-demand, not a 110,000-call prefetch. Per-coin section caches are process-local; Render restarts/sleep clear them. All provider requests are paced, and 429/503 plus Retry-After are respected. Missing provider sections are shown as unavailable.
- Do not claim the full 10,000-row runtime snapshot or real profile response has been independently read back in this environment: external HTTP probes to Render were blocked. Browser load starts the 100-page background refresh and reports progress. The deployment itself is confirmed live.
- Research-source extension candidate: CoinLore's separate free, read-only MCP server documents a one-call research report with daily support/resistance, forecast backtest accuracy, optional news and correlation. These MCP-only fields are not yet integrated into the website REST profile and would be a follow-up phase after validating Streamable HTTP behavior.


## 2026-12-24 — Coin research profiles deployed
- PR #22 merged to `main` as `2c1e6e081a18ae898649549959c6e58fded29bca`; Render deploy `dep-dcml617lot8c73a635ug` is `live` (2026-12-24T17:15:23Z).
- Successful code CI: run `51632257656` (Python tests, frontend syntax, frontend regression suite). Only documentation commits followed that tested code before merge.
- Render service `srv-dcme15bl550s738dak50` is still Free, one instance, Singapore, `autoDeploy=no`. Do not enable auto-deploy or change plans without authorization. Build logs: package built successfully; app startup complete; homepage and `/api/v1/health` returned HTTP 200.
- Full public JSON readback was blocked from the execution environment. Do not claim the live 10,000-coin refresh or any real provider profile payload was independently validated here. The first browser visit after deployment starts a cold 100-page directory refresh; expect roughly 100 seconds at the provider's one-request-per-second pacing, with progress shown on the page.
- Top 10,000 directory rows and movers link to shareable `/asset/{coin_id}` profiles in new tabs. Global coin search opens profiles. Previous/next navigation follows directory ranks 1 through 10,000.
- Each profile loads eleven CoinLore sections on demand: quote, project profile, markets, liquidity, social stats, daily OHLCV, 24-hour intraday history, multi-period sparklines, technicals, performance and forecast. The daily OHLCV is also plotted in a 30/90/180/365-day candlestick chart. Per-section raw payload, source timestamp when supplied, service receipt time, cache state and availability are retained.
- Profiles are not bulk-prefetched for all 10,000 assets; 110,000 endpoint requests would exceed 30 hours at the documented pacing. Use on-demand access to respect CoinLore fair use. Missing sections stay unavailable/partial; aggregated values remain `live_verified=false`.

- Follow-up PR #24 merged as `cb1cf9f0a20e2d4e43ea100b202f4e47a44bff4e`: coin profile cards now flatten nested project/contract metadata into readable fields and render valid provider HTTP(S) URLs as safe external links; full raw JSON remains available. The exact-head GitHub Actions push and pull-request checks passed before merge.


## 2026-12-24 — Production deployment of Top 10,000 coin research profiles
- PR #22 merged as `2c1e6e081a18ae898649549959c6e58fded29bca`; PR #24 merged as `cb1cf9f0a20e2d4e43ea100b202f4e47a44bff4e`. Both exact-head CI runs passed before merge.
- Main deployed commit: `c7077052916257e73801b67a19df09965153322c`.
- Render service `crypto-live-data-network-api` deployment `dep-dcml6utckfvc73fgio3g` reached `live`. Build logs show successful build, application startup completed, Render announced service live, and homepage `GET /` returned HTTP 200. The health-check endpoint continued returning HTTP 200 during rollout. Render service remains Free, Singapore, auto-deploy disabled; no paid resources were created.
- Profiles for every ranked Top 10,000 directory asset are on-demand. Selecting a coin opens `/asset/{coin_id}` in a new tab from the directory and global search. The page displays eleven CoinLore research sections and a daily OHLCV candlestick chart with 30/90/180/365-day range controls; nested project/contract fields and safe provider links are readable, with complete raw JSON retained.
- Important verification boundary: this execution session could not directly fetch the external Render JSON endpoints, so the complete live 10,000-row CoinLore refresh and per-coin profile payloads have not been independently read back here. The deployed code validates 100 pages of 100 assets before showing the directory; a cold refresh is approximately 99 seconds at the provider's recommended pacing. Profile sections load on demand and may be absent for some assets.
- CoinLore values are aggregated, not exchange-specific live trades. Daily OHLCV is historical completed UTC-day data (up to 365 days), not a live candle feed. Render process-local caches clear after restarts/sleep; no persistent paid database was added.


## Follow-up: CoinLore MCP research enrichment (not yet deployed)
- Branch feat/coinlore-mcp-research-enrichment adds app/exchanges/coinlore_mcp.py and includes a `mcp_research` section in GET /api/v1/coin-research/{coin_id}. The CoinLore endpoint is https://mcp.coinlore.com/mcp; docs specify unauthenticated read-only Streamable HTTP, protocol version 2026-07-28 and tools/call request headers.
- The client invokes research_coin with include_news=true and correlate_with=[bitcoin, ethereum, solana, binance-coin]. This adds daily support/resistance, volatility, 90-day benchmark correlations, model forecast backtest accuracy and up to five recent headlines. News publishers are not verified by CoinLore; forecasts and levels are not guarantees.
- Client supports application/json and text/event-stream, structuredContent and text fallback, 900-second per-coin cache, 1 request/second pacing, HTTP 429/503 and numeric/HTTP-date Retry-After. No credentials, paid resources, account, trading or wallet access.
- CoinLoreAdapter accepts mcp_adapter injection; tests that call get_coin_research use FakeMCPResearch so CI never reaches the live MCP server. Dedicated tests are in tests/test_coinlore_mcp.py.
- Frontend renders MCP summary, facts, news links, warnings and raw response; UI count is 12 sections (11 REST + 1 MCP). README and data contract updated. Exact-head CI run 51633707341 passed all backend and frontend checks. PR #25 merged as 36edd2bd7eebb83bcccdc2f852d58b8f09245e58. Render deployment dep-dcmlacui0phs738tgvlg is live; build succeeded and logs confirmed homepage and health endpoint HTTP 200. The MCP enrichment is deployed. A real profile API/MCP response was not independently read back because external HTTP probes to Render were blocked.

- All twelve profile sections are on-demand (11 REST + one MCP report); the MCP report is cached for 900 seconds. The website supports rank #1–#10,000 navigation, but it does not crawl/precompute every coin profile automatically. This avoids an unbounded multi-day provider crawl and process-local cache loss. To browse sequentially, open rank #1 and use Next rank; the report is fetched when a profile is opened.


## Latest follow-up — keyless global coin directory recovery (2026-12-24)
- Render production logs show the dashboard homepage/static assets and health endpoint return HTTP 200, but `GET /api/v1/coins?page=1&limit=50` repeatedly returned HTTP 503. The confirmed cause is the CoinGecko Demo adapter requiring `COINGECKO_DEMO_API_KEY`. Do not ask the owner to paste a secret into chat.
- Work is isolated on branch `fix/keyless-global-coin-directory-final`, based on current main after PR #25's CoinLore MCP enrichment merge. It adds a keyless CoinLore directory/search implementation to the existing CoinLore adapter and changes the global catalogue API/UI to use it. Preserve the MCP integration already in main.
- No-search uses CoinLore `/assets/` (all listed asset metadata, cached 24 hours) and one batched `/ticker/?id=...` quote request for the visible page (per-asset 60-second cache). Search uses `/search/?q=...&include=market`, capped at 20 results and labelled as limited. If quote retrieval fails, metadata remains visible with null prices and an explicit error. All requests use the existing one-request-per-second gate and Retry-After cooldown.
- Backend/frontend tests and README/data-contract updates are included. Exact-head CI and diff review remain pending. This branch is not merged/deployed. Render auto-deploy is off; do not trigger production deploy until the keyless directory passes CI, is merged, and the project deployment gate is satisfied.
- Other observed failures remain separate: hourly research latest/history endpoints return 503 because the private GitHub report cannot be retrieved without its configured read token; multi-timeframe analysis returned 503. Do not claim those are fixed by the global directory work. The main Coinbase trade/candle endpoints returned 200 in the same production log window.
- Correct current Render deployment record for the previous live MCP release: `dep-dcmlacui0phs738tgvlg`, commit `36edd2bd7eebb83bcccdc2f852d58b8f09245e58`. Earlier deployment `dep-dcml6utckfvc73fgio3g` was superseded/deactivated by it.


## Latest follow-up — research-first low-load dashboard (2026-12-24)
- Current follow-up branch: fix/research-first-low-load-dashboard, based on main after PR #26 merged the keyless CoinLore global directory.
- Landing page is research-first and idle: it makes no API calls until the user opens a workspace.
- Hourly research loads on workspace entry or manual refresh; no five-minute browser polling.
- Other market data (overview, Top 100, Top 10,000, gainers/losers, global catalogue search, chart, exchange comparison and indicator workspaces) loads only when opened.
- Removed browser timers for prices, hourly research, Top 100, Top 10,000, multi-timeframe signal and chart. Top 10,000 background-refresh progress is polled every 15 seconds only while its directory/mover workspace is active.
- Coin profiles remain the primary research feature and are fetched only for the selected asset. Existing REST/MCP pacing and caches remain in place; no bulk prefetch.
- CoinLore directory quote normalization accepts both USD field names and price / market_cap / volume_24h variants; numeric IDs are normalized to strings.
- Tests passed at exact head `3d27daf1a72189d06558525f90e429c7aa780002`; PR #28 was merged as `b59541ace443f72e92504773c18f96427c7bc421`. Production deployment `dep-dcmlj7flot8c73a79us0` is now `live` on Render Free. Homepage and health-check requests returned HTTP 200.
- Preserve the no-cost rule. Do not add a database, paid plan, subscriptions or API secrets.


## Binance Futures hybrid research framework — 2026-12-24
- Added `docs/QUANTUM_INSPIRED_STRATEGY.md` as a research-only specification covering classical risk, funding/OI/taker/order-book/liquidation features, execution-cost models, alpha hypotheses, QUBO/QAOA, QMC and quantum-walk experiments.
- Important corrections are explicit: the supplied edge/odds Kelly shorthand is not the general Kelly formula; QAOA is not quantum annealing/tunnelling; amplitude-estimation query complexity does not imply an automatic fourfold sample reduction on commodity hardware; Almgren–Chriss linear-impact schedules and square-root impact are separate assumptions.
- All supplied numeric performance thresholds and the 5x leverage example are unverified hypotheses, not accepted deployment standards or defaults.
- This work does not enable orders, exchange trading permissions, secrets, paid services or hardware. No live trading; no real-account sizing. Research only.
- Next work: verify current official Binance USD-M Futures public endpoints and data semantics; implement only data adapters that can be tested with provenance/freshness/closed-candle guards. Then build classical risk and execution-cost baselines before any quantum-inspired solver experiment.


## Latest verified repository state — 2026-12-24
- PR #28 (research-first dashboard, lazy workspace loading, removal of browser polling, CoinLore directory ID/field normalization, and quantum-inspired futures research specification) is merged to `main` at `b59541ace443f72e92504773c18f96427c7bc421`.
- Exact-head GitHub Actions run `51636667109` for commit `3d27daf1a72189d06558525f90e429c7aa780002` completed successfully; backend tests and frontend regressions passed.
- Render service remains Free, branch `main`, auto-deploy disabled. No production deploy was triggered for PR #28. Keep the deployed site/version distinct from merged `main` until a separately authorized deployment is made.
- Production is still on commit `b59541ace443f72e92504773c18f96427c7bc421`; therefore the live service may still show the legacy token-based hourly research proxy and older multi-timeframe failure behavior. PR #36 has merged the no-token on-demand hourly report and Bybit Spot fallback into `main`, but those fixes are not deployed. Do not request/store secrets or claim production is fixed before a separately authorized deployment and live verification.
- Binance Futures strategy documentation is a research specification; the initial read-only data adapter, API route and manually triggered workspace are in `feat/binance-futures-readonly-research-rebased` (not merged/deployed). Risk sizing, alpha, optimizer and execution capabilities remain unimplemented.


## Production verification — 2026-12-24
- Current deployed commit: `b59541ace443f72e92504773c18f96427c7bc421`.
- Render deploy: `dep-dcmlj7flot8c73a79us0`; build: `bld-dcmlj7flot8c73a79usg`; status: `live`.
- New instance started successfully. Production logs confirmed `GET /` 200 and `GET /api/v1/health` 200.
- Research-first landing page is idle; data loads only when a workspace is opened. No recurring browser polling remains.
- The Top 10,000 first-time snapshot still needs about 100 sequential CoinLore page requests; it is now user-triggered only, not an idle/background browser task. Status polling is 15 seconds while the directory is active and visible.
- Render auto-deploy remains off; no paid resources, secrets or subscriptions were created.


## Expanded CoinLore MCP follow-up (2026-12-24, clean v2 branch)
- Current clean branch: `feat/coinlore-mcp-expanded-details-clean-v2`, based on latest main after PR #29's research-first deployment record. It supersedes stale/dirty PR #27, PR #30 and PR #31 branches; close those old PRs after the clean PR is merged.
- Composite MCP research uses six sequential read-only calls: `research_coin`; daily and weekly `get_support_resistance`; `get_technical_analysis`; `get_price_forecast`; `get_coin_news` (limit 25). The UI renders full details and per-tool status/timestamps/errors; partial MCP reports are rendered rather than hidden.
- Complete MCP reports cache 900s, partial 120s, rate-limited results are not cached; max 200 coin IDs LRU. REST research cache is max 200 coin IDs LRU. REST transport/server errors stop remaining REST calls to avoid wasting requests, but the independent MCP report is still attempted.
- README, data contract, styles, adapter and frontend/backend tests are updated. Exact-head CI and PR creation remain pending. No production deployment; no secret or paid resource involved.


## Binance USD-M Futures research adapter — merged 2026-12-24
- PR #34, `Add read-only Binance USD-M Futures research workspace`, merged to `main` at `4e7c9cb5dd4631429df5b60c22bb3a4261becd74`.
- Exact-head GitHub Actions run `51638946589` passed for commit `3003c08be17f1436385bff4a66dae7175ef42f0f`, including backend tests, frontend regressions and JavaScript syntax checks. Post-merge main CI run `51639077049` also passed.
- API: `GET /api/v1/research/binance-futures/{symbol}?interval=1h&limit=100`. It fetches public server time, mark/index and funding, funding history, current/historical OI, taker flow, global long/short account ratio, order-book depth and OHLCV.
- Each section preserves source URL, source timestamp where available, receipt time, freshness, availability and error state. Completed candles are filtered using Binance server time. Descriptive features only; no alpha or trade signal.
- Browser workspace requires an explicit Load button; opening it performs no fetch and no polling timer is added. Per-symbol/interval/limit cache is 60 seconds; concurrent same-key refreshes are deduplicated; 418/429 and 5xx cooldowns prevent request bursts.
- No API key, account endpoint, order endpoint, trading permission, paid service or quantum hardware is used. Top-trader API-key endpoints and liquidation streams are omitted.
- Risk sizing, Kelly/CVaR, execution-cost optimizer, alpha signals, QUBO/QAOA, QMC and quantum-walk logic remain research plans, not implemented trading logic.
- Production remains on deploy `dep-dcmlj7flot8c73a79us0`, commit `b59541ace443f72e92504773c18f96427c7bc421`. Render auto-deploy is disabled. PR #34 is merged but this Futures feature has not been deployed; do not deploy without separate authorization.


## Additional research hardening — 2026-12-24
- PR #35 merged bounded frontend request timeouts. The shared API helper defaults to 15 seconds; multi-section CoinLore profiles use 60 seconds; Futures snapshots and hourly report use 90 seconds; optional hourly history uses 30 seconds. Abort errors are surfaced. No polling timers were added.
- PR #36 merged tokenless on-demand hourly market research and Bybit Spot candle fallback. Complete reports cache for one hour; partial for five minutes; unavailable for one minute. The report uses Binance Spot first and Bybit Spot only as a clearly labelled candle fallback. It never mixes a Binance trade observation with Bybit candles.
- Bybit V5 candles are timestamped using Bybit response server time; missing server time is rejected. Incomplete candles are excluded. MACD(12,26,9) requires 34 completed observations.
- The hourly GitHub Actions workflow is manual-only; the hourly cron schedule is disabled to avoid redundant background requests. Manual archival remains optional.
- PR #34 Futures workspace, PR #35 timeout hardening and PR #36 hourly/Bybit fallback are all merged to `main`. Production is still on `b59541ace443f72e92504773c18f96427c7bc421`; none of these later features is deployed. Render auto-deploy remains disabled. Do not deploy without explicit authorization.


## 2026-12-25 handoff — blank coin directory

Current task branch: `fix/restore-blank-coin-directories`.

Changes made:
- `app/exchanges/coinlore.py`: Top 10,000 no longer rejects a valid named asset solely because one or more market quote fields are missing. Missing values remain null; row-level `data_status` and `missing_fields` identify partial data. Market-cap monotonicity is checked across available observations only.
- `app/exchanges/coinpaprika.py`: Top 100 retains valid named assets with missing price or market cap; known market caps sort first, provider rank is a fallback for rows whose market cap is absent. Missing values remain null.
- Added regression tests in `tests/test_coinlore_adapter.py` and `tests/test_coinpaprika.py`.
- README and project step record updated.

Evidence and limits:
- The failure mode was verified by source inspection, not by a captured live API response: both adapters previously dropped/rejected rows with missing quote fields and then required exactly 100 or 10,000 rows.
- Render service `srv-dcme15bl550s738dak50` is free tier, branch `main`, auto-deploy off. Last observed production commit: `b59541ace443f72e92504773c18f96427c7bc421`. The isolated branch is based on the newer repository `main`; it is not deployed.
- Render logs showed status endpoint requests returning HTTP 200 but did not include the response body or confirm the background 100-page refresh completed.
- Tests have not yet been executed. A workflow-run lookup for the latest branch commit returned no runs.

Next agent:
1. Open/review the draft PR and check CI. Run `pytest -q tests/test_coinpaprika.py tests/test_coinlore_adapter.py tests/test_api_contract.py` and the full suite if practical.
2. Add/adjust API/frontend tests to confirm names render with null prices and null market caps.
3. Use a permitted HTTP diagnostic path to inspect live responses for `/api/v1/coins/top-market-cap`, `/api/v1/coins/top-market-cap-10000/status`, and `/api/v1/coins?page=1&limit=10`.
4. If the directory remains blank, investigate the provider request, background refresh state, and frontend navigation/render path separately. Do not assume this adapter fix is the only cause.
5. Do not merge to `main` or trigger a Render deployment without explicit user approval. Do not enable auto-deploy or incur any cost.


### Validation update — 2026-12-25

PR #37 head `fb5dbf97a061f91f83139902dd1d4268adae84d9` passed GitHub Actions run `51665690484`: JavaScript syntax check, full backend pytest suite, and frontend market-data regression tests all succeeded. The prior failing test was corrected to reflect the new null-safe market-cap behavior. This is automated test evidence only; no live provider payload was captured and production has not been deployed.

PR #37 is ready for review. Keep production deployment gated: Render auto-deploy is disabled, and the production service is still on its previously observed commit. Do not trigger a deploy unless the user explicitly approves it.


### Final status after PR #37 merge — 2026-12-25

- PR #37 merged to `main` as `105b206e1cc8d5f0e07c4ceec154707a63a46010` after CI passed at code commit `fb5dbf97a061f91f83139902dd1d4268adae84d9`.
- Render production is unchanged at `b59541ace443f72e92504773c18f96427c7bc421`; service auto-deploy remains disabled. GitHub `main` is now 34 commits ahead of production.
- The fix is merged and test-verified, but not live. Do not trigger a deploy as a shortcut: it would deploy all 34 commits. Review the full release delta or prepare a separately reviewed production-based hotfix, then ask the user for explicit production deployment approval.


## 2026-12-25 handoff — progressive coin directory recovery

Current branch / PR: `fix/progressive-coin-directory`, PR #38.

Root causes addressed:
1. Both market-cap adapters previously dropped/rejected otherwise valid named assets when quote fields were missing (merged already in PR #37).
2. The Top 10,000 refresh fetched 100 pages sequentially and only exposed a directory after all 10,000 rows validated. A late provider failure discarded all earlier successful names and left the UI blank.
3. Top 100 had no alternate source when CoinPaprika failed, and the frontend required exactly 100 rows.
4. Missing 24-hour change values were coerced through `Number(null)` to zero in directory renderers.

PR #38 changes:
- CoinLore stores each fully validated page in a process-local partial snapshot and exposes progress / up to 1,000 rows through the status endpoint. If a later page fails, the validated rows remain available and explicitly labelled partial.
- Frontend displays progressive rows and polls every five seconds only while the relevant view is visible. Only a complete 10,000-row payload is marked ready.
- Top 100 falls back to CoinLore's keyless directory if CoinPaprika is unavailable, labels the fallback source, and fails clearly only if both providers are unavailable.
- Missing change values render as unavailable, not zero.

Validation: GitHub Actions passed at PR #38 head `56ed8907cf6156d6dfe8ca84dd44134ba08e93d8`: backend pytest, frontend syntax check, and frontend regression tests. PR #38 can be merged after review.

Production: Render service `srv-dcme15bl550s738dak50` is configured on `main` with auto-deploy off. Last observed production deploy is still `b59541ace443f72e92504773c18f96427c7bc421`. Do not trigger a deploy without explicit user approval. Current main contains many commits beyond production; review the exact release delta before deployment. Public API JSON was not retrievable through the current diagnostic tool, so perform real post-deploy endpoint and browser checks once a release is approved.


### Merge confirmation and deployment gate — 2026-12-25

- PR #38 merged as `66ae25bca3e0d31d4094a6de2728ca42b08c608a`; CI passed at PR head `0a1eb6780fa778345f00445bffe5595fb21940c5`.
- PR #37 and #38 fixes are integrated into `main`: quote-null-safe rows, progressive first-1,000 visibility during Top 10,000 refresh, partial-data retention after later-page failures, labelled Top-100 CoinLore fallback, and null percentage changes rendered as unavailable.
- Production Render remains at `b59541ace443f72e92504773c18f96427c7bc421`; auto-deploy is off. GitHub `main` is 37 commits ahead of production. No deploy has occurred.
- The website is not fixed live until these commits are deployed. Do not trigger production deploy without explicit user approval. Deploying current `main` releases 37 commits beyond the live build; explain this scope and ask approval. Post-deploy, verify health, Top 100 JSON, Top 10,000 status and progressive snapshot, then inspect the browser directory and retry behavior.


### Final release delta correction — 2026-12-25

- GitHub `main` is 39 commits ahead of production commit `b59541ace443f72e92504773c18f96427c7bc421` after merging PR #38 and recording the project handoff. Render remains on the older commit; auto-deploy is off.
- PR #37 and PR #38 are merged and CI-verified, but the public site is not yet fixed. Deploying current `main` would release 39 commits beyond production. Ask for explicit user approval before any production deploy.


### Foundation audit continuation — 2026-12-25

- Current source audit confirmed Top 100 is CoinPaprika-primary with labelled CoinLore catalogue fallback; older documentation was inconsistent with that implementation.
- Current Top 10,000 collection is a 100-page sequential fetch. PR #39 adds page-level source timestamp provenance and explicit timestamp consistency so the first page's provider timestamp cannot be mistaken for a unified timestamp across the full snapshot.
- Draft PR: https://github.com/subediujwal/crypto-live-data-network/pull/39
- Source terms review is documented in `docs/research/SOURCE_PROVIDER_AUDIT.md`: CoinPaprika Free is personal-use only under current published terms, while CoinLore describes free commercial use with attribution and about one request/second fair-use pacing. No paid option is proposed.
- Code commit `00945fb51454ef932f969a773fb34af15b0d80b2` passed CI. Latest docs-only commit needs its own completed CI result.
- Production remains untouched. Do not deploy or change Render service configuration without the user's explicit approval.


### Additional source-compliance finding — 2026-12-25

- Top 100 attribution was being removed by frontend `textContent` replacement after the API response. PR #39 now retains CoinPaprika attribution for primary results and CoinLore attribution for fallback results, with dynamic content escaped.
- Removed outdated five-minute CoinPaprika freshness claims; current official Free-tier published update window is within 10 minutes. Use source timestamps, not the local cache interval, to assess actual data age.
- Latest code commit: `26a06ab933025c3eb804a18e26e14f723e0656b4`. Check the latest Actions run against the branch head before merge.


### CoinPaprika adapter hardening — 2026-12-25

- Top 100 optional volume and 24-hour change fields are now finite-number validated. Invalid values remain null and are explicitly included in missing_fields.
- Malformed/out-of-range provider last_updated values now produce a null source timestamp rather than an unhandled server error.
- Regression coverage added for NaN, malformed numeric text and extreme timestamps. Commit: 04e62c146ee71ad9ce8659eedbc66dba9cd297c7.
- Check CI for the latest branch head before merge. Production remains untouched.


### Binance event timestamp hardening — 2026-12-25

- Binance recent-trade event timestamps now reject booleans and handle out-of-range epoch values as explicit ExchangeDataError responses instead of unhandled exceptions.
- Regression tests cover boolean and extreme integer timestamps. Commit: a48c1b54c1e1482c482798e0e5fdda71e5e81315.
- Verify the latest GitHub Actions run before merge. Production remains untouched.


### User scope and additional source normalization — 2026-12-25

- User confirms personal research use for now. Keep CoinPaprika as provisional Top 100 primary and CoinLore fallback; keep CoinLore for Top 10,000/catalogue. No paid provider migration.
- Hardened CoinLore catalogue/search/fallback quote fields to finite numbers or null; malformed optional values are listed in missing_fields. Invalid ranks and timezone-naive/malformed timestamps are not trusted.
- Added regression coverage for NaN, Infinity, malformed numeric text, booleans, invalid rank and malformed source timestamp.
- Latest code commits: 1b02aeea45e8ccf2b0f936ce748466f893961f33 and 560519cedfc31e283db1bad764f6935eb0a02ff9. Confirm latest CI for the current branch head before merge.
- Production remains untouched. Continue foundation review before merging or deployment.


## Current state — 2026-12-25

- PR #39 merged into `main`: https://github.com/subediujwal/crypto-live-data-network/pull/39
- Merge commit: `094f9d0e86480a971ec8eaff9d29d5fbb074fb64`.
- Exact PR-head CI run 51669189683 passed: 157 backend tests passed / 1 warning; frontend syntax and frontend market-data regressions passed.
- User confirms personal research use for now. Current source roles: CoinPaprika Top 100 primary with labelled CoinLore fallback; CoinLore Top 10,000/global directory; venue-native exchange feeds remain separate.
- Render service is still configured with auto-deploy OFF. Last live production commit is `b59541ace443f72e92504773c18f96427c7bc421`; PR #39 is merged to GitHub main but not deployed to Render.
- Continue auditing and strengthening code/tests before any website release. Do not trigger a production deployment without explicit approval.


### Additional licensing gate — public reachability

Personal research intent is confirmed, but Render's current service is publicly reachable (`0.0.0.0/0`). Do not assume that personal-use intent automatically authorizes showing CoinPaprika data to arbitrary visitors. Current provider terms/licensing pages restrict redistribution and reserve customer-facing redistribution for Enterprise. Before exposing CoinPaprika-powered data publicly, either restrict access to the owner, obtain written provider clarification, or use a source whose licence clearly allows the intended display. Also verify CoinPaprika's prominent “Powered by CoinPaprika” attribution meets its stated size/visibility rules. No access-control change or provider switch has been made.


### Attribution styling hardening — 2026-12-25

- CoinPaprika's current API terms specify a prominent, legible “Powered by CoinPaprika” credit no smaller than font size 10 and in a distinct color. The general notice was 10px; a dedicated 13.333px (10pt equivalent), bold, blue provider-attribution class is now used for initial and dynamic source credits.
- CoinLore fallback credit uses the same visible style. Frontend regression coverage added. Verify exact current main-head CI before release.


### Latest exact-head CI — 2026-12-25

- Main head: `7ef90fc93259f69e1e7b772b437c6fb2db32c5a0`.
- GitHub Actions run 51669581250 passed: 157 backend tests passed / 1 warning; frontend syntax check passed; all 19 frontend market-data tests passed, including the provider attribution style test.
- CoinPaprika attribution is rendered in a distinct bold blue 13.333px (10pt equivalent) style on both initial and dynamic Top 100 source labels. CoinLore fallback attribution uses the same style.
- Public data licensing gate remains unresolved pending private access or written provider clarification. Do not deploy publicly until that is addressed.


## 2026-12-25 handoff — foundation-first audit and pending-work sequence

### Verified baseline
- Current GitHub `main`: `87e8c35132da475934b3989cccf1c2925c48929e`.
- Exact-main CI run `51669694145`: completed successfully.
- GitHub repository visibility: private.
- Render service `srv-dcme15bl550s738dak50`: Free web service, branch `main`, `autoDeploy=no`, `autoDeployTrigger=off`, IP allowlist `0.0.0.0/0`. The hosted service remains publicly reachable even though the source repository is private.
- No production deployment or Render configuration change was made.

### Old open PRs — do not merge wholesale
- PR #2: `fix/missing-market-values-display`; 322 commits ahead / 148 behind current main; 45 changed files. Its scope includes analyst/scanner/signal modules, storage, Binance Futures changes and other older changes, not only the missing-value UI fix.
- PR #3: `docs/continuous-ai-engineering-mandate`; 4 commits ahead / 148 behind; documentation-only and overlaps existing `CLAUDE.md` task workflow. Review selectively.
- PR #4: `feat/primary-analysis-signal-strip`; stacked on PR #2, 394 commits ahead / 148 behind current main; 14 changed files. Its signal UI depends on backend analyst/scanner/signal/archive components absent from current main.
- CI runs on those historical PR heads passed, but they do not verify compatibility with current main. Create fresh branches from current main and port only audited, still-needed changes.

### Current-main capabilities already present
- Top 100 CoinPaprika rankings with labelled CoinLore fallback and visible provider attribution.
- CoinLore Top 10,000 directory, global catalogue/search, progressive partial refresh and per-page timestamp provenance.
- Per-coin research route `/asset/{coin_id}`, separate-tab navigation from the directory, and a CoinLore aggregated daily candlestick chart.
- Binance/Coinbase latest-trade event-time checks; Binance/Coinbase/Bybit/Kraken market adapters; 1h/4h/1d analysis; read-only Binance Futures research.
- On-demand research summary and manual research JSON publisher.

### Confirmed documentation/architecture gaps
- The current hourly research workflow is manual `workflow_dispatch` only, not scheduled. The source repository is private, so anonymous raw-file publication is not available.
- No analyst/scanner/signal engine is integrated into current main. The old PR proposal requires review of input data, timeframes, confidence semantics, signal expiry/outcome evaluation, archive security, GitHub Actions quotas and free-tier operation before porting.
- No database or durable market-data collector is configured. Process-local caches and background refresh state can disappear on restart/sleep.
- The chart is canvas-based; accessible tabular OHLCV and keyboard exploration remain open tasks.
- Render allows all IPs. User's private-versus-public website choice remains unresolved; do not change access control or assume personal-use provider terms authorize unrestricted public distribution.
- CoinPaprika Free public redistribution/licensing fit is unresolved for an unrestricted hosted service.

### Required next sequence
1. Finish and audit the documentation alignment PR from current main (foundation-first rule, corrected roadmap, current architecture and frontend description, this audit record).
2. Review the signal/scanner proposal against current-main data contracts and provider limits. Design a compatible foundation before porting any signal feature.
3. Implement the analyst/scanner foundation in small independently tested steps, if the design is sound and uses only authorized free resources.
4. Add UI only after the backend contracts and evidence-quality gates are established.
5. Add accessible chart data and missing observability/rate limiting in prioritized steps.
6. Resolve private/public access and provider licensing before any public release.
7. Ask for explicit production deployment approval; automatic deployment remains disabled.

### Engineering discipline
For every task: inspect current code and existing tests first; do not duplicate work; strengthen the foundation before dependent changes; implement narrowly; audit the final diff; run focused and full tests; record exact evidence and limitations. Never claim completion without verification.


## 2026-12-25 handoff — analyst and signal foundation review

- Review document: `docs/research/ANALYST_SIGNAL_FOUNDATION_REVIEW.md`.
- Historical PR #2/#4 code has not been ported or merged. It is based on a stale, diverged branch.
- Critical correctness blockers before implementation: (1) USD reference trades can be selected for USDT candle analysis; (2) cross-venue spreads lack event-time skew checks; (3) report-level `verified` conflates fresh trade data with historical unverified candles; (4) duplicate timeframe rows can inflate completeness/confidence; (5) missing indicator fields are counted as negative evidence.
- The current main already has the core exchange adapters, recent-trade freshness, deterministic indicators, multi-timeframe 1h/4h/1d analysis, research summaries, and Binance Futures research. Reuse these; do not copy old duplicate adapters or existing coin-profile UI.
- Recommended next code task: create a pure, versioned analyst contract and unit tests on a new branch from current main. Keep the API/UI integration separate until quote-currency alignment, event-time alignment, confidence semantics, bounded request costs and access controls are solved.
- The signal archive design depends on a private GitHub branch and a server-side read-only token; no token is configured. SQLite under `/tmp` is ephemeral. Recurring Actions schedule is gated and must remain disabled until quota and archive behaviour are verified.
- No production deployment, secret configuration, Render setting change, paid resource or trading action is authorized.


## 2026-12-25 handoff — pure analyst contract foundation

- New current-main-based branch: `feat/analyst-contract-foundation`.
- Pure versioned analyst module: `app/analysis/analyst.py` (schema v2.0), with 13 new regression tests in `tests/test_analyst.py`.
- Exact branch-head CI run `51671619703`: success; 170 backend tests passed with one existing warning; frontend syntax and frontend market-data regressions passed.
- The contract prevents USD-vs-USDT and wrong-base comparisons, validates event age through report generation, selects the freshest eligible same-quote trade, withholds spread when event timestamps exceed configured skew, rejects duplicate timeframes, separates candle coverage from recent-trade freshness, treats missing indicators as unknown, and bounds scores.
- It is deliberately not connected to FastAPI or UI yet. Next task: inspect access-control and rate-limit options compatible with Render Free and the unresolved private/public choice; then integrate a bounded analyst endpoint with explicit freshness fields.
- Do not port old scanner/signal UI yet. The old signal/archive proposal still needs request-cost, token, durable-storage and workflow review.


## 2026-12-25 handoff — analyst contract merged

- Current main now includes pure analyst contract in `app/analysis/analyst.py`; merge commit `3438b0282223c2a5f1571db6b6cabbfe731a11dc`.
- PR #42 final-head CI run `51671816234` and merged-main push CI run `51671918147` both passed: 171 backend tests, frontend syntax and frontend market-data regressions.
- The module has 14 focused tests and is deliberately not connected to FastAPI or UI.
- Next task is an access-control/request-budget foundation audit: review current public Render reachability, expensive endpoints, existing caches/cooldowns, client identity/proxy semantics and free-tier limits. Do not add the analyst API route until the private/public choice and safe request-cost controls are resolved.
- Existing user decision still needed before release: private owner-only site or public site. Do not change Render IP allowlist or secrets.


## 2026-12-25 handoff — configurable access-control foundation

- Current branch `feat/configurable-app-access-control` adds `app/security.py` and applies it to the full ASGI app.
- `APP_ACCESS_MODE=public` is the default; `private` requires `APP_ACCESS_PASSWORD` (minimum 16 chars) and optionally `APP_ACCESS_USERNAME` (default `owner`). Only `/api/v1/health` bypasses auth. Invalid private configuration fails closed.
- CI run `51672240780` passed: 179 backend tests, frontend syntax and frontend market-data regression tests.
- No Render environment variable, password, secret, IP allowlist or deployment changed. The hosted site remains publicly reachable.
- Access-control setup guide: `docs/ACCESS_CONTROL.md`.
- Remaining before API integration/release: owner must choose private/public; implement endpoint-level rate limiting and bounded upstream request budgets; verify provider licensing for public use. Do not configure secrets or change Render without owner direction.


## 2026-12-25 handoff — API request budget audit

- Review: `docs/research/API_REQUEST_BUDGET_REVIEW.md`.
- Current adapter caches/locks are useful but there is no app-level rate limiter or shared upstream request budget.
- Expensive public paths include cold coin research (up to 11 sequential CoinLore section calls plus MCP), multi-timeframe analysis, research summary, forced hourly report generation, and forced Top 10,000 refresh.
- Top 10,000 status GET can start a refresh; direct Top 10,000 GET can synchronously fetch 100 pages on a cold cache. POST refresh passes `force=True` but returns immediately if a valid cache is ready; it only retries failed/idle refresh. Add a cooldown for repeated failed retries and consider separating read-only status from refresh initiation.
- Binance/Coinbase/Bybit/Kraken direct market routes and multi-timeframe/research summary routes lack a shared per-symbol cache.
- Render sits behind Cloudflare/load balancers. Do not trust arbitrary `X-Forwarded-For` values for security rate limiting; verify trusted proxy chain first. An in-process global request budget is the safe first stage but resets on restart and is shared by all users.
- Next code task: add Top 10,000 force-refresh cooldown with tests and retry metadata; then add route cache/request budgets. Do not add Redis/paid resources. Keep analyst/scanner routes unexposed until this work and the access-model decision are complete.

 
## 2026-12-25 handoff — access-control merge status

- PR #44 merged to current main as `814245b5832ec0ea6c8985df23a0a297808d548d`.
- Final CI run `51672493822` and post-merge main run `51672590694` passed: 181 backend tests, frontend syntax and frontend market-data regression tests.
- The middleware is available but defaults to public. Render environment settings and IP allowlist were not changed; hosted service is still public until the owner chooses and configures a mode.


## 2026-12-25 handoff — Top 10,000 retry cooldown merged

- PR #47 merged as `46e4b155fe50fccbae0d824cb782392e007ff123`.
- Failed Top 10,000 refresh retries are now throttled for five minutes or the longer provider Retry-After period; API returns HTTP 429 with Retry-After.
- Ready-cache behaviour remains unchanged; the endpoint does not force refresh when a valid cache exists.
- CI runs `51673240040` and `51673327505` passed: 185 backend tests, frontend syntax and frontend market-data regression tests.
- Still pending: separate status inspection from refresh initiation; avoid synchronous 100-page cold-cache GET; cache multi-timeframe/research summary per symbol; add application-level request budgets/rate limits and lightweight metrics. Do not trust arbitrary X-Forwarded-For values.


## 2026-12-25 handoff — Top 10,000 cooldown frontend follow-up

- Backend cooldown is already merged and CI-verified in main commit `46e4b155fe50fccbae0d824cb782392e007ff123`: 300 seconds after failure, extended for longer provider Retry-After, with HTTP 429 metadata.
- Frontend previously ignored the API's `detail.message` and `retry_after_seconds`. A follow-up now displays the reason/wait, disables the retry button for the cooldown, and restores the button after the timer or an accepted retry. Regression test added.
- Follow-up branch: `fix/top-10000-refresh-retry-cooldown`. Verify exact-head CI and audit the diff before merging.
- Next after this UI follow-up: make status inspection read-only and move refresh initiation to an explicit action, preserving progressive loading. Then address direct cold-cache GET and per-symbol caches/global request budgets. Per-client limits remain deferred until trusted proxy identity is verified.


## 2026-12-25 handoff — retry cooldown UI follow-up merged

- PR #49 merged as `2af4cdafcf3b389d4f51734fa044ff45b69d4bf4`.
- PR-head run `51673708520` and merged-main run `51673800794` both passed: 185 backend tests / 1 existing warning, frontend syntax, and 20 frontend market-data tests.
- The Top 10,000 retry button now reads API `detail.message`, `retry_after_seconds` and the `Retry-After` header; it displays the wait, disables premature retry attempts and re-enables itself afterward. Backend cooldown logic remains the existing merged implementation.
- Next foundation task: make status inspection read-only and move refresh initiation to an explicit action without breaking progressive loading. Then address direct cold-cache Top 10,000 GET, per-symbol research caches and a shared/global request budget. Per-client limits remain deferred until trusted proxy identity is verified.
- Production is not deployed; Render auto-deploy remains disabled and explicit deployment approval is still required.


## 2026-12-25 handoff — analysis candle caches merged

- PR #50 merged to current main as `862d4430bbbb24066a143176bc405f8c39654ba1`.
- `app/cache.py` provides a bounded process-local per-key single-flight TTL cache. TTL is 15 seconds for single-timeframe analysis, multi-timeframe candle bundles and research-summary candle analysis.
- Cache status and age are exposed; source/receipt timestamps remain original. Multi-timeframe and research-summary routes always fetch the latest trade separately, so live trade observations are not cached with historical candles.
- PR-head CI `51674122472` passed: 195 backend tests / 1 existing warning, frontend syntax and frontend market-data regressions.
- PR #49's Top 10,000 cooldown retry UI was audited and preserved. It displays server cooldown metadata and disables premature retries.
- Next: protect force operations behind an approved private-mode/admin mechanism, add explicit process-local reset tests and lightweight metrics, and assess durable provider quotas. Per-client limits remain deferred until trusted Render proxy identity is verified.


## 2026-12-25 handoff — read-only Top 10,000 status and cache-only snapshot GET

- Current issue: GET /api/v1/coins/top-market-cap-10000/status starts a background refresh when idle; GET /api/v1/coins/top-market-cap-10000 can synchronously fetch 100 pages on a cold cache.
- Planned design on fix/top-10000-readonly-status: status GET is read-only; frontend checks for idle and explicitly POSTs /refresh; direct snapshot GET returns only a complete fresh cache and otherwise responds HTTP 202 with state and instructions. Cache reads must not wait on the long-held full-fetch lock.
- Preserve partial snapshot polling, existing failed-refresh cooldown/429 metadata, and ready-cache response semantics.
- Main already includes bounded single-flight TTL caching for historical analysis candles; do not duplicate or replace that foundation.
- Exact-head CI and diff audit are required before merge. No Render changes, paid resources or production deployment.


## 2026-12-25 handoff — Top 10,000 status separation merged

- PR #54 merged as 7214a3b8794b4da4767aa32d3efd592faa8c01b2.
- PR-head run 51674948094 and merged-main run 51675054999 both passed: 200 backend tests / 1 existing warning, frontend JavaScript syntax, and 21 frontend market-data tests.
- GET /api/v1/coins/top-market-cap-10000/status is read-only. The frontend explicitly POSTs /refresh after the status reports idle.
- Direct Top 10,000 snapshot GET is cache-only and returns HTTP 202 with refresh state/instructions when no complete fresh snapshot is available. It no longer performs a synchronous 100-page provider fetch.
- A non-blocking cache-only accessor avoids waiting on the adapter's full-fetch lock. Existing partial progress, retry cooldown and ready-cache semantics are preserved.
- Next: protect force operations with an approved private-mode/admin mechanism, add explicit process-local reset tests and lightweight metrics, and assess durable provider quotas. Per-client rate limits remain deferred until trusted Render proxy identity is verified.
- Production remains undeployed; Render auto-deploy is disabled and explicit deployment approval is required.


## 2026-12-25 handoff — shared global request budgets merged

- PR #61 merged as a63da10131946aa80dc4ed5e12a7550db1df1429.
- Exact PR-head run 51676064927 and merged-main run 51676188223 both passed: 205 backend tests / 1 existing warning, frontend syntax and 22 frontend market-data tests.
- Limits: coin research 6/min; Binance Futures research 12/min; analysis candle family (single/multi-timeframe, research summary, assistant market) 30/min shared; CoinLore directory search 60/min; CoinPaprika Top 100 12/min.
- HTTP 429 includes Retry-After and RateLimit headers; frontend error messages display the retry wait. AccessControlMiddleware is outermost so private-mode unauthenticated requests do not consume budget.
- Limits are process-local and reset on restart/sleep; they are shared across all visitors and are not durable or per-user quotas. A single visitor can exhaust a budget for everyone. Per-client limits remain deferred until trusted Render proxy identity is verified.
- Next: protect force operations with an approved private-mode/admin mechanism, add process-local reset tests and lightweight metrics, and assess durable provider quotas. No paid resources or production deployment.

## 2026-12-25 — continuation audit checkpoint

- Published `docs/research/CONTINUATION_AUDIT_2026-12-25.md` after inspecting current `main`, roadmap, backend security/request-budget code, CI and Render service state.
- Confirmed current main head at inspection: `be2d66a033477fec8efa1dcd664788627fcc1bb8`; exact-head CI run `51676380146` was still in progress. Previous verified main run `51676188223` passed 205 backend tests (one existing warning), frontend syntax and 22 frontend market-data tests.
- Render API latest live deploy remains `b59541ace443f72e92504773c18f96427c7bc421`; auto-deploy is disabled. Render logs show health endpoint HTTP 200 at 2026-12-24 22:08 UTC only; this is not market-feed verification.
- Found the separate Render static site is connected to `subediujwal/New-research` branch `website`, not this project's repository. Its intended role must be reconciled before changing it.
- Found `force=true` on hourly research can trigger expensive refreshes while access mode defaults to public; the route has a five-minute process-local cooldown but no private-mode gate. Next code task: protect forced regeneration and add authenticated/private plus public-denial tests.
- Request-budget metrics remain unfinished; the inspected main source has no `/api/v1/operations/request-budget` route. Continue with a private-only metrics design only after reviewing cost/privacy and test coverage.
- Remaining gates include analyst API integration, durable retention, accessible OHLCV table, selected-coin signal workflow, verified scheduled publishing, deployed route/feed/UI verification, access-model and provider-licensing resolution.
- No source code, Render settings, environment variables, secrets, paid resources, schedule, trading capability or production deployment changed during this audit. No production deploy is authorized.

## 2026-12-25 handoff — private request-budget metrics implementation

- Branch `feat/request-budget-metrics` adds cumulative allow/deny counters and current-window usage snapshots to `GlobalRequestBudgetMiddleware`.
- Authenticated private-mode users can read `GET /api/v1/ops/request-budgets`; public mode returns 404. The route is protected by the existing AccessControlMiddleware and returns `Cache-Control: no-store`. It exposes no client IP.
- Tests cover current-window counts, cumulative counters, sliding-window pruning, new-instance reset behaviour, public-mode hiding and private-mode authentication.
- Exact branch-head CI `51676704202` passed 211 backend tests / 1 existing warning, frontend syntax and frontend market-data regressions.
- Next: protect hourly `force=true` regeneration behind private-mode authentication; it remains callable in public mode with only a five-minute cooldown. Then review other force/expensive operations. Per-client limits remain deferred until trusted proxy identity is verified.
- No Render access settings changed, no paid resources, and no production deployment.



## 2026-12-25 handoff — forced hourly refresh guard in progress

- Branch: `feat/hourly-force-private-guard`, based on current main after PR #64 merged private request-budget metrics.
- No new request-budget middleware or metrics endpoint; current main already exposes authenticated private-only `GET /api/v1/ops/request-budgets`.
- `force=true` on hourly latest now requires private mode and existing Basic auth. Five-minute cooldown remains. Normal latest/history reads and the frontend refresh button remain unchanged.
- Force-refresh tests now use authenticated private-mode requests and include a public-mode denial case proving the generator is not called.
- README's Top 10,000 status description corrected to read-only.
- Exact-head CI pending. Do not merge until full backend/frontend CI passes and diff is reviewed. No production deployment.



## 2026-12-25 handoff — forced hourly refresh guard merged

- PR #67 merged to main as `4f680236b7ba7463177fd88c4384b9f923444158`.
- Exact-head CI run `51677397278` passed: 212 backend tests / 1 warning, frontend syntax and 22 frontend regressions.
- Forced latest report regeneration now requires private-mode Basic authentication. Existing five-minute cooldown remains; history and normal latest reads are unchanged.
- Frontend refresh does not use `force=true`.
- README Top 10,000 status endpoint description corrected.
- Audit: `docs/research/HOURLY_FORCE_REFRESH_ACCESS_AUDIT.md`.
- Next: audit remaining expensive/forced POST operations, confirm provider licensing and access model, and continue validating live website data without changing production configuration. Per-client limits remain deferred until trusted proxy verification.
- No production deployment.


## 2026-12-25 — Render architecture correction and security/metrics verification

- Corrected `docs/research/CONTINUATION_AUDIT_2026-12-25.md`: `new-research-market-dashboard` is an intentional separate React/TypeScript Binance Futures site from `subediujwal/New-research` branch `website`; its frontend calls Binance public Futures REST directly and does not currently depend on `crypto-live-data-network-api`. The earlier source-mismatch finding is withdrawn.
- The `crypto-live-data-network-api` Render service remains behind its own GitHub main branch, but its integration role with the static dashboard is unconfirmed. Do not redeploy or repoint it without a concrete integration requirement.
- Current main contains the private-only forced hourly refresh guard (PR #67 / commit `4f680236b7ba7463177fd88c4384b9f923444158`) and private-only aggregate request-budget diagnostics at `GET /api/v1/ops/request-budgets` (commit `2c6e327669f27d53cd5746bd91542058ae38e1d8`). Public force requests return 403; public metrics requests return 404; private mode is protected by existing HTTP Basic middleware.
- Exact-head CI run `51677494187` passed on `4f680236b7ba7463177fd88c4384b9f923444158`: 212 backend tests / 1 existing Starlette deprecation warning, frontend JavaScript syntax and 22 frontend market-data regressions.
- Next: audit the Top 10,000 refresh POST and other expensive operations; continue bounded analyst API integration, durable history, accessible OHLCV, scheduled research publication and live dashboard verification. Production deployment remains gated by access model, provider licensing and explicit approval.



## 2026-12-25 handoff — expensive operation audit complete

- Audited every POST/PUT/PATCH/DELETE route and `force` parameter in current main.
- Only POST is the public Top 10,000 refresh action. It is protected by adapter single-flight, a five-minute local failed-retry cooldown, longer provider Retry-After cooldown, and serialized ~1 request/second CoinLore pacing. Existing tests cover duplicate in-progress requests and cooldown behaviour.
- Top 10,000 status GET is read-only; snapshot GET is cache-only.
- The only force query is hourly latest research, now private-mode-only after PR #67.
- Do not add a second limiter or gate the Top 10,000 POST behind private mode; that would break the public refresh button without preventing duplicate work.
- Main CI `51677612274` passed: 212 backend tests / 1 warning, frontend syntax and 22 frontend regressions.
- Audit: `docs/research/EXPENSIVE_OPERATION_ACCESS_AUDIT_2026-12-25.md`.
- Next: continue analyst API integration, durable history assessment, accessible OHLCV alternative, and live website verification. Keep deployment gated by provider licensing, access model and explicit owner approval.



## 2026-12-25 handoff — architecture documentation synchronized

- Corrected `docs/ARCHITECTURE.md` so it reflects the merged shared request budgets, private-only aggregate metrics endpoint and private-mode forced hourly refresh guard.
- Per-client limits remain deferred until trusted Render proxy identity is verified.
- Next implementation priority: wire the existing pure five-timeframe `app/analysis/analyst.py` contract into a read-only API route, preserving candle source provenance, quote-currency compatibility, event-time freshness and explicit insufficient-data states. Do not mark a research scenario as a trading signal or enable execution.
- Continue from current main; inspect the contract/tests and adapters before implementation. Add route budget coverage and tests, then audit the repository and write a dedicated report.
- No production deployment or Render changes.


## 2026-12-25 — five-timeframe analyst API integration checkpoint

- Working branch: `feat/analyst-api-integration`; base: current `main` at `9bc77539f0c05333753db27801094d972303dfe5`.
- Added `GET /api/v1/analysis/analyst/{symbol}` using the existing pure `app/analysis/analyst.py` contract.
- The endpoint loads completed Binance Spot candles for 15m, 1h, 4h, 6h and 1d (250 requested per timeframe), reusing the existing 15-second `_BINANCE_ANALYSIS_CACHE`.
- It fetches fresh public recent trades from Binance, Bybit Spot and Coinbase in parallel. The Bybit adapter now parses `/v5/market/recent-trade` execution timestamps and validates price, size, symbol, trade ID and freshness. Coinbase USD observations remain ineligible as reference prices for USDT candle levels; the analyst contract enforces base/quote matching and event-time skew.
- The endpoint is private-mode-only. Public mode returns 403 before upstream fetches; in private mode the existing HTTP Basic middleware protects it. A private-only shared process-local request budget allows 3 analyst requests per 60 seconds across all visitors on this instance.
- Candle data is cached for 15 seconds; recent trades are refreshed for every report. The route uses a bounded 24-worker executor and 8-second result timeouts. Missing/failed/time-out timeframe or trade observations remain explicitly unavailable; no values are imputed.
- Report scores are bounded evidence weights, not probabilities. `is_trading_signal=false` and `execution_enabled=false`; no account, order or credential endpoints are used.
- Exact-head CI run `51679083015` passed on `e8d77b0b6f5dd36d633c4f27c8b0c1f9a3e3c38e`: 224 backend tests passed (1 existing Starlette warning), frontend JavaScript syntax passed, and 22 frontend market-data regressions passed.
- Earlier intermediate CI failures were investigated and corrected: missing `os` import for private-only budget evaluation, stale route assertions, and a mismatched expected budget path. The exact final-head run above is the passing verification.
- Important integration boundary: the separate public New Research static website still calls Binance Futures directly and does not call this API. The analyst endpoint is private-only, so it is not yet a public website feature. Do not expose it publicly or repoint the static site until the user decides the website access model and the service's provider/licensing gates are resolved.
- PR #73 has been squash-merged to main at 646d1f40bf55ab0708b415e46ee076a74f4ae024 after source review and successful PR-head CI. The post-merge main CI run 51679469581 also passed: 224 backend tests, frontend syntax and 22 frontend market-data regressions.
- Render service crypto-live-data-network-api was rechecked after merge: autoDeploy=no, autoDeployTrigger=off, branch main, Free plan. No production deploy occurred. No Render settings, secrets, paid resources, exchange credentials or trading actions were changed.
- The endpoint remains private-only and the public New Research static site still does not call it. Public integration remains blocked pending an explicit access-model decision and provider/licensing review.


## 2026-12-25 — analyst API PR #73 merged and main verified

- PR #73: https://github.com/subediujwal/crypto-live-data-network/pull/73 — squash-merged.
- Main merge commit: 646d1f40bf55ab0708b415e46ee076a74f4ae024.
- PR-head CI: 51679366438 passed on c1a8f50a17e88572132cda924bbfd2a3903e39c1.
- Post-merge main CI: 51679469581 passed on the merge commit: 224 backend tests, frontend JavaScript syntax, 22 frontend market-data regressions (one existing warning).
- Rechecked Render service configuration after merge: autoDeploy=no, autoDeployTrigger=off, Free plan, branch main. No production deployment was triggered.
- Current main now includes the private-mode-only five-timeframe analyst route and event-time-verified Bybit Spot recent-trade adapter.
- The route is not connected to subediujwal/New-research; that public site remains a separate frontend. Do not expose the route or wire it into the public frontend until access mode and provider/licensing requirements are resolved.
- Next: decide the website access model; then design selected-coin UI integration without leaking Basic-auth credentials into browser code. Continue to defer scanner lifecycle, durable archive and scheduled publication until separately audited.


## 2026-12-25 — analyst API provenance follow-up

- Per-timeframe response rows preserve exchange, source URL, latest completed candle close time, timestamp semantics, receipt time, completed-candle status and cache age.
- Provenance coverage is explicit; missing candle timestamps are not silently reported as complete.
- Coinbase is called only for USD-quoted symbols, avoiding a wasted incompatible USD request for USDT/BUSD/FDUSD pairs.
- The API contract labels the candle product as spot. The route remains private-only and is not connected to the separate public New Research website.


## 2026-12-25 — current handoff after website deployment and analyst API merge

- Public New Research website: https://new-research-market-dashboard.onrender.com
- Render static site is live. Feature commit 222706b062007a25b8e2f7d8e933aca6175bf2c0; latest docs/catalogue deploy a7b17e5fd82be40707ac9c63eb519a3b4dab15df. Production workflow 51679316860 passed homepage and four-report manifest smoke checks.
- The Audit reports workspace exposes four versioned Markdown audits. Report authoring is reviewed GitHub work; automated generation/scheduling is not implemented.
- Crypto Live Data API analyst endpoint is merged to main through PRs #73 and #74. Main commit 45004ccfdf736ef5076b2f6d09f07d57a0282e13; CI 51680172675 passed 227 backend tests, one existing warning, frontend syntax and 22 frontend regressions.
- The analyst endpoint is private-mode-only, uses HTTP Basic and a shared 3/60s request budget, and is not connected to the public static website. Render API auto-deploy remains disabled.
- Provider availability: GitHub Actions runner returned HTTP 451 for Binance Futures; a separate web fetch succeeded. User's Nepal network remains unverified. Do not bypass region restrictions.
- Next tasks: research free durable history, add accessible OHLCV tables/keyboard chart navigation, design a safe authenticated selected-coin analyst UI, verify actual desktop/iPhone access, and decide whether free recurring report publication is reliable. Do not add paid services or expose credentials.


## 2026-12-25 — Master website completion checklist added

- Authoritative task tracker: `docs/WEBSITE_COMPLETION_CHECKLIST.md`. Read this file at the beginning of every future website session; start at the first unchecked task and do not skip a blocking P0 item.
- Active branch at checklist creation: `feat/global-search-market-signals`. Baseline source audit found Global Coin Search, separate-tab coin profiles, a Binance USD-M Futures descriptive research panel and a public three-timeframe (1h/4h/1d) conditional BUY/SELL signal panel backed by `/api/v1/analysis/signal/{symbol}`.
- The Top 10,000 ranked directory and Top Gainers/Top Losers UI are absent from the active frontend; the smaller Top 100 market snapshot remains. The backend Top 10,000 endpoint/cache remains available but is not a user-facing discovery directory.
- CI run 51681965840 failed in backend test `test_dashboard_and_static_assets_are_served` because an old section-order assertion expected market-signals before Top 100/chart. The actual HTML order is overview, Top 100, chart, then market-signals. Updated the test in commit `6fb98d11210f7171ba46212b166c93a6db3db071`; exact-head rerun is pending.
- Do not call the website ready for real signals until the signal contract, same-venue/fresh-trade gating, no-signal cases, source provenance, historical out-of-sample evaluation, mobile UX, access/licensing and deployed smoke tests are complete.
- No deployment, paid resource, credentials, trading execution or access-control changes were made during checklist creation.


## 2026-12-25 — PR #75 signal workspace CI and attribution checkpoint

- The Top 10,000 browser directory and Top Gainers/Top Losers UI are removed; Global Coin Search and separate asset profiles remain.
- The public three-timeframe conditional signal API and UI are integrated in PR #75. The API is on-demand and bounded at 6 requests per 60 seconds shared process-locally. BUY/SELL require completed Binance Spot 1h/4h/1d candles, fresh event-time-verified same-pair trade, 3/3 trend votes, at least 5/6 momentum votes, structural support and no opposing evidence. Otherwise HOLD/no opportunity.
- Exact-head CI run 51682404051 passed on 3e12cb93f3b007230d82cf46a8d9f91542781ff4: backend tests, frontend syntax and frontend market-data regressions.
- Added visible Binance Spot data attribution and links to the official Binance API Market Data Terms and CC BY-NC-SA 4.0. Commercial/monetized use requires separate written permission.
- PR #75 remains open for final review/merge. No Render configuration or production deployment changed. Do not deploy until P0 access/licensing gates are resolved, including CoinPaprika Free public redistribution scope.
\n

## 2026-12-25 — Exact-head PR #75 verification

- Latest PR branch head: ab6cdd50b33f59cbdbc42180a67851bf98f4dfbe.
- Exact-head CI runs 51682557174 and 51682551765 both passed: backend tests, frontend JavaScript syntax, and frontend market-data regression tests.
- Visible Binance Spot attribution and official API Market Data Terms / CC BY-NC-SA 4.0 links are included in the Market Research & Signals workspace.
- Source PR #75 is ready for review/merge. No production deployment has been triggered. The public/private access model and CoinPaprika Free public redistribution scope remain P0 release gates.


## Release blocker — provider data redistribution rights

- Do not assume current attribution is enough for public display. CoinPaprika Free is personal-use only; customer-facing redistribution requires Enterprise. CoinLore API docs advertise free with attribution, but Terms of Use prohibit redistribution without express written consent.
- No paid plan is authorized. Obtain written permission for the actual website use case or replace the provider with a source whose licence clearly permits public display. Keep the licensing checklist open; do not claim legal clearance or make a paid-plan change.
- References: https://coinpaprika.com/api/pricing ; https://coinpaprika.com/terms-api ; https://api.coinlore.net/api/v2/docs/ ; https://dev.coinlore.com/terms-of-use.


## Coin Metrics Community alternative (research only)

Coin Metrics Community API is a possible non-commercial source for selected asset/network/reference-rate metrics. Its API documentation describes Community data as free for non-commercial use under a Creative Commons licence, and its public data archive identifies CC BY-NC 4.0. Coverage is metric/asset-specific, rate-limited, and not a drop-in replacement for broad market-cap rankings or live exchange candles. Do not switch providers until the website's non-commercial status and the exact metrics' Community availability are confirmed. References: https://github.com/coinmetrics/product-docs/blob/master/docs/access-our-data/api/README.md ; https://github.com/coinmetrics/data/blob/master/LICENSE.


## 2026-12-25 — Main-branch Futures and Spot signal audit updates

- Re-read the latest main branch before continuing; it had advanced beyond the earlier feature branch. Main is now the source of truth; do not merge the stale `feat/signal-hardening-release` branch wholesale.
- Updated frontend documentation to accurately describe the integrated Global Coin Search, retired Top 10,000 directory, Spot BUY/SELL scenario workspace and separate Futures research panel.
- Added two durable audits: `docs/research/BINANCE_FUTURES_RESEARCH_PROVENANCE_AUDIT_2026-12-25.md` and `docs/research/MARKET_SIGNAL_ELIGIBILITY_AUDIT_2026-12-25.md`.
- Improved Futures cache-hit freshness recalculation, exact error source URLs, fresh-only premiumIndex candle-finality fallback and visible finality/cache/upstream status.
- Expanded Spot signal tests for malformed source timestamp, non-finite momentum values, malformed trade price, insufficient candle sample, stale trade and HOLD/no-opportunity behavior. Existing main logic already blocks fallback after Binance 403/418/429/451 and enforces an aggregate candle deadline.
- Exact-head CI remains pending: GitHub Actions jobs are failing before runner assignment (`runner_id=0`, no steps/logs). No test failure details are available; do not claim a pass.
- The live Render API remains on old commit `b59541ace443f72e92504773c18f96427c7bc421`, auto-deploy disabled. No deployment was triggered. Live endpoint inspection from this environment was unavailable.
- Next: obtain successful exact-head CI, complete the permitted live endpoint check, then continue to Step 3 provider-ID/profile identity and licensing. Public deployment remains blocked until CoinPaprika/CoinLore and Binance data redistribution rights are cleared in writing.


## GitHub Actions runner allocation check — 2026-12-25

The latest PR #83/#86 attempts were retried; both again completed with `runner_id=0`, empty steps and no logs, so no tests executed. GitHub's public status page currently reports All Systems Operational and Actions Operational, with no current public incident. This does not identify the account/repository-level cause; do not assume a billing or permission cause without evidence. Recheck runner allocation before merging either PR. Source: https://www.githubstatus.com/.


Latest main exact-head check: commit `d4cc25e1c3c0db96c39b2ecacf4e3b7fdf1a0fae`, workflow `51686566903`; runner assignment again failed (`runner_id=0`, no steps/logs). No test result is available. Retry only after runner allocation works.

Latest main HEAD `998b54d9e32b6d1c2e549ade6c8a1fccf21adabe` workflow `51686727211` again failed before runner assignment (`runner_id=0`, no steps/logs); no tests executed.


## Latest website integration handoff — 2026-12-25

- The actual production website is the separate repository subediujwal/New-research, branch website, Render static site new-research-market-dashboard.
- The website does not have a Top 10,000 directory. It has a compact Top 10 Futures overview, which is distinct and should remain. Global Coin Search is being added as a separate workspace; Research Insights and conditional BUY/SELL/HOLD research are already part of the website branch from PR #1.
- New-research PR #4 (branch feat/global-coin-search-integration) adds global CoinLore search and separate-tab /asset/{coin_id} profiles. Exact-head CI passed npm test and npm run build on b007761b0a843fa42a9c6e62040c91702258c312. PR remains open pending API deployment and browser-origin verification.
- API PR #85 (strict CORS allowlist) merged to main as 094985a14ff4256ab362757a46ea6ae0f69b70df. API PR #86 (exact numeric CoinLore provider-ID search) merged as dd95723f86477ec732d48e53777a7cb34afffdb1.
- API CI attempts for PR #85/#86 failed before runner assignment (runner_id=0, no steps). Do not report these as passing tests. The changes were manually reviewed; post-deploy browser/API smoke is still required.
- API Render service is crypto-live-data-network-api. Auto-deploy is disabled and its deployed commit is older than current main. Manual deployment is authorized by the user, but Render tool access requires the user to confirm the workspace named “My Workspace”. Do not deploy until that confirmation arrives.
- After workspace confirmation: inspect service details and current deploy, deploy latest main without changing plans/env/secrets, monitor to live, then smoke-test GET /api/v1/health, GET /api/v1/coins?search=bitcoin, numeric ID search, /asset/{coin_id}, and OPTIONS preflight with Origin https://new-research-market-dashboard.onrender.com. Do not expose secrets.
- Only after API smoke tests pass should New-research PR #4 be merged into website (this triggers the approved static-site production deployment). Then verify global search, new-tab profiles, mobile layout and research/signal panels.
- Binance-derived public research remains non-commercial under CC BY-NC-SA 4.0; no monetization or sale of signals without written permission. No paid services or subscriptions.


## Owner-confirmed purpose and immediate data-source direction — 2026-12-25

## Project purpose and non-commercial scope

Owner-confirmed purpose (2026-12-25): this project is non-commercial. It exists to provide ChatGPT with timely, source-attributed cryptocurrency market data so that analysis and research can use fresher evidence and avoid unsupported assumptions. It is not intended to sell data, provide a paid customer feed, execute trades, or operate as a commercial data-redistribution service. The owner has not authorized subscriptions or spending; use genuinely free sources and disclose limits.

This purpose does not make every provider's terms automatically permissive. Distinguish private/internal AI research use from data displayed or redistributed to the public. Confirm the intended exposure and each source's licence before enabling or claiming public redistribution rights. Treat exchange-origin data, aggregator-derived rankings, reference rates, and analytics as separate source classes with independent attribution, freshness, and licensing rules.

PR #86 (`Support exact CoinLore provider-ID searches`) is MERGED; merge commit `dd95723f86477ec732d48e53777a7cb34afffdb1`. Main already contains numeric provider-ID lookup. Remove earlier stale handoff statements saying PR #86 is open/unmerged.
PR #83 remains open pending CI. PR #88 is a draft signal-reliability change; its description reports CI jobs did not start due to a GitHub billing/spending-limit problem. This is stronger account-specific evidence than the earlier runner-only observations; verify actual Actions usage/billing settings before retrying, without enabling paid spend or changing plans.
Next: determine whether the hosted dashboard is publicly displaying aggregator data or whether only the private/internal AI-facing API is intended. Then evaluate Coin Metrics Community endpoints by exact metric coverage and non-commercial terms. Do not switch the ranking or candle source blindly; Coin Metrics Community is not a full substitute. No paid plans or production deployment.


## Verification status correction — 2026-12-25

PR #86 is merged, but its exact-head workflow `51687850163` completed as failure with `runner_id=0`, an empty steps array, and no runner logs. Therefore the PR's automated tests did not execute in GitHub Actions; merging is not evidence of a green CI run. The numeric-ID implementation is present on `main`, but it still requires successful test execution after the Actions allowance/runner issue is resolved. PR #83 run `51685386492` and PR #88 run `51703277420` show the same no-runner/no-steps pattern. PR #88's author reports a GitHub billing or spending-limit block; verify account/repository Actions allowance without enabling paid spend. No test pass is claimed for these runs.


## Owner-priority website work added — 2026-12-25

The owner requested these urgent tasks for completion today. The canonical checklist is `docs/WEBSITE_COMPLETION_CHECKLIST.md`, section “Owner-priority tasks — requested for 2026-12-25”. Read it before implementation and verify actual frontend/API state; the work is not complete merely because a related API or older UI component exists.

1. Restore/fix Top 10 Gainers and Top 10 Losers inside the Market section. Verify provider data, 24-hour percentage-change ranking, freshness, stablecoin/duplicate handling and tests. Do not reintroduce the retired Top 10,000 directory.
2. Place the existing Global Coin Search inside the Market section. Reuse the current implementation rather than creating a duplicate; preserve global catalogue search, identity disambiguation, pagination and separate-tab profiles.
3. Repair Technical Analysis end-to-end: UI, API, source adapter, candle normalization, indicator calculations, timeframe handling, provenance and safe error states. Verify indicator calculations with deterministic fixtures.
4. Restore/verify Hourly Analysis end-to-end: hourly candles, timezone/boundary alignment, completed-candle rules, intended refresh cadence, report generation, timestamps and failure handling.

Owner requested same-day completion. Work estimate is roughly 8–12 focused engineering hours if the existing API/data sources are usable and the GitHub Actions runner issue does not block verification. Treat this as a planning estimate, not a guarantee. If a provider, architecture or CI blocker expands scope, report it immediately with the evidence and revised estimate. No paid resources or spending, no exchange secrets, no automated trading/orders, and no production deployment without explicit authorization. Continue to handle PR #88 Task A first; do not start Task B or modify PR #89 while Task A remains unverified. Keep the four owner-priority tasks open until end-to-end tests and browser verification pass on the exact commit.


## PR #88 latest status — 2026-12-25

Latest head independently checked: `b4f4c6dd9072e36cbbc14003f596121a34ff1c87`. PR #88 is still open, draft and currently reported `mergeable=false`; do not merge or deploy.

Claude reports:
- 291 tests passed in the subset that does not require FastAPI.
- 22/22 frontend tests passed.
- `node --check app/web/app.js` and `python3 -m compileall -q app tests` passed.
- Full `pytest -q` stopped at collection because FastAPI is unavailable; nine test files remain unexecuted, including the actual FastAPI BUY/SELL/HOLD integration tests.
- GitHub's job annotation reportedly confirms the Actions job was not started due to failed account payments or a spending limit. No test steps ran. Do not enable paid spend or upgrade a plan to unblock this.
- Latest pass adds tests/fixes for misleading server-time diagnostics on unfetched windows and Binance prices that underflow/overflow float use.

These are author-reported local results and have not been independently reproduced here. The real FastAPI route remains unverified. Additional open risks reported: private analyst route lacks continuity/server-time checks; Bybit lacks rate-limit cooldown; candle close times are not validated against interval boundaries; provider socket reads can outlast the 12-second aggregate deadline; no live exchange or browser verification.

Next required action: reconcile the branch against current main (GitHub currently reports mergeable=false), then run all dependencies and the complete test suite in a clean Python 3.11+ environment with FastAPI and httpx available. Capture output proving the nine blocked files and actual FastAPI integration tests ran. Independently review the complete diff, then decide readiness. Keep Task A open; do not start Task B or alter PR #89. The four owner-priority website tasks remain urgent but should not be treated as completed or allowed to obscure this P0 verification gate.



## 2026-12-25 takeover checkpoint — supersedes earlier PR #88 status

Current API PR #88 head is `542dce13e57735814c19ffae09785c83f7a55628`. PR #88 is open, draft, and GitHub reports mergeable=true. Keep draft. The latest exact-head Actions run `51707698416` failed; the job returned no executed steps and no usable logs, so it is not evidence that tests ran. Earlier Claude-reported 291 backend tests and 22/22 frontend tests belong to an earlier head and have not been independently reproduced.

### Work committed on PR #88 branch (not merged)

- Interval-aware candle close-time checks plus regression tests.
- Private analyst candle finality rechecked against Binance server time; cached local-clock flags are recomputed, candle continuity and close interval are validated, and scenario construction requires a valid 4h timeframe.
- Shared Bybit cooldown for HTTP 403/418/429/451 and Bybit API rate-limit retCodes 10006/10018.
- Binance/Bybit request-gate waits bounded by the caller's timeout.
- TTL-cache single-flight wait can be bounded; strict signal path shares its 12-second budget across server time, cache wait, candle requests and fresh trade.
- Regression tests and fixtures updated for these contracts.

Latest Bybit adapter was inspected after removing a transient duplicate tail; only one definition remains for each adapter method. These changes remain unverified until the complete test suite runs. Do not merge or deploy PR #88.

### Exact next actions

1. Review PR #88's complete diff at its latest head; inspect test changes for fixture quality and API compatibility.
2. Run `python3 -m pytest -q` in Python 3.11+ with FastAPI/httpx installed. Do not treat Actions jobs with no steps/logs as test results. Do not spend money or upgrade GitHub/Render plans.
3. Verify actual FastAPI BUY/SELL/HOLD routes and all strict data-quality rejection paths. Re-run JS/frontend checks and Python compile checks.
4. If tests pass, perform an independent review, update checklist and handoff, and only then consider merging. No production deployment without explicit user authorization.
5. Do not modify PR #89.

### Frontend takeover findings

Actual website repo is `subediujwal/New-research`, React/Vite, branch `website`. PR #4 has the existing Global Coin Search component, but currently places it as a separate top-level workspace. Owner requested it inside Market. The current Overview list is Top 10 by quote volume only; Research Insights' top mover/weakest values are calculated only from that top-volume subset. There is no true market-wide Top 10 Gainers/Losers yet. CORS/API production verification is still pending.

After Task A is verified, implement in order:
1. True market-wide Top 10 Gainers and Top 10 Losers.
2. Move/reuse Global Coin Search inside Market.
3. Repair Technical Analysis end-to-end.
4. Repair Hourly Analysis end-to-end.

For each, inspect first, make a focused change, add deterministic tests, run build/tests, verify browser/mobile/desktop, and update docs. No production deploy, paid resources, exchange secrets, or automated trading.



## 2026-12-25 follow-up — latest audit findings

PR #88 latest head: `f8e1061d44578b9a31050b050a976050468346e3`; open/draft/mergeable=true. Exact-head Actions run `51708020025` failed with no executed steps and no usable logs. All new PR #88 changes remain unverified; do not merge.

Additional PR #88 changes since the prior checkpoint include Bybit server-time provenance, correct last-completed-candle source timestamps, strict analyst row eligibility (symbol/source/freshness/server-time/continuity), mandatory verified 4h timeframe for scenario construction, and fail-closed regression tests for server-time loss and gapped 4h candles.

### Hourly Analysis findings

- Hourly workflow is manual-only (`workflow_dispatch`), not scheduled.
- API hourly latest/history are process-local on-demand cache/history and disappear on Render sleep/restart.
- Old API UI says “scheduled” and displays a next scheduled check, which is inaccurate.
- Private archive `docs/research/latest.json` reports unavailable data at 2026-12-24 17:52 UTC; all five requested market summaries returned HTTP 503. Render request logs show 503s on those summary routes.
- The private API repo's report archive is not directly accessible from the public React repo. Do not publish data publicly or add a scheduled public workflow before reviewing provider terms.

### Technical Analysis findings

- Public Binance analysis route and the hourly research summary route currently fetch candles without explicit exchange server time and without continuity/interval-close checks.
- Old API UI formats indicator values with direct `.toFixed()`, which can throw for missing values.
- Python indicators use Wilder-style RSI/ATR; React Futures research engine uses arithmetic-window RSI/ATR. The React candle parser lacks interval-close and continuity checks.
- These separate Technical/Hourly fixes are not yet implemented; keep open.

### Deployment and frontend

Render static site `new-research-market-dashboard.onrender.com` deploys from `website` with auto-deploy enabled. API service `crypto-live-data-network-api.onrender.com` has auto-deploy disabled and remains on deployed commit `b59541a`; current main CORS configuration has not reached production. API repo is private; New-research repo is public. Never push unfinished code to `website` or deploy without explicit authorization.

React New-research Market currently shows Top 10 by quote volume, not market-wide gainers/losers. PR #4 has Global Coin Search as a separate top-level tab; move it into Market. Old API web UI's separate market search does not satisfy the React Market requirement.

### Order
1. Complete PR #88 independent review and full exact-head tests.
2. Technical Analysis correctness and UI safe rendering.
3. Hourly Analysis correctness, availability, and honest scheduling/persistence behavior.
4. True Top 10 Gainers/Losers and Global Coin Search inside Market.
5. Update tests, browser verification, checklist and handoff after every task. No paid resources, secrets, trading, or production deployment.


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

PR #88 code head `d1e227647eef6f624214990586078b652911afb9` now includes current main ancestry; GitHub reports mergeable=true. PR remains draft. The PR body was corrected so earlier Claude-reported 291 backend tests and 22/22 frontend results are explicitly marked as earlier-head results, not current-head verification. No Actions run was returned for the exact code head; the last observed prior-head job failed without executed steps/logs. Isolated candle continuity, analyst eligibility and cache-timeout checks passed, but the complete repository suite and FastAPI BUY/SELL/HOLD route integration remain unverified. Do not merge or deploy.


## 2026-12-25 latest Task A CI result

Latest PR #88 code head is `903fd727bdb916bf828913b0cba02d2cb2b8cf6e`; latest Actions run `51709687389` failed before any steps ran, with zero steps and no retrievable logs. The specific reason was unavailable in the returned job record; earlier runs had account payment/spending-limit annotations. Full backend pytest and FastAPI BUY/SELL/HOLD route verification remain unrun. Isolated candle continuity, analyst eligibility, TTLCache timeout and Binance price-range checks passed but are not repository tests. The signal builder now explicitly forces HOLD if the aggregate request deadline flag is true. Keep PR #88 draft and do not merge/deploy until full exact-head verification.


## 2026-12-25 latest Task A code/CI checkpoint

PR #88 code head `91e08d081a9ba730de340be1b5a63d6d76bd5d07`; latest code change bounds Binance server-time cache-lock waiting within the caller deadline. Exact-head Actions run `51710218500` failed before steps (zero steps, no retrievable logs). Isolated candle, analyst eligibility, cache timeout and Binance price-range checks passed, but no repository test suite has run on this head. Full pytest, FastAPI BUY/SELL/HOLD routes, frontend tests and compile checks remain open. PR #88 stays draft; do not merge/deploy.


## 2026-12-25 — Manual Render/CI continuation audit

See `docs/research/MANUAL_CONTINUATION_AUDIT_2026-12-25.md` for the exact read-only evidence.

- Render service `crypto-live-data-network-api` is serving the root page, CSS and JavaScript with HTTP 200 in service logs; health returns 200 but explicitly does not prove upstream market-data freshness.
- Live Render commit remains `b59541ace443f72e92504773c18f96427c7bc421`; inspected main is `31360f508b113958b7a7010fd2c3761efe1fe781`, 207 commits ahead. Auto-deploy remains disabled; no deployment was triggered.
- Main workflow `51734113747` and later inspected attempt `51735822010` both failed before runner allocation (`runner_id=0`, empty steps). PR #88 head attempts `51710422441` and `51710416607` show the same. These are infrastructure/no-runner outcomes, not executed test failures or passes. Owner should inspect Actions allowance/billing; do not upgrade or spend money without authorization.
- PR #88 remains draft, head `50f4692e0f0b788f6411a3603abe634d481ab1cb`, base current main, structurally mergeable. Manual review confirms it bounds single-flight cache waiting by the remaining 12-second signal request deadline and adds candle continuity/strict provider parsing. These changes remain unverified by automated tests; do not merge or deploy.
- Next: restore free Actions runner availability, run full exact-head checks, independently review PR #88, then continue Technical Analysis and Hourly Analysis audits. Provider licensing remains a public-release gate.


## 2026-12-25 — Homepage market-dashboard redesign (owner priority)
- Owner supplied reference screenshots from CoinMarketCap, Binance, Kraken and Polymarket and explicitly requested the homepage redesign before other work.
- New feature branch: `feat/homepage-market-dashboard-20261225` (based on current main). Replaced the minimal workspace landing page with a dark, mobile-first market dashboard: Coinbase BTC/ETH latest-trade cards, Top 100 market leaders, Top 100-scoped 24h gainers/losers, research shortcuts and provenance notes.
- Uses existing `GET /api/v1/last-trade/coinbase/{BTC-USD,ETH-USD}?max_age_seconds=30` and `GET /api/v1/coins/top-market-cap`; no new provider, key, cost, polling loop or order endpoint. Movers are ranked only inside the returned Top 100 snapshot; known stablecoins are excluded. Source and service receipt timestamps are disclosed.
- Added homepage CSS overrides scoped to `body:not([data-view])`; secondary research pages retain their existing styling. Homepage data loads on initial visit; existing explicit section navigation remains unchanged.
- Changed: `app/web/index.html`, `app/web/app.js`, `app/web/styles.css`, `tests/frontend_market_data.test.cjs`.
- Tests added for homepage structure, responsive styling, Coinbase state mirroring and no hardcoded market values. Exact-head CI has not yet been checked; no tests may be called passed until the workflow executes.
- No production merge, deployment, paid resource or trading functionality.

Next: inspect the exact diff; run JavaScript syntax, frontend regression, full pytest and browser/mobile smoke checks. Fix any failure, then update this handoff and the project memory. Do not deploy without explicit owner approval.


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


## 2026-12-25 — Original homepage market-data integrity follow-up
- Correct repository is subediujwal/crypto-live-data-network; do not use the separate subediujwal/New-research repository for this mission.
- Original homepage redesign is PR #100: https://github.com/subediujwal/crypto-live-data-network/pull/100, branch feat/homepage-market-dashboard-20261225, base main. The branch is draft/unmerged; Render production has not been updated.
- Reviewed renderHomeMarketBoard() and found a correctness issue: Number(null) equals zero, so absent 24h changes could be shown as 0.00%. A missing price could also be coerced to zero before validation.
- Updated app/web/app.js to treat null/undefined/empty/non-finite 24h changes as unavailable, exclude invalid/missing prices, and apply the same parser to mover eligibility and ordering.
- Added a focused regression test in tests/frontend_market_data.test.cjs for missing 24h change, missing price, stablecoin exclusion and positive/negative movers.
- Latest homepage code changes: app/web/app.js commit 9298296aac658868201c5adb9505d1129c1eeaff; frontend regression test commit 41b008c9c2a8f442c2175f54c3d712b8b1513cba.
- CI remains NOT VERIFIED. Existing PR #100 Actions runs 51763809552 and 51763802999 failed with zero job steps; no test command ran. Retry on the updated exact head is required. Local clone was unavailable because the execution environment could not resolve github.com; do not claim local tests ran.
- Next: inspect latest PR head and retry GitHub Actions; if runner provisioning still fails, record the exact failure and request owner help rather than upgrading/spending. Do not merge or deploy without explicit approval.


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


## 2026-12-25 — Homepage stale-asset cache investigation
- Owner reported that the redesigned homepage still looked unchanged after the Render release. Investigated the original production service logs and GitHub source rather than triggering another blind deployment.
- Confirmed Render deploy `dep-dcn3tv56e07s73eoa8lg` is live on merge commit `5d40f46b5c4d5525d1bfde9d41b88ff7fb0c5b6d`. The deployed commit's homepage source changed both `app/web/index.html`, `app/web/styles.css`, and `app/web/app.js` relative to prior production commit `b59541ace443f72e92504773c18f96427c7bc421`.
- Render logs show the owner's client had requested `/static/styles.css` and `/static/app.js` before the new deployment; both URLs had prior cached responses (including 304 responses). The same client requested the root page successfully after deployment (HTTP 200), but no corresponding post-release requests for the two unchanged asset URLs were observed in the returned log window. This is strong evidence that browser cache reuse of the old CSS/JS can explain the unchanged appearance; it is not a direct inspection of the phone's cache contents.
- Fix prepared on branch `fix/homepage-cache-bust-assets-20261225`: add content-fingerprint query strings to stylesheet and script URLs so browsers must request the updated asset versions. Add a regression test that checks both homepage asset URLs carry version tokens.
- Validation status: source replacements and GitHub contents are checked; automated tests have not yet run. Previous Actions runner-allocation failures remain a known blocker; do not claim CI passed.
- Next: review the PR, merge under the owner's prior authorization, manually trigger Render because `autoDeploy=false`, then verify fresh requests for versioned CSS/JS return HTTP 200 and the root HTML references the versioned URLs. Do not mark visual confirmation complete until the new page is actually served and the owner can confirm its display.


## 2026-12-25 — Cache-busting fix merged and deployed
- PR #101 (`https://github.com/subediujwal/crypto-live-data-network/pull/101`) was squash-merged; merge commit `fe0e4c9f3ac26c994134b22fe3b05c64f7eb9c11`.
- Render deployment `dep-dcn40vkipgvc73b8d8ng` built successfully and is `live`; Render's deploy record confirms it deployed the merge commit above. The original free Render service and manual-deploy setting are unchanged.
- Verified GitHub `main` homepage HTML now references fingerprinted assets: `/static/styles.css?v=60017fdc7fbdd293` and `/static/app.js?v=113d338b550fe325`. This forces browsers to request URLs distinct from the pre-release asset URLs.
- Render confirms the new instance started, passed `/api/v1/health` checks, and returned HTTP 200 for its root-page health request. No user-originated request for the new fingerprinted asset URLs has yet appeared in the logs, so actual client-side rendering remains pending confirmation.
- GitHub Actions run `51767951275` failed before runner allocation: job `160038259784` has `steps=[]`, `runner_id=0`, and no runner name. Automated tests were NOT executed; do not claim they passed. The regression test is committed at `tests/test_homepage_cache_busting.py`.
- Next verification: owner should open the production homepage once after this release. Check Render logs for HTTP 200 on the two fingerprinted static asset URLs; if they appear, the browser fetched the new CSS and JavaScript. Ask the owner whether the redesigned dark dashboard is now visible. Do not make another deployment unless evidence shows a remaining defect.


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


## 2026-12-25 — Dark theme verification handoff update
- PR #106 source was independently re-fetched and eight static source checks passed (CSS structure; shared dark palette/view activation; key resource selectors; controls/menus/footer; CSS and JS cache tokens; candlestick grid/axis colors; regression test file presence).
- This does not replace actual pytest execution or browser visual checks.
- Exact-head Actions run `51787430189` failed before runner allocation; job `160100704013` has no steps and no log URL. The available execution environment also cannot clone from GitHub due outbound DNS/network restrictions. No paid runner/resource was created.
- Keep PR #106 draft/unmerged and production unchanged until a real test runtime and visual verification are available. The connected GitHub access cannot repair GitHub-hosted runner provisioning itself.


## 2026-12-25 — Site-wide dark theme merged and deployed
- PR #106 was squash-merged into `main`; merge commit `f36c456d9daba2ee373a981953fba6f6c0f85a5e`.
- Owner explicitly requested production visibility. Render free service `crypto-live-data-network-api` deployed the exact merge commit via deploy `dep-dcn6puks728c73dd8d2g`.
- Render logs show successful Python package build, Uvicorn startup, and the deployment reached terminal status `live` at 2026-12-25 13:18:26 UTC. Latest deploy history confirms this is the live commit.
- Render auto-deploy remains disabled; no additional resources or paid services were created.
- Remaining verification caveats: GitHub Actions runner provisioning prevented automated tests from running; browser/device rendering and actual client asset fetches are not independently confirmed because the available web retrieval client cannot access the Render host. Ask the owner to open the website and hard-refresh, then use request logs to confirm fingerprinted CSS/JS requests if needed.
- Do not claim CI tests passed. Eight static source checks passed before merge; these are not a substitute for test execution.

## Merge-order warning

Do not merge PR #117, #118, #119 or #121 blindly. #117 and #119 are based on an older `main` SHA and both edit shared API/exchange code; #118 is stacked on `fix/technical-analysis-server-time`; #121 includes integrated hourly scanner work and shares `app/main.py`, Binance/Bybit, candle helper and workflow files. Reconcile unique changes and rebase after the runner and live-data gates are fixed. Detailed sequence is in `docs/research/RESEARCH_SCAN_RELIABILITY_AUDIT_2026-12-25.md`.


## Latest test/network checkpoint — 2026-12-25 16:22 UTC

- Isolated copied-source publisher/cache/cached-report harness now: **32 passed in 0.17s**. It includes the four publisher fallback/coverage/sample-count tests and the new permanent 403/418/451 and transient HTTP 500 retry cases. This is not full repo pytest/Node/frontend CI.
- Latest PR #121 head at checkpoint: `91557fb1fad21fb3b780d36aa27cc9e94aa71698`. GitHub Actions remains blocked before test steps (`runner_id=0`, `runner_group_id=0`, empty runner names and `steps=[]`).
- Direct DNS failed for Render, Binance and Bybit hosts; web retrieval could not access Render summary or exchange time. Do not claim current live market-data success or failure from this evidence.
- Keep Issue #120 and PR #121 open; `main` remains manual-dispatch-only; no merge/deployment or paid service.


## 2026-12-25 handoff — owner-confirmed Binance 418 and independent Bybit failover

The owner supplied live Render UI evidence showing Binance HTTP 418 for BTCUSDT, ETHUSDT, BNBUSDT, XRPUSDT and SOLUSDT across 1h/4h/1d, with zero completed candles and fallback suppressed. Coinbase BTC/ETH observations were live-verified at the time; Bybit direct Render availability remains unknown. Full record: `docs/research/RESEARCH_SCAN_FINAL_AUDIT_2026-12-25.md`.

PR #121 now permits independently attributed Bybit Spot candles after Binance 418 while the Binance adapter remains in its shared cooldown. Bybit must provide its own validated candles and a fresh same-venue trade; no cross-venue mixing, proxying, IP rotation or early Binance retry. HTTP 403/429/451 remain fail-closed. Regression tests were added to both research-summary and multi-timeframe paths, but have not run successfully. Latest Actions run 51815070689/job 160188751844 failed before runner allocation (runner_id=0, zero steps). The PR remains draft.

Main workflow is still `workflow_dispatch` only; hourly cron is only on the PR branch. Render service is Free, configured to main, auto-deploy disabled; latest live deploy remains commit `f36c456d9daba2ee373a981953fba6f6c0f85a5e`. No production deployment has been performed. Keep Issue #120 and PR #121 open until exact-head CI, Bybit five-symbol verification, a successful scheduled run and separately approved production deployment are evidenced.

## 2026-12-25 — Read-only Render production inspection after owner workspace approval

The owner approved use of the sole available Render workspace, `My Workspace` (workspace ID retained only in the connected tool context). Read-only inspection identified:

- API service: `crypto-live-data-network-api`, Free plan, region Singapore, branch `main`, auto-deploy disabled, currently not suspended. Latest live deploy is `dep-dcn6puks728c73dd8d2g` on commit `f36c456d9daba2ee373a981953fba6f6c0f85a5e` (site-wide dark theme). No deployment or service configuration was changed.
- Health checks returned HTTP 200 through the inspected Render app logs. This verifies process health only, not market-data availability.
- Render application logs show repeated HTTP 503 responses from `/api/v1/research/hourly/latest` and `/api/v1/research/hourly/history`; the same logs show a 503 from `/assistant/market/BTCUSDT` and a 503 from `/api/v1/analysis/binance/BNBUSDT?interval=1h&limit=100`.
- The log entry `GET /api/v1/market/bybit/BTCUSDT` returned HTTP 200. Source inspection confirms this endpoint is only the Bybit ticker snapshot route (`get_bybit_ticker`); it does **not** verify Bybit OHLCV candles or recent-trade freshness. Do not treat this 200 as proof that Bybit fallback is ready for research signals.
- A request-log query filtered to HTTP 500/502/503 returned no separately indexed request-log rows; the 503 evidence above comes from the app's Uvicorn access-log messages. Error-level app logs were empty in the inspected query.
- Main-branch source inspection confirms `get_research_summary()` currently falls back from Binance to Bybit on any `ExchangeDataError`, including access/rate restriction statuses; it does not pass Binance server time to candle retrieval or validate the full contiguous candle window in the way PR #121 now proposes. The standalone Bybit ticker route is distinct from the Bybit candle route.
- PR #121 contains the intended restriction-aware 418-specific independent Bybit candle failover, same-venue recent-trade checks, server-time/finality and candle-window validation, bounded hourly scan and improved diagnostics. It remains draft and not deployed; exact-head CI and five-symbol Bybit candle/trade verification remain mandatory.

Current next actions: (1) keep PR #121 unmerged until its exact-head CI can actually execute; (2) verify Bybit Spot candles and recent-trade endpoints from Render for all five symbols without touching Binance during its 418 cooldown; (3) inspect the detailed 503 response payloads once available; (4) separately address the Technical Analysis route's server-time/freshness metadata gaps. Do not deploy, enable paid runners, add paid services, or change production settings without the relevant approval. These checks did not modify production.


### Additional Render log query detail — 2026-12-25
- Filtered app logs specifically for `/api/v1/candles/bybit/`: no matching requests were present in the returned log window. Therefore Bybit Spot OHLCV has not yet been demonstrated in production logs.
- Filtered app logs for `/api/v1/research/summary/`: repeated HTTP 503s are present for BTCUSDT, ETHUSDT, BNBUSDT, XRPUSDT and SOLUSDT on 2026-12-24, including paired retries roughly eight seconds apart. The most recent matched summary log predates the current 2026-12-25 API inspection; do not describe it as a live test performed now.
- Filtered app logs for `/api/v1/analysis/binance/`: repeated HTTP 503s include BTCUSDT and ETHUSDT on 2026-12-24 and ETHUSDT/BNBUSDT on 2026-12-25. These are Uvicorn app access-log lines, not provider response bodies, so they do not identify the exact upstream status by themselves.
- Render's request-log query for 500/502/503 returned no separate indexed request rows in the selected period. Application error-level logs were empty in the inspected query. The API catches provider failures and maps them to HTTP errors, so the access log alone is insufficient to recover the response detail. Do not infer that every 503 is necessarily Binance 418.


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



## Independent provider due-diligence follow-up — 2026-12-25 16:47 UTC

- **Bybit:** official restricted-jurisdiction guidance (last updated 2026-10-16) lists Singapore as an excluded jurisdiction. Render's production service is hosted in Singapore. Bybit's separate API integration guidance explicitly mentions US and mainland-China IP restrictions, but does not list Singapore. This does not prove the public market-data endpoints will return a geographic 403/451, nor does API reachability alone establish permission. Do not probe or enable Bybit from the Singapore-hosted service until its public-market-data use from that hosting location is confirmed as permitted. Do not change region, rotate IPs, or disguise origin to get around a restriction. Sources: https://www.bybit.com/en/help-center/article/Service-Restricted-Countries/trade/spot and https://bybit-exchange.github.io/docs/v5/guide .
- **Kraken candidate:** official market coverage lists BTC, BNB, ETH, XRP and SOL with USDT quote markets. Its public REST OHLC supports intervals 60, 240 and 1440 minutes (1h/4h/1d), returns up to 720 completed candles plus the current candle, and its public Trades endpoint returns up to 1,000 trades. Public endpoints require no API key. Official rate guidance says public OHLC/Trades are rate-limited by IP and pair and recommends no more than one call per second; implement a shared global limiter and keep calls serial if selected. Sources: https://support.kraken.com/articles/kraken-markets ; https://docs.kraken.com/exchange/guides/general/historical-data ; https://support.kraken.com/gb/articles/206548367-what-are-the-api-rate-limits- .
- Kraken's current location guidance says it is not licensed or regulated in Singapore; this is a regulatory caution, not evidence that its public market-data endpoint is blocked. Its API guidance says prior permission is required for certain non-personal commercial uses of public data. This project is stated to be non-commercial and personal; do not redistribute the data or treat public access as an unlimited data licence. Sources: https://support.kraken.com/articles/where-is-kraken-licensed-or-regulated and https://docs-legacy.kraken.com/api/docs/guides/global-intro/ .
- No Bybit or Kraken public endpoint was successfully queried from Render in this checkpoint. Render's seven-day logs show zero requests to the existing Bybit candle and market routes, zero research-summary requests, and zero multi-timeframe analysis requests. Thus Bybit and Kraken availability, status codes, error codes, timestamp accuracy, candle continuity, trade freshness, and geographic behavior remain **unverified**. Kraken is a documented coverage candidate, not an implemented or verified fallback.
- Next permitted technical step after provider-use eligibility is resolved: implement a venue-isolated Kraken adapter with AssetPairs-based symbol resolution, exchange server-time checks, 1h/4h/1d OHLCV, recent-trade event-time verification, 1 req/s global pacing, bounded cooldowns, and unit tests; then verify it from Render only after a safe deployment is explicitly authorized.



## Coinbase and provider data-rights follow-up — 2026-12-25 16:48 UTC

- **Coinbase candidate:** Coinbase's current public market listings show BTC/USDT, ETH/USDT, XRP/USDT and SOL/USDT; the BNB top-pair listing found is BNB/USD, not BNB/USDT. Its Advanced Trade public candle endpoint is unauthenticated and documents 1h, 4h and 1d granularities with a maximum of 350 candles; public market-trades and server-time endpoints are also documented. Coinbase Singapore Pte. Ltd. holds an MAS Major Payment Institution licence. Sources: https://www.coinbase.com/converter ; https://docs.cdp.coinbase.com/api-reference/advanced-trade-api/rest-api/public/get-public-product-candles ; https://github.com/coinbase/coinbase-advanced-py/blob/master/coinbase/rest/public.py ; https://www.coinbase.com/legal/user_agreement/singapore .
- **Coinbase data-use caution:** Coinbase's Market Data Terms license personal/research use but prohibit redistribution or dissemination of Market Data and Derived Works to third parties without written consent. Because this project is explicitly intended to pass market data into ChatGPT, do not assume that non-commercial status alone resolves this restriction. Confirm whether private use through ChatGPT is covered or obtain written permission before enabling Coinbase data in this network. Source: https://www.coinbase.com/legal/market_data .
- **Bybit data-use caution:** its API Terms prohibit repackaging/reselling API or Service Data and commercial exploitation; the restricted-jurisdiction list also includes Singapore. The official Bybit AI-integration privacy page describes an authorized read-only integration returning public market data to ChatGPT, but that does not automatically grant this independent project the same authorization. Sources: https://www.bybit.com/common-static/compliance/legal/BYBIT/df1923006718fbba8ba70d7d762b9866.pdf ; https://www.bybit.com/en/help-center/article/Service-Restricted-Countries/trade/spot ; https://agent.bybit.com/mcp/privacy .
- **Kraken data-use caution:** public API documentation supports the required pairs/timeframes and public endpoints without an API key, but Kraken's API guidance says prior permission is required for certain non-personal commercial uses; its location guidance says it is not licensed or regulated in Singapore. The user's stated project is private/non-commercial, but use of a third-party AI service should still be checked against provider terms. Sources: https://docs-legacy.kraken.com/api/docs/guides/global-intro/ ; https://support.kraken.com/articles/where-is-kraken-licensed-or-regulated .
- **Provider decision:** Coinbase is a technically promising fallback for four USDT pairs, Kraken for all five, and Bybit for all five technically according to its V5 Spot API. None has been verified from Render in this audit. Do not implement/enable a provider in production until both live data correctness and the intended private ChatGPT use are confirmed to be permitted. No public redistribution is intended.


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


## Production-code-path safety finding — deployed commit rechecked

The deployed Render commit `f36c456d9daba2ee373a981953fba6f6c0f85a5e` was checked directly, not inferred from a later feature-branch diff. Its `app/main.py` blob is `51a700b0cc60bb795ee969b99a15cf9c88f87e61` and contains no `BYBIT_DATA_ACCESS_ENABLED` or `COINBASE_DATA_ACCESS_ENABLED` opt-in gates.

Observed deployed-code paths:
- Direct Bybit ticker route `/api/v1/market/bybit/{symbol}` calls `bybit_adapter.get_ticker` (around line 457).
- Direct Bybit candle route `/api/v1/candles/bybit/{symbol}` calls `bybit_adapter.get_klines` (around line 563).
- Direct Coinbase trade and candle routes call Coinbase adapters (around lines 511 and 539).
- Multi-timeframe analysis attempts Bybit after non-restriction Binance errors, but explicitly stops on Binance 403/418/429/451 (around line 660).
- **The deployed single-timeframe research-summary route attempts Bybit fallback for every Binance `ExchangeDataError`, including HTTP 418** (around line 842). This differs from the multi-timeframe route and from the intended restriction handling. Whether that Bybit request succeeded or was blocked was not independently observed; this is a code-path finding, not a live network claim.
- The analyst path schedules Bybit trade observations and schedules Coinbase observations for USD-quoted pairs without the new provider opt-in gates (around lines 1110–1135).

The feature branch `fix/research-scan-reliability` contains default-off Bybit/Coinbase gates and checks them on direct routes, fallback paths, and analyst scheduling. However, that branch is not deployed. Therefore the current production deployment is not yet protected by the feature-branch provider access policy. No production request was made and no environment setting or deployment was changed.

**Required disposition:** keep PR #121 open/draft and do not deploy until exact-head CI passes and the provider-gate changes are reviewed. Treat production's existing Bybit/Coinbase paths as a potential unauthorized-access exposure if those endpoints are called; available filtered logs did not show a recent research-summary request, and do not prove that no other endpoint was used.


## Follow-up: deployed provider gates and exact-head runner retry

- Direct inspection of deployed commit `f36c456d9daba2ee373a981953fba6f6c0f85a5e` confirms its `app/main.py` blob `51a700b0cc60bb795ee969b99a15cf9c88f87e61` has no default-off Bybit/Coinbase access flags. The deployed code exposes direct Bybit ticker/candle routes and Coinbase trade/candle routes; it also schedules Bybit analyst trades (and Coinbase analyst trades for USD pairs) without the feature-branch gates.
- The deployed multi-timeframe path stops on Binance 403/418/429/451, but the deployed single-timeframe `/api/v1/research/summary/{symbol}` handler attempts Bybit fallback for any Binance `ExchangeDataError`, including 418. This is a source-code finding; it does not prove that a Bybit request succeeded. The feature branch corrects the policy: 418 is treated as Binance-specific, Bybit is only independently queried when its explicit access flag is enabled, and Bybit/Coinbase flags default false.
- The exact-head Actions run `51820502897` for prior head `7cda44884e22bffeccdc59ed85e266bf5497664f` has now failed before any step; job `160206098976` has `steps=null` and no job logs. No tests executed.
- Production remains unchanged; no request was made to Binance, Bybit or Coinbase, no provider flag was enabled, and no deployment was initiated. Keep the production provider-gate exposure and single-timeframe 418 fallback discrepancy open until the reviewed PR is testable and separately approved for deployment.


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

## 2026-12-26 latest handoff — current authoritative branch state

- Continue only in `subediujwal/crypto-live-data-network`, branch `fix/research-scan-reliability` (parent PR #121). Do not switch to the stale child PR #129 branch or separate provider-policy PR #240; their relevant changes have been ported into this branch.
- Latest verified code head before documentation-only updates: `7057f46421923e9e79745610bf43170fc52cebbe`. GitHub Actions run `51976239389`, job `160702131788`: 394 backend tests passed, 29 frontend tests passed, JS syntax passed.
- Subsequent changes are documentation-only: provider rights matrix clarification and audit/handoff records. Latest documentation head: `756781881902a1069543d9c634d9dfce03d339c2`; a workflow run for the preceding docs head was in progress at handoff.
- The provider policy is now implemented in code: default-deny flags for Binance Spot, Binance USD-M Futures, Coinbase, Bybit, Kraken, CoinPaprika, CoinLore and CoinGecko Demo; guarded HTTP transports; CoinLore MCP cache/network guard; route middleware blocks provider-backed cache responses and requires clearance for every possible source in multi-provider responses.
- Production provider flags remain false. Do not enable them merely to make the dashboard work. The public ChatGPT-facing data relay still needs written provider permission; Bybit is not approved from the reported Singapore Render region.
- Binance 418 cooldown is still process-local; no approved durable shared store is confirmed under Free-only constraints. Do not claim restart persistence or use paid infrastructure.
- Binance Spot HTTP 418 remains a live-data blocker. The research-summary route is fail-closed after explicit restrictions; the multi-timeframe route can request independently attributed Bybit candles after 418 only when Bybit is enabled, but that source remains disabled pending jurisdiction and data-use clearance.
- 6h is included in the current research-summary and multi-timeframe contract; current multi-timeframe set is 1h/4h/6h.
- No merge or production deployment has occurred. PR #121 is still draft and GitHub currently reports it non-mergeable/dirty; inspect/reconcile before any merge. Do not merge PR #129 or PR #240 separately.
- No fresh production scan has been verified. Before declaring trading readiness, obtain provider rights, approve an eligible source, deploy only with explicit owner approval, then verify fresh complete same-venue candles and recent trades on the live service.
- The older notes above saying GitHub Actions had no runner and no tests ran are historical; Actions later resumed and the successful run above supersedes them.

