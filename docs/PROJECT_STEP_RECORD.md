# Project Step Record and Claude Handoff

Last updated: 2026-12-24

This file is the durable handoff and chronological work log for ChatGPT, Claude, and human contributors. Append new dated entries; do not erase earlier decisions or turn unverified claims into facts.

## Project objective

Build a source-aware cryptocurrency market-data, analytics, research, and decision-support platform for people and AI research agents. Prioritize trustworthy data, explicit provenance, freshness, reproducibility, and honest failure states.

## Repository

- GitHub repository: https://github.com/subediujwal/crypto-live-data-network
- Default branch observed: `main`
- Repository visibility observed by connected GitHub integration: private
- Production API/dashboard URL recorded in README: https://crypto-live-data-network-api.onrender.com
- Render service is documented as Free plan; re-check current limits and service state before relying on them.

## Non-negotiable project constraints

1. No automatic trading, order placement, or execution.
2. Never expose, request, commit, or log exchange API secret keys.
3. No spending, paid plans, subscriptions, paid databases, or recurring costs without explicit owner authorization. Prefer free resources and disclose their quotas, sleep behaviour, persistence, and reliability limits.
4. Preserve separate exchange/venue provenance. Do not blend Binance, Coinbase, or other venue values without explicit labelling.
5. Never label stale, cached, estimated, fallback, or unavailable data as verified live data.
6. Prefer accuracy and reliability over returning a market opinion. If data is incomplete or stale, say so and withhold conclusions that depend on it.
7. Keep records of tests, changes, deployment checks, and unresolved issues. Do not claim checks that were not actually performed.

## Repository baseline observed on 2026-12-24

The following was read from the repository's current `README.md` through the connected GitHub integration. It is a README-level inventory, not an independent source-code or production verification.

Documented capabilities:
- FastAPI service and responsive dashboard.
- Binance Spot ticker and OHLCV candles.
- Coinbase public OHLCV candles.
- Separate recent-trade endpoints for Binance and Coinbase with event-time freshness checks.
- Health and data-quality endpoints.
- Technical analysis including RSI, MACD, EMA, Bollinger Bands, ATR, VWAP, momentum, realized volatility, pivot support/resistance, breakout, and market-structure labels.
- AI-friendly research summary and multi-timeframe analysis endpoints with provenance and partial-failure states.
- OpenAPI documentation.

README-documented limitations (must be rechecked against code and live service):
- Binance ticker response has no source event timestamp.
- Candle timestamps represent candle buckets, not latest trades.
- Coinbase candles are limited to 350 buckets per request.
- Historical persistence, continuous collection, WebSocket streaming, order books, and additional exchanges are not implemented.
- README says `live_verified=false` for ticker/candle data where latest-trade freshness is not established.
- Render Free plan limitations apply; no database, paid add-on, paid plan, or external credential is documented.

## Prior external engineering review note — status UNVERIFIED

A review shared in the conversation on 2026-12-24 reported:
- Live pages and API schema loaded.
- Repository access from that review session prompted for login, so its source-code audit was not completed.
- The reviewer said success responses did not have a defined structure and could not reliably communicate exchange source or age.
- The reviewer did not test live market data, dashboard behaviour, or the cause of Binance 503 responses.
- The reviewer stated no GitHub or Render changes were made during that review.

Important: this review note may predate the current README and implementation. Do not assume the API still lacks response schemas. Inspect current code, OpenAPI output, tests, and production responses before confirming or closing any finding. The existence of documented newer endpoints means the implementation may have changed since that review.

## Required step-by-step work sequence

### Step 1 — Establish the actual baseline
- Confirm repository, branch, latest commit, and clean/dirty working tree.
- Inspect the complete file tree and project instructions.
- Run the existing test suite before editing; record exact command and result.
- Identify the deployed commit if available. Do not assume production matches `main`.

### Step 2 — Audit API contracts
- Enumerate every public API endpoint.
- Compare actual success and error payloads with OpenAPI schemas and tests.
- Confirm stable response models and versioning.
- Check that source venue, symbol, timeframe, event/observation time, retrieval time, freshness, verification, and degraded/error states are explicit where relevant.
- Check that timestamps have documented units and timezone semantics.
- Add contract tests for success, validation failure, provider failure, timeout, rate limit, partial data, and stale data.

### Step 3 — Audit provider integrations and freshness
- Trace Binance and Coinbase independently from request to response.
- Verify provider-specific symbol formats, interval mappings, limits, timestamp semantics, timeout behaviour, and rate-limit handling.
- Check whether a response is truly latest-trade data or only a ticker/candle snapshot.
- Verify freshness using source event timestamps, not retrieval time alone.
- Never hide a provider outage behind another venue's data. Label fallback source and degraded state explicitly.

### Step 4 — Audit dashboard and consumer behaviour
- Verify loading, empty, stale, partial, and error states.
- Confirm that venue and timestamps remain visible and are not mixed.
- Check that the UI does not imply global market coverage or unsupported statistics.
- Test responsive behaviour and key navigation flows.

### Step 5 — Review reliability and free-tier operation
- Investigate observed 503s using application logs, provider responses, and deployment health; do not assume the cause.
- Review retry/backoff, timeouts, caching, concurrency, and provider cooldown handling.
- Re-check current free-tier quotas, sleeping, persistence, and limits before depending on them.
- Do not add paid infrastructure or a database without explicit authorization.

### Step 6 — Fix in small, testable changes
- Prioritize correctness and contract consistency over new features.
- Add regression tests before/with fixes.
- Keep exchange separation and all safety constraints intact.
- Avoid unrelated refactors.

### Step 7 — Verify and hand off
- Run focused and full tests; report exact outcomes.
- Inspect the complete diff and check for secrets.
- Update this record with date, commit, changed files, test evidence, unresolved risks, and next action.
- Deployment is a separate verification step. State clearly whether it was deployed and whether production was checked.

## Work log

### 2026-12-24 — Repository handoff established
- Read repository `README.md` from `subediujwal/crypto-live-data-network`.
- Confirmed the README documents separate Binance/Coinbase data paths, freshness-aware recent-trade endpoints, research summary, and multi-timeframe analysis.
- Added this handoff record and root `CLAUDE.md` so Claude can discover the project constraints and required workflow.
- No application source code, tests, Render configuration, environment variables, secrets, or production deployment were changed as part of this documentation handoff.
- Tests: not run; documentation-only change.
- Production: not checked during this handoff.
- Next: Claude should follow Step 1 and then complete Steps 2–5 before proposing code changes.


### 2026-12-24 — CLDN production hotfix PR #5: isolate market-data recovery from stacked feature PRs
- Reason for a separate production hotfix: PR #2 contains 45 files spanning analyst/scanners/signals, exchange adapters, futures, storage, frontend and documentation; PR #4 is stacked on PR #2 and includes selected-coin research and workflow changes. Neither should be merged wholesale solely to repair the production dashboard. The production main branch already contains Coinbase recent-trade and candle API routes, so a focused patch can restore the primary market display without pulling in those unrelated features.
- Created branch fix/coinbase-live-dashboard from main commit 5001e540dc75c39d4a9b5f488d0fc1f262c4ecac.
- Production-baseline changes:
  1. app/web/app.js:
     - Null-guard optional #refresh listener so startup continues.
     - Route BTC/ETH overview prices through Coinbase BTC-USD/ETH-USD recent-trade endpoints with max_age_seconds=30.
     - Display source_timestamp, received_at, freshness.age_ms and LIVE-VERIFIED / STALE / NOT LIVE-VERIFIED / UNAVAILABLE.
     - Clear prior prices when a provider request fails.
     - Default candlestick chart data path to Coinbase native USD products; display the actual product and candle bucket vs service receipt timestamps.
     - Refresh latest chart window every 30 seconds while visible; serialize requests, queue a changed symbol/timeframe after the active request, and reject outdated responses.
     - Fix formatter so null/empty values remain unavailable rather than being coerced to zero.
     - app.js commit: 5f6bd543891e96c84abf7d4f4eb176afc1140049.
  2. app/web/index.html:
     - Label overview prices as USD/Coinbase; identify Coinbase candle source and timestamp limitations.
     - commit: 0c2ced04daae0d0e4857dcaa32dd4aa16d1a611e.
  3. tests/frontend_market_data.test.cjs:
     - Added Node regression tests for Coinbase routing, verified/stale/error display, old-price clearing, overlap protection, startup guard, Coinbase candle route and refresh scheduling, and static DOM reference audit.
     - commit: b52eb62440a0b5c02946c258910bcfc3f3d4fc77.
  4. tests/test_app_features.py:
     - Replaced outdated Binance dashboard expectations with Coinbase event-time verified routing and both price/chart refresh assertions.
     - commit: 500551108c91b615d27a3c6f65b19f705c3ec529.
  5. .github/workflows/tests.yml:
     - Added Node frontend recovery regression suite after pytest.
     - commit: 484bb0f57bb55b82188f35dfd43d092619ed3e65.
- Opened draft PR #5 to main: https://github.com/subediujwal/crypto-live-data-network/pull/5. Initial PR head: 500551108c91b615d27a3c6f65b19f705c3ec529. CI pending; check latest head after documentation updates.
- Static DOM audit of the production baseline: 82 literal getElementById helper references were checked against main index.html; only absent ID is refresh, and the new listener is null-guarded.
- No PR #2 or #4 merge, no production deployment, no Render setting or environment-variable change, no secret change, and no paid resource.
- Live verification is still NOT VERIFIED: direct assistant web access to Render endpoints failed; no live response body, production browser trace, two-cycle advancing source timestamp, or screenshot captured.
- Next: complete docs updates and inspect exact diff; run PR #5 CI on latest head; if green, PR #5 is the isolated route to main. Because Render auto-deploy is OFF, merging PR #5 will not deploy automatically. Stop and request explicit owner approval before manually triggering a production deploy. Only after that approval can the production browser be checked and an unmodified screenshot be committed under docs/evidence/.
- Mission status: IN PROGRESS. Do not declare success based on CI alone.


### 2026-12-24 — CLDN production hotfix PR #5: CI feedback and final code verification
- Initial PR #5 CI on head 72fa9297f6b1714055973e440cb8b53b595dbaeb failed one pre-existing dashboard assertion because it expected the Binance loading placeholder. Updated it to the Coinbase placeholder in tests/test_app_features.py; correction commit 4f02784a8f3a0687c4ac469d1a05a3438d6fa6bd.
- Added volume bars to the Coinbase OHLCV chart so the visual chart represents volume as well as open/high/low/close; chart metadata also labels whether the final candle is forming or closed. Code commit e262977c896b8fb790b84c5fa7cfd4456fa15c09.
- Added a frontend regression assertion for the volume bars; test commit 315e39872a71e0c7fc899c7113c688e031b26c6f.
- Final GitHub Actions run for exact PR #5 head 315e39872a71e0c7fc899c7113c688e031b26c6f:
  - JavaScript syntax check passed.
  - Backend pytest: 72 passed, 1 warning.
  - Node frontend market-data regression suite: 5 passed, 0 failed.
  - Run ID: 51599173748.
- An earlier run on head 4f02784a8f3a0687c4ac469d1a05a3438d6fa6bd also passed the same 72 Python and 5 Node tests; the later run includes the added OHLCV volume bars.
- Final PR #5 diff remains isolated to 9 files (app/web/app.js, app/web/index.html, tests, one workflow, and the focused frontend/data-contract/project/handoff documentation). PR #2 and PR #4 were not merged or modified by this hotfix.
- PR #5 is open, ready for review, base main, head 315e39872a71e0c7fc899c7113c688e031b26c6f, mergeable=true. No merge has been performed yet.
- No production deploy, Render configuration change, environment-variable change, secret change, paid resource, or trading action occurred.
- Production browser and live API payloads remain NOT VERIFIED in this session. There is no two-cycle event timestamp progression proof and no screenshot.
- Next: if PR #5 final diff and CI are accepted, merge the isolated hotfix to main (do not merge PR #2/#4). Render auto-deploy is OFF, so merging does not deploy. Stop and request explicit owner authorization before triggering the manual Render deploy. After authorization, verify actual production prices/candles and two advancing Coinbase source timestamps, then capture the unmodified screenshot in docs/evidence/.
- Mission status: IN PROGRESS; production display acceptance gates remain unmet.


### 2026-12-24 — CLDN production hotfix PR #5: final exact-head CI
- Final PR head before this record update: 7fae29bd3b31e37318f626317cd201bfd7b8b2e6.
- Exact-head GitHub Actions run 51599336706 completed successfully:
  - JavaScript syntax check passed.
  - Backend pytest: 72 passed, 1 warning.
  - Node frontend market-data regressions: 5 passed, 0 failed.
- The test suite includes: Coinbase BTC/ETH route mapping, fresh trade state, stale trade state, provider failure clearing old values, overlap prevention, missing #refresh guard, static DOM reference audit, Coinbase chart source, and OHLCV volume bar rendering.
- PR #5 final source includes Coinbase volume bars and candle finality state (forming/closed); candle bucket timestamps remain distinct from latest-trade event timestamps.
- PR #5 head at this checkpoint is 7fae29bd3b31e37318f626317cd201bfd7b8b2e6, base main, open, ready for review, mergeable. The current PR body records the test results.
- No production deploy or Render change occurred. Render auto-deploy is OFF.
- Production browser evidence, live response bodies, two-cycle exchange source timestamp advancement and screenshot remain NOT VERIFIED.
- Next: merge only this focused PR #5 after final review; do not merge PR #2/#4. Then stop and obtain explicit owner approval before manually deploying to Render. After approval, run live browser/API verification and capture the screenshot only after all acceptance criteria pass.
- Mission status: IN PROGRESS.


### 2026-12-24 — PR #5 merged; production deployment explicitly pending
- Isolated market-data hotfix PR #5 was reviewed and merged to main using squash merge.
- PR: https://github.com/subediujwal/crypto-live-data-network/pull/5
- Merge commit: 8932b84bdecae1b4fdaf5479202d2dd7f0d5e018.
- CI on the final PR head 31e31a9e7cf4a8bc1330be12b60e0baf5fd1de47 passed: JavaScript syntax check; pytest 72 passed / 1 warning; Node frontend market-data regressions 5 passed / 0 failed (Actions run 51599454541).
- Read-only Render verification after merge:
  - Service ID srv-dcme15bl550s738dak50, service crypto-live-data-network-api.
  - Connected branch main; plan Free; region Singapore.
  - autoDeploy=no and autoDeployTrigger=off.
  - Latest production deployment remains dep-dcmg71u1egvs73ecg5g0, live commit 6f2d2b91ae054a43128f37521ead7be8e4eb2aff. This predates the hotfix merge.
- No deployment was triggered. The deployed website therefore has NOT yet received the fix. No production browser screenshot, live price/candle response body, or two-cycle event timestamp progression has been verified.
- Next action is a production deployment of the merged main commit. This is explicitly gated: stop and obtain the owner's separate approval before calling the Render deploy action. After approval, verify live page startup, Coinbase BTC/ETH recent trades and Coinbase BTC-USD 1h candles, then repeat the trade poll after at least 30 seconds and confirm source_timestamp advances. Capture an unmodified screenshot under docs/evidence/ only after all acceptance criteria pass.
- Mission status: IN PROGRESS. Merged code and green CI do not equal production recovery.


### 2026-12-24 — Top-ten cryptocurrency market-cap dashboard feature (branch only)
- User requested a top-ten cryptocurrency section on the website. Interpreted “top ten” as the ten assets with the highest reported market capitalization, not a manually selected watchlist.
- Baseline inspected on main commit dce34639e8ef829f705a458d555eb18e979b2112: FastAPI dashboard, CoinGecko Demo API adapter, global catalogue route, existing Node frontend regression tests, and project instructions.
- Created feature branch `feat/top-ten-market-cap` from the inspected main commit. No production files or Render configuration were changed.
- Added `GET /api/v1/coins/top-market-cap`, backed by CoinGecko `/coins/markets` with `vs_currency=usd`, `order=market_cap_desc`, `per_page=10`, and 24h percentage change.
- Adapter normalizes rank, asset identity, USD price, market cap, 24h volume/change, provider update timestamp, service receipt timestamp, explicit aggregated status and `live_verified=false`. Successful responses are cached in-process for 60 seconds; provider errors remain unavailable rather than silently serving expired data.
- Added dashboard Top 10 section and navigation link. Rows show rank, asset, USD price, market cap, 24h change, provider timestamp, receipt timestamp and “AGGREGATED · NOT LIVE-VERIFIED” status. The browser refreshes every 60 seconds while visible.
- Added API-route, adapter sorting/cache/incomplete-payload, and frontend wiring regression tests.
- Updated README, DATA_CONTRACT, FRONTEND_AND_ANALYSIS and ROADMAP.
- Tests and CI: NOT YET VERIFIED at the time of this entry. Must run Python and Node suites and inspect the exact branch-head workflow result.
- Production: NOT DEPLOYED. Render deployment was not triggered; no live CoinGecko API response or production browser view has been verified. Existing deployment requires separate explicit approval.
- Dependency/operational note: endpoint uses the already configured free CoinGecko Demo API key. If `COINGECKO_DEMO_API_KEY` is not configured in Render, the table will show the free-key setup message. No new secret, paid service, subscription, or cost was created.
- Next: run focused/full tests and exact-head GitHub Actions; review diff for regressions; open PR if green. Stop before merge/deploy unless separately authorized. After any authorized deployment, verify the endpoint and actual rendered table, confirm ten descending ranks and timestamps, and record the result.
- Status: IMPLEMENTED ON FEATURE BRANCH; TEST/CI AND PRODUCTION VERIFICATION PENDING.


### 2026-12-24 — Top-ten feature CI verification and correction
- Pull request: https://github.com/subediujwal/crypto-live-data-network/pull/6.
- Initial Actions run 51602935561: frontend syntax passed; backend suite passed (75 passed, 1 warning); Node suite initially failed because its test harness still used the old loadPrices-to-loadGlobalCoins extraction boundary and its startup assertion expected the old loader sequence. The new top-ten wiring test itself passed in that run.
- Corrected the frontend test harness boundary to stop after `loadPrices` and before `compactUsd`, and updated the expected startup sequence to include `loadTopCoins`.
- Final exact branch-head Actions run 51603196530 on commit `9484b28165f7718e8adb59ff7e60d9b88944a4d9`: JavaScript syntax check passed; pytest 75 passed / 1 warning; Node frontend tests 6 passed / 0 failed. Workflow conclusion: success.
- This verifies automated code tests only. CoinGecko live API credentials/connectivity, the rendered production Top 10 table, and production deployment remain NOT VERIFIED.
- README clarifies that the free Demo API key must be set in `COINGECKO_DEMO_API_KEY`; no paid plan or exchange key is involved.
- PR #6 remains open. Render auto-deploy is disabled; no production deployment was triggered. Request separate explicit approval before deploying after merge.
- Status: CODE AND CI VERIFIED ON FEATURE BRANCH; PRODUCTION NOT DEPLOYED.


### 2026-12-24 — Top-ten feature merged; production deployment pending
- PR #6 merged to `main` via squash after passing CI: https://github.com/subediujwal/crypto-live-data-network/pull/6.
- Merge commit: `8bd6d3d479c988c45f7e54319631b3d55fb9bc94`.
- Exact PR-head CI run 51603375527 passed on `6ef591a2d46e979af9af4cdcbf66b81d3b9ed220`: JavaScript syntax check; pytest 75 passed / 1 warning; Node frontend tests 6 passed / 0 failed.
- Render read-only check after merge: service still tracks `main`, Free plan, `autoDeploy=no`; latest live deploy remains `dep-dcmifrf40ujc73b2if90` at pre-feature commit `dce34639e8ef829f705a458d555eb18e979b2112`. The feature is merged but NOT deployed.
- Render direct service environment-variable name listing returned an empty key list; that listing excludes variables inherited from linked environment groups, so presence of `COINGECKO_DEMO_API_KEY` through an environment group remains unverified. The Top 10 API requires the free CoinGecko Demo key; never ask the user to paste the key into chat or commit it.
- No deployment, paid resource, paid plan, new secret, or Render configuration change was made.
- Next: user should confirm the free CoinGecko key is already configured directly or through a linked environment group. Then request explicit approval before manually deploying the merged main commit. After approval, verify `/api/v1/coins/top-market-cap` and the rendered dashboard table; if the key is absent, stop and guide the user to add it securely in Render Dashboard first.
- Status: MERGED; CI VERIFIED; PRODUCTION DEPLOYMENT AND LIVE API VERIFICATION PENDING.


### 2026-12-24 — Top-ten feature deployed to Render; live data verification pending
- Owner explicitly authorized the production deployment in chat on 2026-12-24.
- Triggered Render deployment `dep-dcmin7942hec73eo12bg` for service `srv-dcme15bl550s738dak50` (`crypto-live-data-network-api`), using `clearCache=false`.
- Deployment commit: `02b635edc927cb6e57777fd6b6dfd1ae121ea95d` on `main`; Render reported status `live`, finished at `2026-12-24T14:27:22.992284Z`.
- Build logs show successful package build and installation. Render application logs show the new instance started the configured Uvicorn command; deployment reached `live`.
- Read-only service configuration still reports Free plan and auto-deploy OFF. No paid resource, plan change, environment-variable mutation, or secret exposure occurred.
- Render direct environment-variable key-name listing returned an empty list. The tool excludes linked environment-group variables, so the presence of `COINGECKO_DEMO_API_KEY` via a linked group remains unknown. Do not state the key is definitely absent.
- Production root page is reachable through web inspection, but the web inspection tool could not retrieve JSON API routes (`/api/v1/coins/top-market-cap` and `/api/v1/health`). The root-page extraction also did not expose the new Top 10 section in its extracted text, so this is not proof that the rendered table or ten live coin records are visible.
- GitHub `main` source inspection confirms `app/web/index.html` includes a `Top 10` navigation anchor to `#top-coins`, and `app/web/app.js` contains the `/api/v1/coins/top-market-cap` integration. This verifies merged source, not successful production data retrieval.
- Remaining acceptance work: verify the actual production API payload and browser-rendered Top 10 table with ten ranked assets. Check whether `COINGECKO_DEMO_API_KEY` is configured in Render service or linked environment group. If missing, owner must add the free Demo key securely in Render Dashboard; never request it in chat. Then retest endpoint and rendered table, verify rank order and timestamps, and record evidence.
- Status: DEPLOYED / RENDER REPORTS LIVE; TOP-TEN API RESPONSE AND TEN VISIBLE LIVE ROWS NOT YET VERIFIED.


### 2026-12-24 — PR #7: remove Top 10 API-key blocker and fix mobile table
- User screenshot of the deployed Top 10 section showed the expected explicit error: a CoinGecko Demo API key was required but not configured. The screenshot also showed the wide six-column table and long error text clipped on a phone-sized viewport.
- Researched public provider options and selected CoinPaprika's keyless free `GET /v1/tickers?quotes=USD` endpoint. Provider docs state no key/registration, up to 2,000 assets, 20,000 requests/month/IP, approximately five-minute free-tier refresh, and a personal-use-only limitation plus required attribution. Sources: https://coinpaprika.com/api and https://coinpaprika.com/developers/quickstart.
- Added `app/exchanges/coinpaprika.py`: validates ticker rows, sorts by USD market cap descending, returns exactly ten, converts provider epoch timestamps to UTC, records service receipt time, marks aggregated data `live_verified=false`, caches for 300 seconds, and reports explicit unavailable errors rather than expired data.
- Changed only `/api/v1/coins/top-market-cap` to CoinPaprika. Existing CoinGecko-backed global search/catalogue remains separate and still needs its Demo key. Added CoinPaprika to data-quality source inventory and updated configured source count from five to six.
- Added visible “Powered by CoinPaprika” attribution and personal-use disclosure. The free tier is not suitable for commercial redistribution; re-check terms before commercial use.
- Changed Top 10 browser refresh from 60 seconds to 300 seconds to align with provider free-tier update cadence and reduce request volume.
- Added phone layout rules: compact table fits viewport and shows rank, asset, price and market cap; 24h change and verbose data-status columns remain available on desktop to avoid unreadable six-column overflow on narrow screens.
- Added `tests/test_coinpaprika.py` for keyless operation, market-cap sorting, timestamp normalization, cache, malformed/incomplete responses and fixed ten-row limit. Updated API route and data-quality tests.
- PR #7: https://github.com/subediujwal/crypto-live-data-network/pull/7. Head at initial PR creation: `07725cb5211353da7ec5412838fbbc60af1ebe56`. GitHub Actions run 51605190739 was queued at last check; no test conclusion recorded yet.
- No paid resource, API key, secret, Render setting, or production deployment changed.
- Next: wait for exact-head CI; inspect any failures and correct. After CI passes, merge the focused PR (user has authorized website code changes/merges). Then deploy to Render (user explicitly authorized production deployment in the immediately preceding exchange) and verify `/api/v1/coins/top-market-cap` returns ten records and actual mobile screenshot shows coin names. Recheck the provider's personal-use terms for the intended site use.
- Status: IMPLEMENTED ON BRANCH; CI AND PRODUCTION DEPLOYMENT PENDING.


### 2026-12-24 — PR #7 merged and deployed: keyless Top 10 provider and mobile table
- PR #7: https://github.com/subediujwal/crypto-live-data-network/pull/7.
- Final exact-head CI run 51605545612 on `692783c668c23592f0d55019d9f71f2357137921` succeeded: JavaScript syntax check passed; backend pytest 81 passed / 1 warning; Node frontend tests 6 passed / 0 failed.
- Earlier CI runs caught and corrected: stale configured-source-count assertion (five to six) and frontend test expectation for 60-second polling (updated to five minutes). Final exact-head run passed after both corrections.
- PR #7 merged to main via squash. Merge commit: `996b23e561b59192f7574760009962985e9c6d14`.
- Render manual deployment `dep-dcmiqgdckfvc73f92pvg` for service `srv-dcme15bl550s738dak50` completed with status `live` at `2026-12-24T14:34:19.304158Z`. Build successful; new Uvicorn instance started and Render emitted “Your service is live”.
- Deployment commit is the PR #7 merge commit above. Service remains Free plan; auto-deploy remains OFF. No paid resource, API key, secret, or Render environment setting was added.
- Source contract: CoinPaprika free public tickers endpoint, no key, 2,000 asset coverage, 20,000 requests/month/IP, average five-minute updates, personal-use-only and attribution requirements. The UI adds “Powered by CoinPaprika”. Do not use the free plan for commercial redistribution; re-check terms before commercial use.
- Exact API endpoint probe could not be completed through the available web fetcher; `/api/v1/coins/top-market-cap` returned inaccessible to that tool. Production root HTML extraction returned stale-looking pre-feature content even though GitHub file at deployed commit contains Top 10 markup and CoinPaprika attribution. Treat actual production endpoint payload and rendered browser table as NOT YET VERIFIED; do not state that ten coin names are confirmed visible until a real browser/device check or a successful API response is observed.
- Next: user should fully refresh/reopen the production page and inspect Top 10. If names still do not appear, capture the current page and check Render app logs for `GET /api/v1/coins/top-market-cap` status and upstream error. Then verify ten rows, descending market cap, provider and receipt timestamps, and mobile layout. Capture a genuine screenshot only after confirming.
- Status: MERGED AND RENDER REPORTS LIVE; AUTOMATED TESTS GREEN; PRODUCTION API RESPONSE AND USER-VISIBLE TEN-ROW TABLE STILL REQUIRE END-TO-END CONFIRMATION.



### 2026-12-24 — PR #8: expand Top 10 to Top 100
- User clarified desired scope: **100 coins total**, not 110. Current task is to show the 100 highest USD market-cap assets.
- Branch: `feat/top-100-market-cap`; PR #8: https://github.com/subediujwal/crypto-live-data-network/pull/8.
- Changed `CoinPaprikaAdapter.get_top_market_cap` to accept a supported limit of 10–100 (default 100), validate finite USD prices/market caps, sort descending by reported market cap, return the requested count, and fail unavailable if fewer than 100 valid assets are supplied. Five-minute in-process cache retained.
- API `GET /api/v1/coins/top-market-cap` now requests exactly 100.
- Dashboard heading changed to “Top 100 cryptocurrencies”; displays 20 rows per page with Previous/Next controls (five pages), and retains rank, asset name/symbol, USD price, USD market cap, 24h change, provider timestamp and service receipt timestamp. Data remains aggregated and `live_verified=false`.
- Corrected old Top 10 section provider label from CoinGecko to CoinPaprika and corrected README/API contract descriptions.
- Tests updated for 100-row response, market-cap descending order, incomplete/malformed/non-finite payloads, cache and API route; frontend test asserts pagination controls and Top 100 heading.
- Initial CI run 51609531434 passed on earlier PR head `8fc160474c8dcc6f898926acab658ea9ecfd0c03`: JavaScript syntax, pytest 81 passed / 1 warning, frontend regression step passed. Subsequent documentation/wording updates advanced branch head to `421904530e63da7db4d90048ff877da65945416d`; exact latest-head CI run 51609604311 was queued at last check. Verify this run before merge.
- PR #8 is open; not merged or deployed. No paid resource, API key, secret, plan or Render configuration changed.
- Important provider restriction: CoinPaprika free API has personal-use-only terms, attribution requirement, 20,000 requests/month/IP, up to 2,000 assets, and average five-minute updates. The site is publicly accessible; assess whether the intended public display complies with personal-use terms before production deployment. Do not silently upgrade or incur costs.
- Next: verify exact latest-head CI and review PR; merge after green checks. Production deployment requires separate explicit approval under existing deployment gate. After any deployment, verify 100 API records, descending market cap, five pages and mobile layout before claiming completion.
- Status: IMPLEMENTED ON BRANCH; EARLIER CI GREEN; FINAL HEAD CI PENDING; NOT MERGED/NOT DEPLOYED.



### 2026-12-24 — PR #8 merged; Top 100 production deployment pending approval
- PR #8 https://github.com/subediujwal/crypto-live-data-network/pull/8 merged by squash to main as `ae6e691cbdb6510162e42a3c659eb7d2d8a1ed43`.
- CI run 51609614816 passed on code/test head `69d1a72e4f18b5b3113af3b19b5eda8a943ae9fc`: JavaScript syntax passed; pytest 81 passed / 1 warning; frontend regression suite passed including the Top 100 pagination test. The final two commits after this tested head were documentation-only updates; merge used expected latest PR head `a80a7885e9188eecb201db2688295ba3d6078c24`.
- Top 100 code, tests and docs are now on main. This does NOT mean the production service has been updated.
- Render production deployment has NOT been triggered for PR #8. Existing Render deployment approval gate remains in effect; user has not explicitly approved this deployment in this Top 100 task. Do not deploy until the user explicitly authorizes it.
- No paid resource, API key, secret, plan or Render configuration changed.
- Provider personal-use-only restriction remains a concern for a publicly accessible website; confirm use complies with CoinPaprika terms before production release.
- Next: request explicit authorization to deploy PR #8. After approval, deploy and verify `/api/v1/coins/top-market-cap` returns 100 rows, five pages render 20 each, ranks descend by market cap, and mobile layout works.
- Status: IMPLEMENTED, TESTED, MERGED TO MAIN; NOT DEPLOYED; PRODUCTION NOT VERIFIED.


## 2026-12-24 — ChatGPT-readable market snapshot bridge (implementation in PR; deployment pending)

- User clarified that Crypto Live Data Network was built so ChatGPT can directly consume the project's own live market data rather than asking the user to copy values or send screenshots.
- Source audit found an existing canonical AI endpoint: `GET /api/v1/research/summary/{symbol}?interval=15m&limit=100`. It already combines a Binance recent trade, source-aware candle window, deterministic indicators, event/receipt timestamps, and explicit freshness/verification states.
- A direct browser-reader test against the production JSON URL returned an internal access error in the available web retrieval client. Therefore no production payload was obtained and no current prices or indicators were verified during this audit.
- Proposed compatibility layer: `GET /assistant/market/{symbol}?interval=15m&limit=100`, returning the same snapshot as uncached HTML with a visible JSON `pre` block and embedded `application/json`. It adds no provider, API key, paid resource, or trading capability.
- Added a regression test for readable payload and no-store cache headers.
- Status at this record: code prepared on feature branch; CI, merge, Render deployment, and real external retrieval are still pending. Do not describe the connection as working until the deployed route is successfully read by the actual client.
- Safety: analysis only; no orders, exchange secrets, paid services, or subscriptions.

### 2026-12-24 — Claude engineering audit, Steps 1–5 (no application code changed)

Labels: VERIFIED / NOT VERIFIED / BLOCKED / DEGRADED / NOT STARTED.
Evidence tags: [RUN] = reproduced by execution with fake provider data; [CODE] = read from source, not executed.

#### Actions
1. Listed the GitHub repositories available to the session, attached `crypto-live-data-network` read-only, shallow-cloned `main`.
2. Read `CLAUDE.md`, this record, `README.md`, `docs/*`, all adapters, `main.py`, indicators, dashboard JS/HTML, CI workflow; inspected tests (some by name only).
3. Ran tests locally; read GitHub Actions history and logs; compared the two other branches.
4. Reproduced suspected defects with throwaway scripts outside the repository (not committed).
5. Tried to fetch the production health and OpenAPI URLs; both refused by the session's web allowlist.
6. Checked Render and CoinGecko free-tier documentation.
No commit, push, deploy, configuration change or spending.

#### Step 1 — Baseline: VERIFIED (repository), NOT VERIFIED (production commit)
- `main` at `5001e540dc75c39d4a9b5f488d0fc1f262c4ecac` (2026-12-24 17:28:05 +05:45); tree clean before this entry.
- CI run 51577805605 on that commit: **72 passed, 1 warning**; workflow also runs `node --check app/web/app.js`.
- Earlier run 51576456369 (`fe3ce3b`) failed: 1 failed (`assert 5 == 3`, source count), 71 passed. Fixed by `6f2d2b9` or earlier in that range.
- Local (Python 3.13.18; CI uses 3.12): full `python3 -m pytest -q` BLOCKED, 3 collection errors, `fastapi` not installed and package installs disabled. Excluding `test_api_contract.py`, `test_app_features.py`, `test_health.py`: **46 passed**. `node --check`: exit 0.
- Other branches, both diverged from `main`, not reviewed line by line: `fix/binance-cooldown-dashboard-resilience` (4 ahead, 40 behind); `verify/full-project-build` (1 ahead, 114 behind).
- Secret check: a narrow pattern search of tracked files found no hard-coded key. Not a full secret scan; history not scanned.

#### Step 2 — API contracts: DEGRADED
- A1 (High) [CODE] No route declares a response model (all return `-> dict`), so OpenAPI has no field-level success or error schema. Confirms the earlier review note for current source. Generated OpenAPI not inspected.
- A2 (Medium) [CODE] Error shapes differ: string `detail` (422 from adapters, 404), object `detail` (upstream), FastAPI validation list. `schema_version` exists only on some routes.
- A3 (Medium) [CODE] Inconsistent names: `price`/`last_price`; `price_change_percent`/`price_change_pct`/`change_24h_pct`.
- A4 (Medium) [RUN] `/coins` `catalogue_received_at` is the request time even when the catalogue is cached (up to 24 h). False provenance.
- A5 (Low) [CODE] Versions disagree: `pyproject.toml` 0.2.0, app 0.5.0.
- Test gap: no contract tests for response schemas or provider timeout/read failure.

#### Step 3 — Providers and freshness: DEGRADED
- P1 (High) [CODE] Indicators include the still-forming candle (`is_closed` is ignored), so RSI, MACD, breakout, momentum and volume-based values change within a period.
- P2 (High) [RUN at function level; route effect from CODE] Analysis needs 34 candles though its guard says 30; fewer, or zero total volume, raises `ValueError`. Routes map this to 422, and in multi-timeframe one short timeframe (e.g. 1d for a new listing) discards the successful ones.
- P3 (High) [RUN] Unhandled provider failures: connection reset / incomplete read during `read()` (Binance, Coinbase, Bybit reproduced; same pattern in Kraken, CoinGecko [CODE]); null Binance trade count (`TypeError`); huge timestamps (Binance `OSError`, CoinGecko `OverflowError`); malformed Bybit result (`AttributeError`). Expected route result is an unstructured 500.
- P4 (Medium) [RUN] Invalid data accepted: Binance candle with high < low; CoinGecko negative price; Kraken zero price/bid/ask; Kraken zero open reported as 0% change (invented value).
- P5 (Medium) [RUN] Year-old candles return `timestamped_candles` with no staleness indication (`live_verified` stays false).
- P6 (Medium) [CODE] Only Binance has a rate-limit cooldown. No caching for exchange calls and no inbound rate limit, so any visitor can consume upstream quota.
- P7 (Low) [CODE] `close_time` differs: Binance ends 1 ms before the next bucket; Coinbase equals the next bucket start. No candle gap detection.
- P8 (Low, NOT VERIFIED) Bybit `inverse` volume/turnover units may be mislabelled as base/quote; check Bybit docs.
- Working as intended [CODE]: recent-trade endpoints use exchange event time (30 s default, 5 s future tolerance); venues are not blended.

#### Step 4 — Dashboard: DEGRADED (code reading; not run in a browser)
- D1 (High) [CODE] During a Retry-After cooldown `loadPrices` returns without updating cards, so an old price keeps its `verified_recent_trade` label (cooldown can be up to 24 h). Cards show no timestamp or age.
- D2 (High) [RUN, `fmt` function] Missing CoinGecko price renders as `$0.00`; missing change as `0.00%`.
- D3 (High) [CODE] Changing timeframe reloads the chart but not the indicators. Indicator panel shows no symbol, timeframe, venue or time; heading stays `BTCUSDT`.
- D4 (Medium) [CODE] Every `resize` event refetches candles (mobile address-bar movement can fire it); no request sequencing, so an older response can overwrite a newer one.
- D5 (Medium) [CODE] Static claims not backed by checks: "MONITORING" live dot, "4 venues", "Search all listed coins".
- D6 (Low) Responsive CSS breakpoint exists (760px); layout and navigation NOT VERIFIED.

#### Step 5 — Reliability and free tier
- Cause of the reported Binance 503s: NOT VERIFIED (no logs, no production access). In code, a Binance-route 503 arises from upstream 418/429 or the resulting cooldown (multi-timeframe also returns 503 when all timeframes fail). Hypothesis only: Render shared egress IP plus uncached calls.
- [CODE] Binance calls are serialized behind one lock held during the HTTP request (5 s timeout), so slow upstream calls queue. Cooldown is in memory and lost on restart/spin-down. A dashboard load makes 5 Binance calls; then 4 every 30 s while visible.
- Render free web service (docs, stored copy 2026-12-24; https://render.com/docs/free): spins down after 15 idle minutes, about 1 minute to wake, ephemeral disk, 750 instance hours per workspace per month. Bandwidth or build overage can be **billed** if a payment method is on file. Owner should check this.
- CoinGecko Demo: 100 calls/min (docs, stored copy 2026-10-28; https://docs.coingecko.com/docs/common-errors-rate-limit). Monthly credits NOT VERIFIED.
- Production health, deployed commit, live feeds, `COINGECKO_DEMO_API_KEY` presence, Render settings: BLOCKED / NOT VERIFIED.

#### Documentation drift
- README says additional exchanges are not implemented and omits Bybit, Kraken and `/coins`.
- `FRONTEND_AND_ANALYSIS.md` says overview cards show Binance and Coinbase; code shows Binance only.
- `DATA_CONTRACT.md` says responses do not claim live verification, but recent-trade endpoints can.

#### Decisions (at 17:34, before push approval)
- No fixes made: the record requires Steps 2–5 before proposing changes.
- Nothing pushed: a push to `main` might trigger a Render auto-deploy (setting NOT VERIFIED).

#### Proposed Step 6 (NOT STARTED), one small PR each, tests first
1. D2, D1, D3: stop showing zero, stale-as-verified and mismatched indicators.
2. P1, P2: closed candles only; report insufficient data per timeframe.
3. P3, P4: structured 502 for all provider failures; validate values.
4. A1, A2: versioned response and error models (additive, keep existing field names).
5. P6, D4: short labelled caching, shared cooldowns, debounce resize.
6. A4, A5, documentation drift.

Step 7: PARTIAL (record updated; no code to verify).

### 2026-12-24 (evening) — Recheck on current main, five defects, plan (documentation only)

The owner approved pushing these findings to a separate branch, with no application code changes and no deployment. The audit above was made at `5001e54`. `main` has since advanced to `9a933586c35595b45bf85e9b31c9c066e9e916c8` (Top 100, CoinPaprika, `/assistant/market/{symbol}`). This entry rechecks on that commit. New code was NOT fully audited; other findings above (A1–A5, P2, P4–P8, D4–D6, drift) need rechecking except where listed here.

#### Tests
| Commit | Where | Result |
|---|---|---|
| `5001e54` | CI run 51577805605, Python 3.12 | 72 passed, 1 warning |
| `5001e54` | Local, Python 3.13.18 | 46 passed, 3 files not collected |
| `9a93358` | CI run 51612037821 | 82 backend passed, 1 warning (run succeeded, including the frontend test step) |
| `9a93358` | Local | 52 backend passed with 3 files excluded; 6/6 Node frontend tests passed |

Local totals are lower because `fastapi` is not installed and package installs are disabled in the audit session. `test_api_contract.py`, `test_app_features.py` and `test_health.py` import FastAPI and fail at collection. This is an environment limit, not a test failure.

#### Five defects, each reproduced by execution on `9a93358`
Method: the real `app.js` run in Node with a stub DOM and fake responses; Python modules run with fake provider payloads. No browser or live provider was used.

| # | Defect | Evidence | Proposed fix | Proposed regression test |
|---|---|---|---|---|
| 1 | Old price keeps LIVE-VERIFIED during cooldown | ETH returns 503 with Retry-After 3600: BTC card stays `LIVE-VERIFIED · event age 1s`; the next refresh makes 0 requests and changes nothing | Cool down per asset, or expire labels on a timer from event time; downgrade cards to STALE | Node: advance the clock past 30 s during cooldown; assert no card says LIVE-VERIFIED |
| 2 | Missing 24h change shows `0.00%` | Catalogue row with `change_24h_pct: null` renders `0.00%` (`Number(null)` is 0). The earlier `$0.00` price case is fixed on this commit | One formatter returning `—` for null, undefined or empty | Node: null price, cap and change render `—` in every table |
| 3 | Indicators stay after timeframe change | Interval `1h`→`1d` requests only candles; indicator HTML is byte-identical | Reload or clear analysis on symbol/interval change; label it with venue, symbol, timeframe, time; drop out-of-order responses | Node: change interval; assert new analysis request and matching label; resolve responses out of order |
| 4 | Indicators include the unfinished candle | Last candle `is_closed: false`; latest_close 104.0 (closed only: 101.0); RSI 57.53 (closed only: 50.17) | Analyze closed candles only; report the last closed candle time | pytest: a forming candle must not change any indicator |
| 5 | Provider failures escape error handling | `ConnectionResetError`, `IncompleteRead` (Coinbase, Bybit); `TypeError` (Binance null trade count); `OSError` (huge time); `AttributeError` (Bybit); `OverflowError` (CoinGecko). Route-level 500 is inferred, not executed | Convert to each adapter's data error; validate types and ranges | pytest per adapter and exception; route test asserts structured 502 (503 for CoinGecko) |

#### Prioritized implementation plan (NOT STARTED; one PR each, tests first)
1. **P0 Honest display:** defects 1, 2, 3.
2. **P0 Correct analysis:** defect 4; also P2 (34-candle minimum, per-timeframe insufficient-data state).
3. **P1 Failure handling:** defect 5; then reject invalid values (P4).
4. **P1 Data-use terms:** owner confirms CoinPaprika personal-use and attribution terms fit a public site (handoff note).
5. **P2 Contracts:** additive response/error models (A1–A3), `/assistant/market` included; fix A4.
6. **P2 Load and limits:** caching, cooldowns, resize debounce (P6, D4).
7. **P3 Visual redesign and documentation**, after the fixes above.

Each PR: CI green on the exact head; record updated; no deployment without explicit owner approval.

#### Status
- Application code changed by this session: none. Deployment: none. Cost: none.
- Production: NOT VERIFIED. The handoff file says Render auto-deploy is OFF; not independently checked.
