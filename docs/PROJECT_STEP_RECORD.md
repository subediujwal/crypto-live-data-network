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


## 2026-12-24 — Top 1,000 provider migration to CoinLore
- Replaced the CoinMarketCap key-gated source with CoinLore's no-key v2 paginated ticker API after the owner asked for independent source selection.
- Source documentation states free commercial and personal use with attribution, no account/key, no monthly quota, ~1 request/second fair-use guidance and data refresh every few minutes. Official docs: https://www.coinlore.com/cryptocurrency-data-api ; OpenAPI: https://api.coinlore.net/api/v2/openapi/openapi.json.
- Adapter fetches ten 100-row pages sequentially, validates rank sequence and descending market cap, preserves each page's provider sync timestamp and server receipt timestamp, and caches five minutes. Dashboard polls five minutes and links visible CoinLore attribution.
- Existing Top 100 path unchanged; Top 1,000 stays aggregated and explicitly not live-verified.
- Automated tests added for pagination, completeness, sorting, cache and unavailable/malformed states. CI and live endpoint verification pending at this checkpoint.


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


## 2026-12-24 — Market-first interface redesign

- Branch: `feat/coinmarketcap-inspired-interface`.
- Reworked `app/web/index.html` navigation and section order so the dashboard opens with the market overview and Top 1,000 market directory; retained the Top 100, charts, exchange comparison, searchable catalogue, analysis workspace, and data-integrity section.
- Replaced `app/web/styles.css` with a responsive light market-dashboard design: compact sticky navigation, blue accent, clean metric cards, legible ranking tables, responsive controls, and horizontal table scrolling on mobile.
- Updated `app/web/app.js` canvas chart colors to remain legible on the light background.
- Preserved existing element IDs, endpoint calls, pagination, search, refresh cadence, provider attribution, source/receipt timestamps, and explicit aggregated/not-live-verified states. No backend or data-contract changes were made.
- Validation status at record time: repository source changes committed to the feature branch; automated CI and rendered browser checks are pending. Production deployment not performed.
- Next: run frontend regression and backend tests, review the complete diff, open a pull request, inspect CI, then request/perform production deployment only after approval.


### Interface validation follow-up — 2026-12-24

- First CI attempt correctly exposed two stale layout assertions: one expected charts before overview, and one expected the previous Top 1,000 heading. Updated the regression to assert the new market-first order and retained the established Top 1,000 heading.
- Final GitHub Actions run `51616324748` on commit `a511e3ca2cdfc980bc3ff25a44c976d09928586e` completed successfully: frontend JavaScript syntax check passed; backend tests passed (88 passed); frontend market-data regression tests passed (7 passed).
- HTML structural review confirmed all existing required dashboard element IDs remain present exactly once and the intended section order is overview → Top 1,000 → Top 100 → chart → exchange comparison → catalogue → analysis.
- Production deployment remains NOT PERFORMED. Render auto-deploy is disabled; this branch is ready for merge, but the live dashboard will remain unchanged until a production deployment is explicitly authorized and completed.


### Merge confirmation — 2026-12-24

- Pull request #12 was squash-merged into `main`: https://github.com/subediujwal/crypto-live-data-network/pull/12
- Squash merge commit: `7bd777d5ee11b1be4bb35969d806b09aeac97637`.
- The merged head passed GitHub Actions run `51616466072` (JavaScript syntax, 88 backend tests, 7 frontend regression tests).
- Production deployment was NOT performed. Render auto-deploy remains disabled; the redesign is merged in GitHub but is not yet confirmed on the live website.


## 2026-12-24 — Market-first interface production deployment

- User explicitly approved deploying the merged interface.
- Render service `crypto-live-data-network-api` (`srv-dcme15bl550s738dak50`), workspace `tea-dcmdt4e1egvs73e5mtig`, Free plan, Singapore region, auto-deploy still disabled.
- Triggered manual deploy `dep-dcmjpgbrjlhs73c4muv0` for `main` commit `2f2f5f8e3b78e006e44d1c0bae6c6f8842a1ae40`; status reached `live` at `2026-12-24T15:40:25Z`. Build succeeded, application startup completed, `/api/v1/health` returned HTTP 200, and homepage `/` returned HTTP 200.
- Render request logs confirmed Top 100 endpoint `/api/v1/coins/top-market-cap` returned 200, Top 1,000 endpoint `/api/v1/coins/top-market-cap-1000` returned 200, and static stylesheet/script were requested.
- Known limitation found during verification: `/api/v1/coins?page=1&limit=50` returned HTTP 503. Route is the separate CoinGecko Demo catalogue and requires `COINGECKO_DEMO_API_KEY`. Render's service-level environment variable name listing returned no keys; values were not read. No API key was added and no paid plan/service was created. This does not block the CoinLore Top 1,000 directory. Investigate replacing the separate all-assets catalogue with a keyless source (or reuse Top 1,000) rather than requiring a key.
- Browser visual/mobile inspection remains incomplete because external page retrieval could not read the Render-hosted page in this environment. User should hard-refresh the page and visually review; treat the successful homepage/API requests as deployment verification, not proof of every UI element's rendering.
- No production settings, auto-deploy configuration, secrets, or billing were changed.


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

## 2026-12-24 — Hourly background research dashboard (implementation in progress)

- User requested a research interface at the top of the website with background research and a research date shown every hour. User confirmed automatic scheduled research.
- Feature branch: `feat/hourly-background-research-dashboard`.
- Reused the existing provenance-rich `/api/v1/research/summary/{symbol}` endpoint; no second indicator engine or new exchange data adapter.
- Added a dependency-free GitHub Actions publisher targeted at minute 17 of every UTC hour. It requests 100 Binance Spot 1-hour candles for BTCUSDT, ETHUSDT, BNBUSDT, XRPUSDT and SOLUSDT sequentially, publishes `docs/research/latest.json` and a 24-run `docs/research/history.json`, and preserves partial/unavailable outcomes.
- Added a dashboard section immediately after the hero with last report date/time, estimated next run, five market cards, source/freshness labels, partial failure status and recent run history. The browser refreshes the published static report every five minutes; it does not create new market-data requests.
- No Render database, paid worker, subscription, API key, exchange credential, or trading/order functionality added. GitHub Actions scheduled runs are best-effort; Render Free may sleep. Exact hourly completion is not guaranteed and the UI communicates overdue/stale reports.
- Automated tests and exact-head CI still pending. No PR merged and no production deployment performed. Render auto-deploy remains disabled; obtain explicit deployment approval after review and CI.

### Publication architecture blocker discovered — 2026-12-24

- Repository metadata confirms `subediujwal/crypto-live-data-network` is PRIVATE. The proposed frontend fetches `docs/research/latest.json` and `history.json` from raw.githubusercontent.com, which anonymous public website visitors cannot read from a private repository.
- Therefore PR #14 is draft-only and must NOT be merged or deployed as currently implemented. The hourly collector/publisher code can generate reports, but its private-repository output is not a usable public website data source.
- Safe paths to evaluate with the owner: (1) separate public data-only report repository plus a narrowly scoped GitHub Actions write credential supplied/configured by the owner; or (2) browser-side hourly refresh while the dashboard is open, which is not server-side background scheduling and has no shared durable history.
- Do not change repository visibility, create credentials, expose a token in frontend code, add unauthenticated public write endpoints, or change Render deployment settings without explicit owner decision. No secret or visibility setting has been changed.


## 2026-12-24 — Hourly research dashboard publication hardening

- Confirmed the source repository is private; direct public raw GitHub URLs in the initial dashboard implementation could not be read by website visitors.
- Replaced those frontend URLs with same-origin backend routes `/api/v1/research/hourly/latest` and `/api/v1/research/hourly/history`.
- Added a strict allowlist proxy in `app/main.py` that retrieves only the two report JSON files using `GITHUB_RESEARCH_READ_TOKEN`, a server-side fine-grained GitHub credential. It has no arbitrary path access or write capability; the token is never sent to the browser.
- Added backend tests for missing token behavior, allowlist enforcement, successful proxy response, and credential non-disclosure. Updated frontend regression assertions and README/handoff documentation.
- Owner setup still required before the proxy can serve reports: configure a fine-grained token restricted to this repository with Contents: read only as Render environment variable `GITHUB_RESEARCH_READ_TOKEN`. Never paste the token into chat or commit it.
- CI for the newest branch head is queued. No merge, secret configuration, or production deployment has occurred. Render auto-deploy remains disabled. After token setup, manually dispatch the hourly workflow to seed the first report, verify API output and dashboard behavior, then seek explicit deployment approval.


## Mobile-app-style resource home and universal search (2026-12-24)
- Added a resource-launcher home screen as the first page view, with direct links into the existing full feature sections: hourly research, overview, Top 1,000, Top 100, global coin search, charts, exchange comparison, technical analysis, API docs, and data-quality principles.
- Added a top-level universal search. It searches resource names/descriptions and the currently loaded Top 1,000 assets; Enter forwards the query to the global coin catalogue. The catalogue retains its existing provider requirements and error states.
- Added mobile bottom navigation for Home, Markets, Research and Charts, plus responsive card layout and safe-area padding.
- Existing API endpoints, market-data adapters, provider labels, source/receipt timestamps, and freshness semantics are unchanged. No new data source or credential is introduced.
- Implementation is on branch feat/mobile-app-home-navigation; tests, PR review, merge and production deployment remain pending. Production deployment has not been triggered.

- First CI run on PR #15: JavaScript syntax passed; backend suite reported 1 failure / 93 passed because the existing test expected the previous `href="#chart">Charts</a>` desktop navigation link. The new design intentionally replaces it with a mobile bottom-nav button; updated the regression assertion to verify the new chart navigation and home/search elements. Re-running CI.


## 2026-12-24 — Top Gainers and Top Losers dashboard
- Added separate mobile-friendly Top Gainers and Top Losers resource cards and views.
- Both lists derive from the existing CoinLore Top 1,000 snapshot, sort finite `change_24h_pct` values descending (gainers) or ascending (losers), and show the 20 largest movers in each direction.
- Rows retain reported market-cap rank, asset logo/name/ticker, USD price, percentage change, provider timestamp and service receipt timestamp. They are explicitly labelled aggregated and not live-verified; no exchange-native trade data is implied.
- No new endpoint, provider, credential, paid service, or trading function was added. The lists refresh whenever the existing Top 1,000 snapshot refreshes (five-minute dashboard cadence).
- Feature branch: `feat/top-gainers-losers-dashboard`. CI, review, PR and merge remain pending. Production deployment remains separately approval-gated; Render auto-deploy is disabled.


## 2026-12-24 — Homepage three-dot menu and BUY/SELL research panel
- Removed the large resource-card grid from the homepage and moved all resource shortcuts into a left-side three-dot slide-out menu. The shared resource index drives both menu and search results.
- Added a default BTCUSDT homepage research panel with a pair input and refresh action. It consumes the existing `/api/v1/analysis/multi-timeframe/{symbol}` endpoint (Binance Spot 1h, 4h and 1d completed-candle analysis).
- Strict directional rule: BUY RESEARCH requires all three timeframes bullish, MACD above signal, and RSI 50–70; SELL RESEARCH requires all three bearish, MACD below signal, and RSI 30–50. Any incomplete timeframe/indicator yields NO QUALIFIED SIGNAL; complete but non-aligned data yields HOLD.
- Panel shows generated/receipt context and explicitly states candles are historical, not live-verified. No trade execution, paid data, new credentials, or new provider calls were added.
- Changes are on `feat/top-gainers-losers-dashboard`; exact-head CI and review still required. No production deployment triggered.


- Follow-up correction after merge: removed a redundant closing wrapper in the homepage signal panel and added a regression assertion. This is a markup-only correction; it does not change signal logic or data sources.


- Signal integrity follow-up: null, undefined and empty indicator values are now rejected before numeric conversion, preventing JavaScript's `Number(null) === 0` behavior from treating missing inputs as valid. The panel returns NO QUALIFIED SIGNAL for incomplete indicators.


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


## 2026-12-24 — Top 10,000 cold-start responsiveness
- Identified that a cold Top 10,000 fetch needs 100 sequential CoinLore pages and roughly 99 seconds of pacing, too long for a dashboard request to wait synchronously.
- Added process-local background refresh state and page progress to CoinLoreAdapter; the refresh runs in a daemon thread and exposes idle, refreshing, ready, or failed status.
- Added GET /api/v1/coins/top-market-cap-10000/status to start/check refresh and return the full snapshot only when all 10,000 assets pass validation; added POST /api/v1/coins/top-market-cap-10000/refresh for explicit retry after failure.
- Updated the dashboard to poll status every three seconds while refreshing, show page progress, display no partial/stale rankings, and offer retry after failure. The existing synchronous snapshot endpoint and legacy alias remain available for API compatibility.
- Added adapter and API tests for background refresh progress/completion and explicit retry; updated frontend regression to require the asynchronous status flow.
- Background state/cache remain process-local; Render restarts/sleep can interrupt a refresh and require a full rebuild. No persistent store, paid service, secret, or production deployment was introduced.
- Exact-head CI is required before merge. Production deployment remains explicitly approval-gated.


- Follow-up hardening: refresh-status polling uses `Cache-Control`-independent client `cache: no-store`; expired Top 10,000 data is cleared from the directory and movers while a new snapshot is being built, so old movers are not presented as current. Cache age is measured after acquiring the snapshot lock to avoid negative ages when a synchronous compatibility request waits behind the background refresh. README/API docs now describe the 10,000-row directory and async endpoints.


- Cache-expiry regression found during final review: adapter state could remain `ready` after its 300-second cache expired, preventing a new background refresh from starting. Expired cache plus prior `ready` state now resolves to `idle`, and a regression test verifies refresh restarts after expiry.


## 2026-12-24 — Top 10,000 deployment and ranked coin research profiles
- PR #21 was merged to main as squash commit b388ea9cfafe86b8f79762d4fe99e510f44b7fcc after exact-head GitHub Actions success.
- Render service crypto-live-data-network-api deployed that commit. Deploy dep-dcmku061egvs73eq6c10 reached status live; Render logs confirmed successful build, service-live event, homepage HTTP 200 and health HTTP 200. The service remains on its existing Free plan with auto-deploy off.
- A direct external HTTP probe from the current execution container was blocked by DNS/network restrictions, so the complete 10,000-row runtime response has not been independently read back from this session. The website starts the background refresh when loaded and reports progress until all 100 provider pages pass validation.
- Started feature branch feat/top-10000-coin-research-profiles. Added CoinLore detail retrieval for nine sections per asset: ticker quote, project info, top markets, liquidity, social statistics, daily OHLCV, technical indicators, performance and forecast. Responses preserve raw provider data, per-section source timestamp if supplied, service receipt time, cache status and explicit availability.
- All CoinLore adapter requests now share a serialized ~1 request/second request gate; research sections have per-field in-process TTLs and HTTP 429 stops subsequent calls while preserving Retry-After. Profile pages are on-demand rather than bulk-prefetched, to avoid a 90,000-call crawl and respect provider fair use.
- Added /api/v1/coin-research/{coin_id}, shareable /asset/{coin_id}?rank={rank} pages, clickable Top 10,000 directory entries, previous/next rank navigation and full raw-response panels. Added adapter, API and frontend regression tests; exact-head CI still required before merge/deploy.

- Research scope expanded after reviewing the full CoinLore API reference: added the 24-hour intraday history endpoint and multi-period 1y sparklines endpoint. Profiles now request eleven sections in total; UI coverage count, README and data contract were updated. Both use the shared request gate and per-section cache.

- Final provider-throttling hardening: preserve source `updated_at`/`generated_at` when `meta.synced_at` is absent; stop a profile fetch after HTTP 429 or 503; enforce numeric or HTTP-date Retry-After as a shared process-local cooldown for later CoinLore requests; display the retry hint on the profile. Regression test verifies a 5-second cooldown.
- Added a homepage shortcut directly to the Top 10,000 directory so the new directory is discoverable immediately on landing; research profiles are opened from ranked asset links.

- The CoinLore request gate honors both numeric Retry-After seconds and HTTP-date Retry-After values; tests cover the HTTP-date cooldown. Research array sections render a readable first-page preview (24 rows, up to 10 columns) while preserving the complete raw provider response for inspection. Quote overview now includes circulating/total/max supply and 1h/24h/7d percentage changes when supplied.

- Readability refinement: array-valued source sections now render a compact scrollable table (up to 24 rows and 10 columns) while retaining every provider row in the expandable raw response. The quote overview now includes total/maximum supply and 1h/7d change where supplied. CSS table colors use existing theme tokens.

- Rank provenance correction: profile overview now shows validated Top 10,000 directory position separately from the raw CoinLore provider-reported rank. If CoinLore's rank field is null, the provider rank remains unavailable; the derived directory rank is not substituted into that source field.

- Rank provenance correction: profile overview now shows validated Top 10,000 directory position separately from the raw CoinLore provider-reported rank. If CoinLore's rank field is null, the provider rank remains unavailable; the derived directory rank is not substituted into that source field.


## Coin profile navigation and candlestick chart
- Selecting a coin from the Top 10,000 directory or global coin search opens its shareable `/asset/{coin_id}` profile in a separate browser tab, preserving the directory/search tab.
- Each profile includes a responsive daily candlestick chart drawn from the same on-demand CoinLore `/coin/ohlcv/` response already requested for research. The chart offers 30/90/180/365-day views and only plots validated provider OHLCV rows; it retains source timestamp and service receipt provenance and explicitly labels the feed as aggregated USD daily candles, not exchange-specific live trades.
- CoinLore documents daily OHLCV as open/high/low/close/volume in USD, up to 365 days, newest first, with daily completed UTC days. Intraday series are separate data and must not be conflated with this daily candlestick chart.

- Candlestick axis and latest-price labels use significant-digit formatting rather than a fixed decimal-place cap, so very low-priced assets do not misleadingly round to zero.


## 2026-12-24 — Ranked coin research profiles merged and deployed
- PR #22 merged to main as commit 2c1e6e081a18ae898649549959c6e58fded29bca. Exact-head GitHub Actions push run 51632196296 passed frontend JavaScript syntax, all backend tests and frontend market-data regressions.
- Render deploy dep-dcml617lot8c73a635ug deployed commit 2c1e6e081a18ae898649549959c6e58fded29bca and reached status live. Build succeeded; Uvicorn startup completed; Render logs confirmed GET / HTTP 200 and GET /api/v1/health HTTP 200. Existing Free service, one instance, no paid resources, no subscription or secret changes.
- The live homepage now has a direct Top 10,000 directory shortcut. Directory rows, mover rows and global-search selections open ranked coin profiles in new tabs. Profiles have previous/next rank navigation from #1 to #10,000, 11 CoinLore REST sections, complete raw provider payloads, readable arrays and a daily OHLCV candlestick chart with 30/90/180/365-day ranges.
- Profile requests are on demand (not bulk-prefetched) and all CoinLore calls share process-local ~1 request/second pacing, per-section caches and Retry-After handling. Source fields can be absent; unavailable sections remain explicit. CoinLore aggregated values remain non-exchange-specific and not live-verified.
- Deployment is confirmed, but a full 10,000-row CoinLore runtime snapshot and a real per-coin profile response have not yet been independently read back from this execution environment: outbound probes to the Render JSON API were blocked. On browser load the dashboard starts the background 100-page directory refresh and shows progress until the validated 10,000-row snapshot is ready.


## 2026-12-24 — Coin research profiles deployed
- PR #22 merged to main as commit `2c1e6e081a18ae898649549959c6e58fded29bca`.
- Exact code validation run `51632257656` completed successfully: Python backend tests, frontend JavaScript syntax, and frontend market-data/profile regressions all passed. The final changes after that tested commit were documentation-only.
- Render deploy `dep-dcml617lot8c73a635ug` deployed the merge commit and reached `live` at `2026-12-24T17:15:23Z`. Build logs show successful package build, application startup complete, `/api/v1/health` HTTP 200 and homepage `/` HTTP 200. Service remains on existing Free plan, auto-deploy off; no paid resources or secrets changed.
- Public Render JSON endpoint readback was blocked from this execution environment, so do not claim a full 10,000-row snapshot or a real coin profile payload has been independently validated here. After deployment restart, the Top 10,000 directory cache is cold; the website starts its 100-page background refresh on first visit and reports progress until the full snapshot passes validation.
- Profiles are available on demand for numeric IDs in the ranked Top 10,000 directory, with 11 CoinLore sections and rank navigation #1–#10,000. This is not a bulk preload of 10,000 profiles. Provider omissions and rate limits are displayed as unavailable/partial; aggregated values are not exchange-specific live trades.

- Follow-up PR #24 merged as `cb1cf9f0a20e2d4e43ea100b202f4e47a44bff4e`: coin profile cards now flatten nested project/contract metadata into readable fields and render valid provider HTTP(S) URLs as safe external links; full raw JSON remains available. The exact-head GitHub Actions push and pull-request checks passed before merge.


## 2026-12-24 — Production deployment of Top 10,000 coin research profiles
- PR #22 merged as `2c1e6e081a18ae898649549959c6e58fded29bca`; PR #24 merged as `cb1cf9f0a20e2d4e43ea100b202f4e47a44bff4e`. Both exact-head CI runs passed before merge.
- Main deployed commit: `c7077052916257e73801b67a19df09965153322c`.
- Render service `crypto-live-data-network-api` deployment `dep-dcml6utckfvc73fgio3g` reached `live`. Build logs show successful build, application startup completed, Render announced service live, and homepage `GET /` returned HTTP 200. The health-check endpoint continued returning HTTP 200 during rollout. Render service remains Free, Singapore, auto-deploy disabled; no paid resources were created.
- Profiles for every ranked Top 10,000 directory asset are on-demand. Selecting a coin opens `/asset/{coin_id}` in a new tab from the directory and global search. The page displays eleven CoinLore research sections and a daily OHLCV candlestick chart with 30/90/180/365-day range controls; nested project/contract fields and safe provider links are readable, with complete raw JSON retained.
- Important verification boundary: this execution session could not directly fetch the external Render JSON endpoints, so the complete live 10,000-row CoinLore refresh and per-coin profile payloads have not been independently read back here. The deployed code validates 100 pages of 100 assets before showing the directory; a cold refresh is approximately 99 seconds at the provider's recommended pacing. Profile sections load on demand and may be absent for some assets.
- CoinLore values are aggregated, not exchange-specific live trades. Daily OHLCV is historical completed UTC-day data (up to 365 days), not a live candle feed. Render process-local caches clear after restarts/sleep; no persistent paid database was added.


## 2026-12-24 — CoinLore MCP research enrichment
- Researched CoinLore's separate free, read-only MCP server and current Streamable HTTP transport. The documented `research_coin` tool adds support/resistance, volatility, 90-day correlations, model forecast backtest accuracy and optional recent coin news beyond the REST API.
- Added `app/exchanges/coinlore_mcp.py`, using the documented endpoint https://mcp.coinlore.com/mcp, protocol version 2026-07-28, tools/call request headers and JSON-RPC body. Client supports JSON and SSE responses, structuredContent/text fallback, per-coin 900-second cache, 1 req/sec pacing and HTTP 429/503 Retry-After cooldown. No key, account, paid resource or write/trading capability.
- CoinLoreAdapter attaches an `mcp_research` section to each on-demand profile and requests five newest headlines plus 90-day correlations against bitcoin, ethereum, solana and binance-coin. REST sections remain independently available if MCP fails.
- Profile UI renders MCP summary, structured facts, latest external headlines as validated HTTPS/HTTP links, warnings and raw response. News publishers are explicitly not verified by CoinLore; support/resistance and forecasts are not guarantees.
- Added unit tests for JSON and SSE parsing, request headers/arguments, caching, HTTP 429 cooldown, adapter integration and frontend display. Exact-head CI run 51633707341 passed all backend and frontend checks. PR #25 merged as 36edd2bd7eebb83bcccdc2f852d58b8f09245e58 and Render deployment dep-dcmlacui0phs738tgvlg is live. Build succeeded; logs confirmed GET / and GET /api/v1/health HTTP 200. The live profile now includes the MCP enrichment; a real profile API/MCP response was not independently read back because external HTTP probes to Render were blocked.

- The deployed MCP enrichment uses one read-only research_coin call per opened coin profile, with 900-second in-process caching. It does not bulk-prefetch all 10,000 reports; rank navigation lets users browse sequentially, and each profile is fetched on demand.


## 2026-12-24 — Keyless global asset catalogue recovery
- Production Render logs after the CoinLore MCP deployment confirmed homepage/static assets and health checks returned HTTP 200. The global directory request `GET /api/v1/coins?page=1&limit=50` repeatedly returned HTTP 503.
- Root cause confirmed in the deployed adapter: the route used CoinGecko Demo `/coins/list` and `/simple/price`, and raised an error when `COINGECKO_DEMO_API_KEY` was absent. No secret values were read, added or requested.
- Official CoinLore API v2 documentation confirms a keyless `/assets/` global directory, `/search/` with up to 20 matches and `/ticker/` with up to 100 IDs per request. Sources: https://dev.coinlore.com/cryptocurrency-data-api and https://api.coinlore.net/api/v2/docs/.
- Isolated branch `fix/keyless-global-coin-directory-final` adds `CoinLoreAdapter.get_directory`: all-assets metadata is cached for 24 hours; visible-page USD quotes are batched and cached per asset for 60 seconds; search uses CoinLore's up-to-20 endpoint and marks the limit as non-exhaustive. If quotes fail, names and symbols remain visible with null prices and explicit `price_error` metadata. All requests reuse the existing serialized request gate and Retry-After cooldown.
- Updated `GET /api/v1/coins`, data-quality inventory, frontend labels, backend/frontend tests, README and data contract. The global catalogue no longer requires CoinGecko Demo credentials. No paid resource, secret or subscription was created.
- Superseded status: PR #26 merged the keyless directory into main; PR #28 subsequently included it in the production deployment. Render auto-deploy remains disabled.
- Separate known production failures remain: hourly report endpoints return 503 because the private GitHub report cannot be read without its configured token; multi-timeframe analysis also returned 503. These were not changed by this global-directory branch and must remain explicitly unavailable until independently resolved.


## 2026-12-24 — Research-first website and reduced idle load
- Reframed the landing page around scheduled research and Top 10,000 per-coin research, replacing the automatic multi-timeframe home signal panel with direct research entry points.
- Removed all initial fetches from the landing page. Opening a workspace triggers only that workspace's data calls.
- Made hourly research on-demand with an explicit Refresh report button; the report is not polled every five minutes.
- Made market overview, Top 100, Top 10,000, gainers/losers, global search, charts, exchange comparisons and technical-analysis data lazy-loaded on workspace entry.
- Removed browser polling timers for prices (30s), hourly report (5m), Top 100 (5m), Top 10,000 (5m), multi-timeframe signal (5m), and charts (30s). Top 10,000 refresh status is checked every 15 seconds only while its directory/mover workspace is open.
- Retained CoinLore pacing, per-asset research caching and explicit source timestamps/availability states. No bulk research crawl or paid resources added.
- Keyless global directory/search was merged in PR #26 (46987403f75f7a26bc665ee9f5a1807d91af6023). The research-first low-load follow-up was subsequently merged in PR #28 at `b59541ace443f72e92504773c18f96427c7bc421` after exact-head CI passed.
- Production deployment completed: `dep-dcmlj7flot8c73a79us0` / build `bld-dcmlj7flot8c73a79usg`, status `live`, commit `b59541ace443f72e92504773c18f96427c7bc421`. Render app logs confirm application startup, homepage `GET /` 200, and `/api/v1/health` 200. Auto-deploy remains disabled.


## 2026-12-24 — Binance Futures classical / quantum-inspired research framework
- Added `docs/QUANTUM_INSPIRED_STRATEGY.md` with a staged research plan: verified public USD-M Futures data, causal risk/derivatives features, fractional-Kelly comparisons, VaR/CVaR, Almgren–Chriss and square-root impact benchmarks, alpha hypotheses, QUBO/QAOA and classical-baseline comparisons, QMC, and exploratory graph/quantum-walk risk modelling.
- Reframed user-provided metrics (14-day Sharpe, DSR, drawdown and leverage examples) as unverified research hypotheses; none is a validated strategy or accepted live-trading gate.
- Corrected key technical overstatements and documented the assumptions/limitations of Kelly, QAOA vs quantum annealing, amplitude estimation, and linear-impact execution schedules.
- No futures adapter, alpha, risk-sizing engine, optimizer, QPU or order functionality is claimed as implemented. Read-only research only; free sources only.


## 2026-12-24 — PR #28 merged and verified
- Merged PR #28, `Make the website research-first and reduce idle data load`, to `main` at `b59541ace443f72e92504773c18f96427c7bc421`.
- Exact-head CI run `51636667109` passed for `3d27daf1a72189d06558525f90e429c7aa780002`, including backend tests, JavaScript syntax validation and frontend market-data regressions.
- Production Render service remains Free with auto-deploy disabled. No deployment was triggered for this merge.
- PR #28 also includes the Binance Futures hybrid classical/quantum-inspired strategy research specification. The specification is not an implemented strategy and contains explicit corrections/limitations for Kelly, CVaR, QAOA, QMC and execution impact assumptions.


## 2026-12-24 — Research-first production deployment verification
- Render deployment `dep-dcmlj7flot8c73a79us0` built commit `b59541ace443f72e92504773c18f96427c7bc421` and reached `live`; build ID `bld-dcmlj7flot8c73a79usg`.
- Application startup completed. Production logs show homepage `GET /` returning 200 and `/api/v1/health` returning 200 on the new instance.
- The new landing page performs no market-data fetch on initial load. Workspace-specific data requests are triggered only when opened; recurring browser polling has been removed.
- The Top 10,000 cold snapshot still takes roughly 100 sequential provider requests, but is started only after the user opens the directory; its progress checks are limited to the active visible workspace.
- Render remains on the Free plan with auto-deploy disabled. No paid resource, subscription, database, key or secret was added.


## 2026-12-24 — Expanded CoinLore MCP research detail (clean v2 branch)
- Rebased the expanded MCP work onto the latest main commit after PR #29's research-first deployment record. Clean branch: `feat/coinlore-mcp-expanded-details-clean-v2`. It supersedes stale/dirty PR #27, PR #30 and PR #31 branches; close those after the clean PR is merged.
- Expanded the per-coin MCP section from one `research_coin` call to six sequential read-only tools: `research_coin`; `get_support_resistance` for daily and weekly; `get_technical_analysis`; `get_price_forecast`; and `get_coin_news` (up to 25 headlines).
- The composite report retains daily/weekly pivot, Fibonacci and confluence levels; extended moving averages and oscillators; 13-day and long-term forecast scenarios; 90-day benchmark correlations; model backtest metrics; news links; per-tool status, source timestamp, receipt time, errors and Retry-After details. Partial results remain visible if any tool fails.
- MCP complete reports cache for 900 seconds, partial reports for 120 seconds, and rate-limited reports are not cached. MCP cache is bounded to 200 assets with LRU eviction. REST per-asset research cache is also bounded to 200 assets; REST requests stop after transport/server errors while the MCP fallback is still attempted.
- Updated profile renderer, styles, README, data contract and regression tests. Exact-head CI pending. This is not merged or deployed; no paid service, API key, secret or production action was used.


## 2026-12-24 — Initial Binance USD-M Futures read-only research data layer
- Created feature branch `feat/binance-futures-readonly-research-rebased` from current `main`.
- Added `BinanceFuturesResearchAdapter`, an on-demand route `GET /api/v1/research/binance-futures/{symbol}`, and source inventory entry. It fetches nine public endpoints sequentially and caches by symbol/interval/limit for 60 seconds.
- The response keeps endpoint-level source, source timestamp, receipt time, freshness, availability, raw data and errors. It filters incomplete klines using Binance server time and computes descriptive funding, OI, taker-flow, positioning, book and volatility features. No signal is generated.
- Tests added for endpoint contract, feature calculations, cache, closed candles, rate-limit cooldown, route behavior and data-quality inventory. Initial CI failures were limited to stale source-count/order expectations and an invalid route fixture; fixes are in the branch and exact-head CI must pass before PR merge.
- Strategy doc and API data contract now distinguish implemented public data ingestion from still-unimplemented risk, alpha, execution and quantum-inspired optimization stages.
- No API keys, account endpoints, orders, paid resources or trading permissions added. This branch is not deployed.


## 2026-12-24 — Binance Futures research workspace
- Added a dedicated Binance Futures Research workspace to the research-first site with symbol, interval and candle-count controls, descriptive feature cards, per-section freshness/status and expandable JSON previews.
- Workspace opening is idle; only the explicit Load button calls the read-only API. No new browser polling timer was introduced.
- Added frontend regressions for the endpoint, UI controls, user-triggered fetch behavior and absence of periodic polling.
- The new Futures adapter was subsequently merged to `main` in PR #34 at `4e7c9cb5dd4631429df5b60c22bb3a4261becd74`; production is not updated with this new feature.


## 2026-12-24 — Binance USD-M Futures research PR #34 merged
- PR #34 merged at `4e7c9cb5dd4631429df5b60c22bb3a4261becd74`; exact-head CI run `51638946589` and post-merge main CI run `51639077049` passed.
- Added the public read-only Futures adapter, on-demand API route and user-triggered research workspace. The UI does not fetch on open and adds no polling timer.
- The API preserves source timestamps/freshness and only uses completed candles. Cache is 60 seconds, bounded to 128 entries, same-key concurrent requests are deduplicated, and 418/429/5xx cooldowns stop request bursts.
- Descriptive features are not trading signals. Kelly/CVaR, alpha, execution-cost optimization and quantum-inspired optimizers are not implemented. No keys, paid resources, account endpoints or order execution added.
- Production remains on deploy `dep-dcmlj7flot8c73a79us0` / commit `b59541ace443f72e92504773c18f96427c7bc421`. Render auto-deploy is disabled; PR #34 is merged but not deployed.


## 2026-12-24 — Research request timeouts and tokenless hourly fallback merged
- PR #35 merged bounded request timeouts: 15s default, 60s coin profiles, 90s Futures/hourly reports, 30s optional history. Timeout errors are explicit; optional history failure does not discard the latest report.
- PR #36 merged the no-token on-demand hourly report route and Bybit Spot candle fallback. Binance Spot remains primary; Bybit Spot is a separate fallback with venue/source metadata. No mixed-venue trade/candle synthesis.
- Bybit kline finality now uses Bybit's exchange response timestamp, not local wall clock. Missing server time is rejected. Indicator calculations exclude incomplete candles; MACD(12,26,9) requires 34 completed observations.
- Disabled the hourly GitHub Actions cron schedule. Manual archival remains available via workflow_dispatch only.
- No secrets, paid services, account endpoints or order execution were added.

## Production boundary after PR #36
- PR #34, #35 and #36 are merged to main and CI passed on their exact heads.
- Render production remains on deploy `dep-dcmlj7flot8c73a79us0`, commit `b59541ace443f72e92504773c18f96427c7bc421`. Auto-deploy is disabled; PR #34–#36 are not deployed.
- The live service may still have the old hourly token dependency and older multi-timeframe behavior until a separately authorized deployment. Verify health and real endpoints after deployment; do not claim these features are live before then.


## 2026-12-25 — Blank coin directory investigation and fix branch

- Investigated repository `subediujwal/crypto-live-data-network` and Render service `crypto-live-data-network-api` without changing production.
- Render service configuration confirms the production service is on branch `main`, has auto-deploy disabled, and the last observed production deployment was commit `b59541ace443f72e92504773c18f96427c7bc421`. The working `main` branch was previously observed 31 commits ahead of that deployed commit; production has not been updated by this task.
- Source inspection identified a direct blank-directory failure mode in both ranking adapters: CoinLore Top 10,000 required every row to have price and market cap, and CoinPaprika Top 100 discarded any row missing either field. A single missing quote could therefore remove an otherwise valid named asset; strict row-count validation could then reject the entire response and render an empty directory.
- Created isolated branch `fix/restore-blank-coin-directories` from `main`. Updated both adapters to retain valid identity rows, represent missing price/market-cap/volume/change values as `null`, and identify partial quote rows without fabricating values. CoinLore's descending-market-cap check now compares only available market-cap observations while retaining provider rank order.
- Added regression tests for partial quote fields in both adapters. Updated README documentation.
- Render request logs observed repeated HTTP 200 responses from `/api/v1/coins/top-market-cap-10000/status`; those access logs do not expose the response body or prove the refresh completed. No successful live provider payload was independently retrieved in this environment.
- Validation status: source changes and regression tests are committed to the isolated branch; automated tests have not yet been run. The GitHub Actions push-run lookup returned no runs. Do not claim the fix is verified until the regression suite and API contract tests pass.
- Next steps: open a draft PR from `fix/restore-blank-coin-directories`, inspect CI results, run adapter/API tests in a supported environment, and inspect live API JSON through a permitted HTTP diagnostic path. Only after tests pass should a reviewed PR be merged. Production deployment remains separately gated by explicit user approval; Render auto-deploy remains disabled.


### Validation update — 2026-12-25

- GitHub Actions workflow `Tests` completed successfully for PR #37 at commit `fb5dbf97a061f91f83139902dd1d4268adae84d9` (run `51665690484`). The workflow ran `node --check app/web/app.js`, the full backend `pytest -q` suite, and `node --test tests/frontend_market_data.test.cjs`; all steps passed.
- An earlier run on a prior branch commit failed one pre-existing CoinPaprika test that expected a non-finite market cap to reject the full response. The regression expectation was updated to assert the new intended behaviour (retain the coin identity, null market cap, rank missing-cap row last); the subsequent full workflow passed.
- The passing CI run used the exact PR head commit. A separate temporary `feat/*-ci` branch was created solely to ensure a push-triggered workflow was available; it contains the same tested logic plus a comment-only test-file change and is not part of PR #37.
- Production remains unchanged and Render auto-deploy remains disabled. This validates code/tests, not live production API behaviour.


### Merge and production boundary — 2026-12-25

- PR #37 was merged successfully using squash merge. Merge commit: `105b206e1cc8d5f0e07c4ceec154707a63a46010`.
- GitHub `main` now contains the null-safe CoinPaprika Top 100 and CoinLore Top 10,000 changes, their regression tests, README clarification, and the investigation/handoff records.
- Rechecked Render after merge: the live deployment is still `b59541ace443f72e92504773c18f96427c7bc421`; Render service auto-deploy is still off. Current `main` is 34 commits ahead of the live deployment. No production deployment was triggered.
- Therefore the code fix is merged and CI-verified, but it is not yet active on the public website. Deploying current `main` would release 34 commits beyond production, not just this directory fix. A production release strategy needs review and explicit user approval.


## 2026-12-25 — Progressive recovery for blank coin directories

- Further source review found a second, independent blank-directory cause beyond missing quote fields: the Top 10,000 loader waited for all 100 CoinLore pages (about 100 seconds at provider pacing) and deliberately discarded the display state until all 10,000 rows validated. If any later page failed, the frontend showed no names despite earlier pages being valid.
- PR #38 changes CoinLore background refresh to publish each fully validated page into a partial snapshot, with per-page receipt timestamps and completed-page progress. The status endpoint exposes up to the first 1,000 validated rows while refreshing and after a later-page failure. Partial data is explicitly labelled and is never reported as a complete 10,000-asset snapshot.
- Frontend now renders those validated names while remaining pages load, polls the process-local status endpoint every five seconds only while the directory view is visible, and shows a retry action when refresh fails. The full 10,000-asset length is still required before status is marked ready.
- Top 100 now has a labelled CoinLore catalogue fallback when CoinPaprika is unavailable. If both sources fail, the API returns a clear unavailable response. The frontend displays the actual source/fallback status and accepts a smaller valid fallback result rather than blanking it for not containing exactly 100 rows.
- Directory renderers now treat missing 24-hour percentage change as unavailable rather than coercing null to 0.00%.
- CI passed on PR #38 head `56ed8907cf6156d6dfe8ca84dd44134ba08e93d8`: JavaScript syntax, full backend pytest suite, and frontend market-data regression suite.
- Production Render service was not changed. Public API responses could not be independently retrieved through the available diagnostic interface, so CI and source-level regression tests are verified; live behavior still requires a production release and post-deploy checks.


### Merge confirmation — 2026-12-25

- PR #38 merged successfully as `66ae25bca3e0d31d4094a6de2728ca42b08c608a` after GitHub Actions passed on PR head `0a1eb6780fa778345f00445bffe5595fb21940c5` (full backend pytest, frontend syntax, frontend regressions).
- Both PR #37 and PR #38 are now integrated into GitHub `main`. The directory recovery code is merged and CI-verified.
- Rechecked Render: production remains on `b59541ace443f72e92504773c18f96427c7bc421`, service branch `main`, auto-deploy disabled. GitHub main is now 37 commits ahead of production. No deployment was triggered.
- The public website therefore has not received these fixes yet. A deploy of current `main` would include all 37 commits, not only the coin-directory repairs. Obtain explicit user approval after explaining this release scope before triggering a production deploy.


### Final release delta correction — 2026-12-25

- After the PR #38 merge and two documentation commits, GitHub `main` is 39 commits ahead of the last observed Render production commit `b59541ace443f72e92504773c18f96427c7bc421` (compare result: ahead 39, behind 0). Production remains unchanged and auto-deploy is disabled.
- Both directory repairs are merged and CI-verified, but remain unavailable on the public site until deployment. Deploying current `main` would release all 39 commits, not just these fixes. Obtain explicit user approval before triggering it.


## 2026-12-25 — Foundation audit: aggregated source provenance

- Re-audited the current `main` implementation rather than relying on older handoff assumptions. Confirmed Top 100 uses CoinPaprika as primary and a labelled CoinLore catalogue fallback; the architecture/data-contract docs still described obsolete CoinGecko or CoinPaprika-only behavior.
- Confirmed Top 10,000 is assembled from 100 sequential CoinLore pages. Each row already retained its own `meta.synced_at`, but the top-level `provider_timestamp` exposed only the first page timestamp without explicitly stating its scope. Since provider data can update during the roughly 100-request collection, this was an important provenance ambiguity.
- Opened draft PR #39: https://github.com/subediujwal/crypto-live-data-network/pull/39. Branch: `foundation/source-provenance-audit`; code commit: `00945fb51454ef932f969a773fb34af15b0d80b2`.
- PR #39 adds `collection_started_at`, `collection_finished_at`, a per-page timestamp/receipt manifest, and `provider_timestamp_consistency` (`consistent_provider_snapshot`, `mixed_provider_snapshots`, or `incomplete_provider_timestamps`). The legacy top-level `provider_timestamp` remains for compatibility and is documented as the first page timestamp only.
- Updated architecture and data-contract descriptions to match the actual Top 100 fallback and Top 10,000 collection behavior. Added a regression test for mixed page timestamps.
- CI passed on code commit `00945fb51454ef932f969a773fb34af15b0d80b2`; a subsequent docs-only commit is queued for CI. Verify the latest branch-head run before merge.
- No production code was deployed, no Render configuration was changed, and no paid resource or provider subscription was created.

## 2026-12-25 — Provider terms research

- Reviewed official CoinLore, CoinPaprika and CoinGecko API pricing/documentation pages. Full source comparison and links are recorded in `docs/research/SOURCE_PROVIDER_AUDIT.md`.
- Current CoinLore docs describe keyless access, no monthly quota, approximately one request/second fair-use pacing, caching and attribution; provider says personal and commercial use are permitted with attribution.
- Current CoinPaprika pricing says Free is 20,000 calls/month/IP, up to 2,000 assets, updates within 10 minutes and personal-use only; customer redistribution requires Enterprise. This is a licensing review item before customer-facing/commercial use. Older repository text saying average five-minute refresh is stale; use response `last_updated` instead.
- CoinGecko Demo currently advertises 10,000 calls/month and 100 calls/minute. The existing adapter file is not proof of active integration; `app/main.py` does not register it.
- Decision: no provider replacement yet. Keep exchange-native and aggregated sources separate, improve provenance/contract tests, and validate intended licence fit before public/commercial release. No paid plan is authorized.


## 2026-12-25 — Provider attribution and freshness corrections

- Reviewed the live Top 100 dashboard rendering after the source-terms audit. Found that `app/web/index.html` initially displayed CoinPaprika attribution, but `loadTopCoins()` replaced the notice with `textContent`, removing the attribution link after a successful API response. This was a source-compliance defect.
- Updated Top 100 rendering to retain a provider credit after data load: “Powered by CoinPaprika” for primary responses and “Data provided by CoinLore” when the CoinLore fallback is active. Dynamic provider/error text is HTML-escaped before inserting the link markup.
- Corrected stale CoinPaprika “average five minutes” wording in adapter documentation, HTML, README and data contract. Current official Free-tier pricing says updates are within 10 minutes; individual `last_updated`/source timestamps remain authoritative.
- Added frontend regression assertions for source-specific attribution. Code commit: `26a06ab933025c3eb804a18e26e14f723e0656b4` on draft PR #39.
- CI for the current branch head must be checked before merge. Production remains unchanged and no deployment has been requested or performed.


## 2026-12-25 — CoinPaprika response validation hardening

- Continued adapter-level audit after fixing the UI attribution issue. Found CoinPaprika's optional volume/change fields were passed through without finite-number validation, while malformed last_updated values could raise during datetime.fromtimestamp and fail the whole Top 100 request.
- Added safe optional numeric normalization for volume and 24-hour change. Invalid, non-finite, or malformed optional values remain null and are listed in missing_fields; row status becomes partial_market_data.
- Added defensive source timestamp conversion. Unsupported, non-finite, non-positive, or out-of-range timestamps now remain null instead of raising an unhandled exception.
- Added a regression test combining NaN volume, malformed change, and an out-of-range timestamp.
- Code commit: 04e62c146ee71ad9ce8659eedbc66dba9cd297c7 on draft PR #39. Await the latest branch-head CI before merging.
- Production remains unchanged; no deployment, provider change, paid service, or credential change was made.


## 2026-12-25 — Exchange event-time parser hardening

- Extended the source adapter review beyond aggregators. Binance recent-trade verification converted provider event milliseconds directly with datetime.fromtimestamp; malformed boolean or extreme timestamps could raise an unhandled exception instead of a controlled upstream-data error.
- Added boolean metadata rejection and out-of-range timestamp handling in the Binance recent-trade adapter. Invalid timestamps now raise the adapter's explicit ExchangeDataError and cannot crash the endpoint unexpectedly.
- Added regression cases for a boolean event timestamp and an extremely large timestamp integer.
- Code commit: a48c1b54c1e1482c482798e0e5fdda71e5e81315 on draft PR #39. Check latest CI before merge.
- No production deployment or provider configuration change.


## 2026-12-25 — Personal-use decision and directory contract hardening

- User confirmed the Crypto Live Data Network is for personal research for now. Provider decision: retain CoinPaprika as provisional Top 100 primary with labelled CoinLore fallback; retain CoinLore for Top 10,000 and global catalogue. No provider migration or paid plan is needed for the current personal-use scope, subject to each provider's current terms and attribution.
- Further review found the ordinary CoinLore catalogue/search paths returned quote fields as unvalidated provider strings and passed malformed source timestamps through. This left a gap between the Top 10,000 adapter's strict numeric normalization and the Top 100 fallback/catalogue path.
- Hardened CoinLore search and batched directory quotes: finite numeric normalization for price, market cap, volume and 24h change; malformed optional values remain null and are listed in missing_fields; rank must be a positive non-boolean integer; source timestamps must be timezone-aware ISO strings or remain null. CoinLore fallback rows now use the same numeric contract.
- Updated the CoinPaprika response limitations text to remove the stale five-minute refresh claim and use the current within-10-minutes Free-tier statement; source timestamps remain authoritative.
- Added regression tests for NaN, Infinity, malformed numeric strings, booleans, malformed timestamps and invalid rank values in CoinLore directory/search responses.
- Code commits: 1b02aeea45e8ccf2b0f936ce748466f893961f33 and 560519cedfc31e283db1bad764f6935eb0a02ff9 on draft PR #39. The latest branch-head CI must pass before merge.
- No production deployment, provider migration, paid service, or Render configuration change.


## 2026-12-25 — CI feedback and directory status semantics

- The new CoinLore directory normalization tests initially caught an expected-status mismatch and then an implementation-scope issue in the directory renderer. The desired distinction is explicit: when all four quote metrics are absent, report `price_unavailable`; when some metrics exist and others are missing or malformed, report `partial_market_data`; complete finite metrics report `aggregated_market_data`.
- Corrected the directory status calculation to use the normalized metric map and updated the existing quote-endpoint-unavailable test to expect `price_unavailable`.
- Updated the active data-contract documentation to distinguish the CoinPaprika provider's current within-10-minute update window from the local five-minute cache/poll interval.
- Exact-head CI must be rerun and pass before PR #39 is merged. The prior failing CI runs are retained as evidence that the new tests are exercising the error paths; they are not final verification.


## 2026-12-25 — Exact-head CI passed for foundation PR #39

- Current branch head at verification: `0bc30df8c944181c062deaba330d639e896e2da5`.
- GitHub Actions run: https://github.com/subediujwal/crypto-live-data-network/actions/runs/51669032169
- Result: success. Backend pytest: 157 passed / 1 warning. Frontend JavaScript syntax check passed. Node frontend market-data regression suite passed.
- The run verifies the exact current branch head including CoinLore catalogue/search numeric normalization, malformed timestamp handling, and the explicit `price_unavailable` vs `partial_market_data` state distinction.
- Earlier CI failures were not ignored: logs were inspected, the unbound local metric bug was fixed, and the existing unavailable-quote assertion was corrected to match the intended contract. This successful exact-head run supersedes those failed attempts.
- PR #39 remains a draft pending final review/ready-for-review step. Production is unchanged; Render deployment has not been triggered.


## 2026-12-25 — Foundation PR #39 merged; production intentionally unchanged

- Merged PR #39, **Strengthen market-data snapshot provenance and source contracts**, via squash into `main`.
- Merge commit: `094f9d0e86480a971ec8eaff9d29d5fbb074fb64`.
- Exact PR-head CI run 51669189683 passed on `beb2ea7401e6f46c631783fa7337f94df9e29a64`: backend pytest 157 passed / 1 warning; frontend JavaScript syntax check passed; frontend market-data regression suite passed.
- User confirmed current intended use is personal research. Keep CoinPaprika as provisional Top 100 primary with labelled CoinLore fallback; CoinLore remains Top 10,000 and global catalogue/search source. No provider migration or paid service is needed for this scope.
- Verified Render service `crypto-live-data-network-api` remains on branch `main`, Free plan, `autoDeploy=no`, `autoDeployTrigger=off`. Latest live production deploy remains commit `b59541ace443f72e92504773c18f96427c7bc421`; no deploy of PR #39 has occurred.
- No production deployment was triggered. Next work should continue foundation/quality review and then explicitly ask before any production deployment.


## 2026-12-25 — CoinPaprika public-access licensing caveat

- The user confirmed personal research use, not commercial product use. Further review of current official CoinPaprika API terms shows that this alone does not settle whether unrestricted public access to a Render-hosted website/API displaying CoinPaprika data is permitted.
- Render service configuration currently allows all IPs (`0.0.0.0/0`). CoinPaprika terms license website/app development and require prominent attribution, but restrict further distribution; its current licensing page reserves customer-facing redistribution for Enterprise. The boundary for a personal but publicly accessible research site is not sufficiently clear from the terms reviewed.
- Recorded the caveat in `docs/research/SOURCE_PROVIDER_AUDIT.md`. Before public production release of CoinPaprika-powered content, either restrict access to the owner, obtain written provider clarification, or choose a provider licence that clearly allows the intended public display. No service access rules or provider configuration were changed.
- Official references: https://coinpaprika.com/terms-api ; https://coinpaprika.com/api/licensing ; https://coinpaprika.com/api/pricing


## 2026-12-25 — Provider attribution display compliance

- Reviewed the current CoinPaprika API terms, which require a prominent, legible “Powered by CoinPaprika” credit no smaller than font size 10, in a distinct color and fully visible. The dashboard's general `.notice` text was 10px, so the credit inherited a smaller style than a conservative 10pt interpretation.
- Updated the initial Top 100 credit and dynamic CoinPaprika/CoinLore source credits to use a dedicated `.provider-attribution` style at 13.333px (10pt equivalent), bold and distinct blue. This style remains applied after data loads and when CoinLore fallback is active.
- Added a frontend regression assertion for both source credits and the minimum attribution style. Exact-head CI must pass before considering this last compliance improvement complete.


## 2026-12-25 — Attribution compliance style verified

- CoinPaprika's official API terms require a prominent, legible “Powered by CoinPaprika” credit at least font size 10, in a distinct color. The general dashboard notice was 10px, so the Top 100 source credits now use a dedicated bold blue 13.333px (10pt equivalent) style.
- The initial static credit and the dynamic post-load credit both use the style. CoinLore fallback attribution receives the same visible style.
- Frontend regression test checks the credit markup and CSS rule. Exact main-head CI passed on `7ef90fc93259f69e1e7b772b437c6fb2db32c5a0`, run 51669581250: backend 157 passed / 1 warning, frontend syntax passed, and all 19 frontend market-data tests passed.
- A first attempt failed because the new test referenced `styles` rather than the existing `cssForTest` variable; fixed and re-ran. The exact current head is green.
- Public reachability/licensing remains a separate release gate: Render is still open to all IPs, and personal intent alone does not settle whether public display of CoinPaprika data is licensed. No access control or provider changes made.


## 2026-12-25 — Repository baseline and stale-branch audit

- Audited current GitHub `main` at `87e8c35132da475934b3989cccf1c2925c48929e`; exact-head GitHub Actions run `51669694145` completed successfully.
- Confirmed the GitHub repository is private. Separately inspected Render service `srv-dcme15bl550s738dak50`: Free web service, branch `main`, automatic deployment disabled, IP allowlist `0.0.0.0/0`. The hosted dashboard/API is therefore publicly reachable; repository privacy does not restrict the service.
- Audited open PRs #2, #3 and #4. They are not safe to merge wholesale:
  - PR #2 (`fix/missing-market-values-display`) is 322 commits ahead and 148 behind current `main`; its 45-file change set includes major older architecture, not just the title's missing-value fix.
  - PR #3 (`docs/continuous-ai-engineering-mandate`) is 4 commits ahead and 148 behind; its documentation mandate overlaps the existing `CLAUDE.md` workflow and should be reviewed selectively, not merged as a stale branch.
  - PR #4 (`feat/primary-analysis-signal-strip`) is stacked on PR #2 and is 394 commits ahead and 148 behind current `main`; its signal UI depends on analyst/scanner/storage modules not present in current `main`.
- Existing current-main capabilities verified by source inspection: `/asset/{coin_id}` profile route, separate-tab coin profile navigation, CoinLore daily OHLCV candlestick chart, Top 10,000 directory, Top 100 rankings, CoinLore catalogue/search, Binance/Coinbase recent-trade routes, multi-timeframe analysis and read-only Binance Futures research.
- Found documentation drift: `docs/ROADMAP.md` still described CoinGecko as the Top 10 source and marked existing coin research pages as pending; `docs/ARCHITECTURE.md` described an hourly scheduled workflow although `.github/workflows/hourly-research.yml` is manual `workflow_dispatch` only; `docs/FRONTEND_AND_ANALYSIS.md` did not describe the current coin research profile accurately.
- No application code, Render configuration, repository visibility, secrets, provider, or production deployment was changed during this audit.
- Next: align the roadmap/architecture/frontend docs and add the owner's foundation-first engineering requirement to shared project instructions; then re-audit the old signal/scanner proposal as a separate foundation task before porting anything.


## 2026-12-25 — Analyst/signal proposal foundation audit

- Reviewed the historical PR #2/#4 analyst, scanner, signal, storage, archive, workflow and UI changes against current `main`; no proposal code was merged.
- Reused-foundation audit: current main already contains Binance/Coinbase recent-trade event checks, Bybit/Kraken read-only adapters, deterministic indicators, 1h/4h/1d analysis, on-demand research summaries, and a separate Binance Futures research adapter. The coin profile, separate-tab directory navigation and CoinLore daily chart are also already implemented.
- Found a critical proposed quote-mismatch path: for a USDT pair, the analyst prefers Coinbase USD over Bybit USDT when Binance is unavailable, then uses that reference price with support/resistance and ATR derived from Binance USDT candles. Scenarios must use a fresh reference trade with the same quote currency as the candles or be withheld.
- Found missing event-time alignment in cross-venue spread calculation. Each venue may individually pass freshness while observations are too far apart to compare; spread must require a documented maximum event-time skew.
- Found ambiguous top-level `data_quality.status="verified"`: the proposal sets it when five historical candle analyses and one fresh recent trade exist, while the candle rows are explicitly not live-verified. Separate candle coverage from recent-trade freshness and scenario eligibility.
- Found timeframe-duplication risk: successful row count can include duplicates while per-interval lookup overwrites them, allowing completeness/confidence to be inflated. Validate unique required intervals and bound scores to 0–100.
- Found missing-indicator handling that counts absent RSI/MACD as negative votes and absent structure as a fallback vote. Missing evidence must remain unknown and should not be converted into a directional vote.
- Confirmed useful conservative design elements: completed-candle analysis, 4h close activation, ambiguous intrabar collision state, non-probabilistic evidence-score disclosure, ephemeral SQLite warning, private GitHub archive, and a schedule variable gate.
- Operational blockers: current Render service is publicly reachable; private/public preference remains unresolved; current main has no general authentication/rate limiting; archive reader requires a server-side read-only token not configured; recurring workflow remains disabled; old proposal contains a separate futures adapter that duplicates current-main research capability.
- Full findings and required sequence are recorded in `docs/research/ANALYST_SIGNAL_FOUNDATION_REVIEW.md`.
- No application code, Render settings, secrets, provider, paid resource, repository visibility or production deployment was changed during this audit.
- Next: implement the pure analyst contract and regression tests on a fresh branch from current main. Do not port the old UI or expose expensive API routes until quote alignment, quality semantics, request bounds and access controls are addressed.


## 2026-12-25 — Pure analyst contract foundation implemented

- Created `app/analysis/analyst.py` on fresh branch `feat/analyst-contract-foundation`, without copying the old PR #2/#4 branch wholesale.
- Contract version 2.0 enforces same-base/same-quote fresh reference trades; checks source-event age at receipt and report time; selects the newest compatible observation; computes cross-venue spread only within a configured event-time skew; rejects duplicate required timeframes; separates candle coverage from recent-trade freshness; treats missing indicators as unknown; bounds evidence scores; and requires positive finite scenario levels.
- Added 13 regression tests in `tests/test_analyst.py` covering quote mismatch, venue selection, event skew, duplicate/unknown timeframes, missing indicators, stale/future/malformed values, wrong base assets and score bounds.
- Exact branch-head CI run `51671619703` passed: 170 backend tests / 1 existing warning, frontend JavaScript syntax and frontend market-data regressions.
- This is a pure module only. It is not wired to the public API, frontend, scanner, signal lifecycle, archive or schedule. No API request volume or public attack surface has been added.
- No production deployment, Render setting, secret, provider, paid resource or trading action was changed.
- Next: review the final diff, open/merge a focused PR after CI verification, then design API request bounds and access control before integration.


## 2026-12-25 — Pure analyst foundation merged and audited

- PR #42, `Build quote-safe analyst report foundation`, was merged to `main` as `3438b0282223c2a5f1571db6b6cabbfe731a11dc`.
- Final PR head `26ba2e4c3d0b7018970c02c821ecf3df60f015a2` passed GitHub Actions run `51671816234`; the merged-main push run `51671918147` also passed.
- Final CI evidence: 171 backend tests passed with one existing warning; frontend JavaScript syntax check and frontend market-data regression tests passed.
- Final contract has 14 focused analyst tests. The pure module is now part of current main but is not wired to a FastAPI route, UI, scanner, signal lifecycle or archive.
- Diff audit: only `app/analysis/analyst.py`, `tests/test_analyst.py`, roadmap/architecture, research review, project record and handoff changed. No exchange adapter, provider, Render config, secret, workflow schedule or production code path was changed.
- Next: design access control, upstream request budgets, cache policy and rate limiting before exposing the analyst module through an API. The private/public website decision remains unresolved; do not assume or silently choose either model.


## 2026-12-25 — Configurable access-control foundation implemented

- Added `app/security.py` pure ASGI middleware and enabled it in `app/main.py`.
- `APP_ACCESS_MODE=public` preserves current behaviour (default). `APP_ACCESS_MODE=private` protects dashboard, static assets, docs and API with HTTP Basic authentication; only `GET /api/v1/health` is exempt for Render health checks.
- Private mode requires `APP_ACCESS_PASSWORD` of at least 16 characters; missing/weak password and invalid mode fail closed with HTTP 503. Username defaults to `owner`. Credentials are compared with `hmac.compare_digest`, never logged or committed.
- Added 8 access-control regression tests for public/private mode, authenticated/unauthenticated requests, malformed headers, missing/weak credentials, invalid mode and health-check exemption.
- Exact latest branch-head CI run `51672240780` passed: 179 backend tests / 1 existing warning; frontend JavaScript syntax and frontend market-data regressions passed.
- Added `docs/ACCESS_CONTROL.md`. The middleware is code only: no Render environment variable, secret or IP allowlist was changed. The hosted service remains public because the owner has not selected a mode.
- Rate limiting/brute-force protection and upstream request budgets are not included in this change; they remain required before exposing additional expensive research endpoints.


## 2026-12-25 — API request-budget and rate-limit foundation audit

- Audited all current FastAPI routes, CoinLore/CoinLore MCP/CoinPaprika caches and locks, Binance Futures cache/cooldown, and Render service configuration.
- Found useful existing controls: CoinLore 1-second pacing, 300-second Top 10,000 cache, 24-hour catalogue cache, 60-second search/quote caches, per-section research TTLs and 15-minute MCP cache; CoinPaprika 300-second cache; Binance Futures 60-second cache and shared cooldown; hourly research one-hour cache and generation lock.
- Found no application-level endpoint rate limiter or shared upstream request budget. Binance/Coinbase/Bybit/Kraken price/candle/trade routes and multi-timeframe/research summary routes can repeat upstream calls; multi-timeframe and research summary have no shared per-symbol route cache.
- Identified public force paths: hourly research `?force=true`; Top 10,000 `POST /refresh` uses `force=True`; Top 10,000 status GET can start background refresh when no usable cache. Forced Top 10,000 refresh has no explicit post-completion cooldown.
- A cold CoinLore coin research request can initiate up to 11 sequential REST section requests plus a composite MCP research call. The provider lock and pacing protect the upstream but can serialize requests for all visitors.
- Render service is one Free instance with public IP allowlist. Render guidance says app sees a proxy IP by default; MDN warns forwarded client IP headers are unsafe for security use unless the proxy chain is trusted. We will not blindly use `X-Forwarded-For` for per-client limits.
- Full review and implementation sequence recorded in `docs/research/API_REQUEST_BUDGET_REVIEW.md`.
- No rate limiter, adapter, secret, environment variable, Render setting, paid resource, schedule or production deployment was changed.
- Next: implement forced-refresh cooldown and cache/budget controls in small steps; use an in-process global budget first if necessary. Add per-client limits only after trusted proxy identity is verified. Keep analyst/scanner API integration blocked until request costs and access controls are ready.

 
## 2026-12-25 — Access-control PR merge verification

- PR #44 merged as `814245b5832ec0ea6c8985df23a0a297808d548d`.
- Final PR head CI run `51672493822` and merged-main CI run `51672590694` both passed: 181 backend tests / 1 existing warning, frontend syntax and frontend market-data regressions.
- Access-control middleware is now in current `main`. Its default remains public; private mode is opt-in and requires owner-managed Render environment variables. No Render environment variables, password, secrets or IP allowlist were changed.
- The current hosted service remains publicly reachable. No production deployment occurred.


## 2026-12-25 — Top 10,000 failed-refresh retry cooldown merged

- PR #47 merged as `46e4b155fe50fccbae0d824cb782392e007ff123`.
- CoinLore adapter now enforces a 5-minute process-local cooldown after a failed Top 10,000 refresh retry, extended when the provider's own Retry-After cooldown is longer.
- Retry requests during cooldown return HTTP 429 with a `Retry-After` header and structured retry metadata.
- The existing ready-cache behaviour is preserved: `force=True` does not bypass a valid cache. This change only throttles failed/idle retries.
- Added 3 regression tests covering cooldown, longer provider Retry-After and valid ready-cache semantics, plus API 429 metadata.
- PR CI run `51673240040` and merged-main CI run `51673327505` passed: 185 backend tests / 1 existing warning; frontend syntax and frontend market-data regressions passed.
- Remaining request-budget tasks: status GET still starts refresh when idle; direct Top 10,000 GET can fetch 100 pages synchronously on a cold cache; hourly force bypass, route caches, global budgets, rate limits and metrics remain open.
- No Render configuration, secret, paid resource, provider, recurring schedule, trading action or production deployment changed.


## 2026-12-25 — Top 10,000 retry cooldown frontend audit

- Backend cooldown is already present in current main commit `46e4b155fe50fccbae0d824cb782392e007ff123` and recorded in the preceding project entry. No backend cooldown code was duplicated.
- Audited the UI/API response contract: the API returns `detail.message`, `detail.retry_after_seconds`, and the standard `Retry-After` header, but the frontend previously read only `detail.error`.
- Updated the retry handler to display the actual cooldown reason and wait, disable premature retry clicks for the returned duration, and restore the button after the wait or after an accepted retry.
- Added a frontend regression test for the message, retry metadata, disable timer and successful-button reset.
- Exact PR-head CI is required before merge. No Render configuration, secret, paid resource, provider, schedule or production deployment changed.


## 2026-12-25 — Top 10,000 retry cooldown UI follow-up merged and audited

- PR #49 merged to main as `2af4cdafcf3b389d4f51734fa044ff45b69d4bf4`.
- Exact PR-head CI run `51673708520` passed: 185 backend tests / 1 existing warning; JavaScript syntax passed; all 20 frontend market-data tests passed.
- Exact merged-main push CI run `51673800794` also passed the same checks.
- Final diff audit: only Top 10,000 retry-button feedback, one frontend regression test, and project research/record/handoff documentation changed. The already-merged backend cooldown was not duplicated.
- No Render settings, environment variables, secrets, paid resources, provider choices, schedules or production deployment changed.
- Next: audit and separate the Top 10,000 status read from refresh initiation; preserve progressive loading and provide an explicit refresh action.


## 2026-12-25 — Analysis candle response caches merged

- PR #50 merged as `862d4430bbbb24066a143176bc405f8c39654ba1`.
- Added `app/cache.py`: bounded process-local TTL cache, per-key single-flight loading, deep-copy isolation, LRU eviction and exception non-caching.
- Single-timeframe Binance analysis, multi-timeframe candle bundles and research-summary candle analysis now use a 15-second cache keyed by normalized symbol and query parameters.
- Cache status/age is exposed and original source/receipt timestamps are preserved. Multi-timeframe and research-summary routes fetch a fresh recent trade on every request; live trade observations are not cached with historical candles.
- Added cache unit tests for fresh/cached values, copy isolation, expiry, single-flight, LRU eviction, exception handling and configuration validation. Added route tests for cache hits, fresh-trade refresh and key separation.
- Exact final PR-head CI run `51674122472` passed 195 backend tests / 1 existing warning, frontend JavaScript syntax and frontend market-data regressions.
- During review, found PR #49 had been merged after the cache branch was created. Audited and preserved its Top 10,000 cooldown retry UI feedback by merging latest main into the cache branch before PR completion; no duplicate UI change was made.
- No provider, Render setting, secret, paid resource, schedule, trading action or production deployment changed.
- Remaining request-budget work: global app-level rate limits, forced hourly research cooldown, read-only Top 10,000 status, cold-cache direct GET behaviour, trusted client identity and metrics.


## 2026-12-25 — Top 10,000 status and cold-cache GET audit

- Audited all current callers before changing semantics. The frontend polls the status endpoint every five seconds while the directory view is visible; it currently relies on that GET to start a background refresh when the cache is idle.
- Found two costly GET behaviours: status GET starts the 100-page background refresh, and the direct snapshot GET calls get_top_market_cap(), which can synchronously perform all 100 provider requests on a cold/expired cache.
- Preserved the bounded single-flight TTL cache for historical analysis candles already present in main; no duplicate cache implementation was added.
- Planned separation: status GET becomes read-only; frontend checks for idle then explicitly POSTs to start refresh; direct snapshot GET becomes cache-only and returns HTTP 202 with state/instructions when no complete fresh snapshot exists.
- Add a lock-free cache read helper so status/snapshot reads do not wait on the adapter's long-held 100-page fetch lock.
- Implementation and regression tests are in progress on fix/top-10000-readonly-status; do not merge until exact-head CI and final diff audit pass.


## 2026-12-25 — Top 10,000 read-only status and cache-only GET merged

- PR #54 merged to main as 7214a3b8794b4da4767aa32d3efd592faa8c01b2.
- Exact PR-head CI run 51674948094 and merged-main CI run 51675054999 both passed: 200 backend tests / 1 existing warning, frontend JavaScript syntax passed, and 21 frontend market-data tests passed.
- GET /api/v1/coins/top-market-cap-10000/status is now read-only. When ready, it returns the existing fresh snapshot through a non-blocking cache read; otherwise it only reports state.
- The frontend now explicitly POSTs to start refresh when a read-only status response is idle. Existing partial snapshot polling and failed-refresh retry behaviour are preserved.
- Direct Top 10,000 snapshot GET is now cache-only. With no fresh complete cache it returns HTTP 202, current refresh state and instructions; it does not synchronously fetch 100 pages.
- Added a cache accessor that does not wait for the adapter's long-held full-fetch lock, plus adapter, API and frontend regression tests.
- Post-merge audit confirmed only the intended adapter/API/frontend/test/documentation files changed. No provider, Render setting, secret, paid resource, schedule or production deployment changed.
- Next: protect force operations behind private-mode/admin authentication, add explicit process-local reset tests and lightweight metrics, and assess durable provider quotas. Per-client rate limits remain deferred until trusted Render proxy identity is verified.


## 2026-12-25 — shared global request-budget foundation

- Audited expensive route families and existing protections: CoinLore per-asset research cache; Binance Futures per-symbol cache/cooldown; 15-second shared analysis candle caches; CoinLore directory query cache; CoinPaprika Top 100 cache; explicit Top 10,000 and hourly refresh cooldowns.
- Per-client limits remain unsafe until the Render trusted-proxy chain is verified. Added a process-local global sliding-window budget per selected high-cost route family; it is shared across all visitors and does not inspect client IP or forwarded headers.
- Budget policy: coin research 6/minute; Binance Futures research 12/minute; single-timeframe, multi-timeframe, research summary and assistant market analysis share 30/minute; CoinLore directory search 60/minute; CoinPaprika Top 100 12/minute.
- Access control is intentionally outermost: in private mode, unauthenticated requests are rejected before they consume the shared request budget.
- HTTP 429 responses include Retry-After, RateLimit-Limit, RateLimit-Remaining and RateLimit-Reset. Health checks, Top 10,000 status polling/cache-only reads, and endpoints with their own cooldowns are excluded.
- Limitations: one visitor can exhaust a route budget for all visitors; counters reset on process restart/sleep and are not shared across multiple workers/instances. This is a coarse cost guard, not a durable provider quota or Basic-auth brute-force control.
- Exact-head CI and final diff audit required before merge. No paid infrastructure, provider credentials, Render settings or production deployment changed.


## 2026-12-25 — shared global request budgets merged and audited

- PR #61 merged to main as a63da10131946aa80dc4ed5e12a7550db1df1429.
- Exact PR-head run 51676064927 and merged-main run 51676188223 both passed: 205 backend tests / 1 existing warning, JavaScript syntax passed, and 22 frontend market-data tests passed.
- Added bounded process-local sliding-window budgets shared across all visitors for selected expensive route families: coin research 6/min; Binance Futures research 12/min; analysis candle family 30/min shared; CoinLore directory search 60/min; CoinPaprika Top 100 12/min.
- 429 responses include Retry-After and RateLimit headers. The frontend now includes the wait in API error messages.
- Access control is outermost so private-mode unauthenticated requests do not consume shared budgets. No client IP or forwarded header is used.
- Final audit confirms limitations are documented: budgets reset on restart/sleep, are not shared across multiple workers/instances, and a single visitor can exhaust the route allowance for everyone. They are not durable provider quotas or Basic-auth brute-force protection.
- No Render settings, secrets, paid services or production deployment changed.


## 2026-12-25 — continuation audit checkpoint

- Published `docs/research/CONTINUATION_AUDIT_2026-12-25.md` after inspecting current `main`, roadmap, backend security/request-budget code, CI and Render service state.
- Confirmed current main head at inspection: `be2d66a033477fec8efa1dcd664788627fcc1bb8`; exact-head CI run `51676380146` was still in progress. Previous verified main run `51676188223` passed 205 backend tests (one existing warning), frontend syntax and 22 frontend market-data tests.
- Render API latest live deploy remains `b59541ace443f72e92504773c18f96427c7bc421`; auto-deploy is disabled. Render logs show health endpoint HTTP 200 at 2026-12-24 22:08 UTC only; this is not market-feed verification.
- Found the separate Render static site is connected to `subediujwal/New-research` branch `website`, not this project's repository. Its intended role must be reconciled before changing it.
- Found `force=true` on hourly research can trigger expensive refreshes while access mode defaults to public; the route has a five-minute process-local cooldown but no private-mode gate. Next code task: protect forced regeneration and add authenticated/private plus public-denial tests.
- Request-budget metrics remain unfinished; the inspected main source has no `/api/v1/operations/request-budget` route. Continue with a private-only metrics design only after reviewing cost/privacy and test coverage.
- Remaining gates include analyst API integration, durable retention, accessible OHLCV table, selected-coin signal workflow, verified scheduled publishing, deployed route/feed/UI verification, access-model and provider-licensing resolution.
- No source code, Render settings, environment variables, secrets, paid resources, schedule, trading capability or production deployment changed during this audit. No production deploy is authorized.

## 2026-12-25 — Private request-budget metrics implementation

- Added cumulative allowed/rejected counters and current-window usage snapshots to `GlobalRequestBudgetMiddleware`.
- Added authenticated private-only `GET /api/v1/ops/request-budgets`; it returns 404 in public mode, is protected by the existing Basic-auth middleware in private mode, and sends `Cache-Control: no-store`.
- Metrics expose budget names, limits, windows, current-window accepted requests and cumulative allowed/rejected counts. No client IP or forwarded-header values are exposed.
- Added tests for counter values, sliding-window pruning, new middleware instance/reset behaviour, rule consistency, public-mode hiding and private-mode authentication.
- Exact branch-head CI run `51676704202` passed 211 backend tests / 1 existing warning, frontend JavaScript syntax and frontend market-data regressions.
- Next security task: protect hourly `force=true` behind private-mode authentication; current public mode still permits this expensive operation subject to its five-minute cooldown. The user has not changed Render access mode or chosen public/private release model.
- No Render settings, secrets, paid services, schedules, trading actions or production deployment changed.



## 2026-12-25 — Forced hourly research access guard (in progress)

- Current main already has private-only request-budget metrics from PR #64 at `2c6e327669f27d53cd5746bd91542058ae38e1d8`; no duplicate metrics endpoint or middleware was added.
- Remaining finding from the continuation audit: `GET /api/v1/research/hourly/latest?force=true` can trigger provider refresh while access mode defaults to public, subject only to a five-minute process-local cooldown.
- Inspected `app/web/app.js`: the dashboard refresh button calls the normal latest endpoint with a cache-busting timestamp and does not send `force=true`.
- On branch `feat/hourly-force-private-guard`, forced latest regeneration now requires `APP_ACCESS_MODE=private`; existing Basic-auth middleware authenticates the request. History remains read-only and is not gated by the force flag.
- Updated force-refresh tests to authenticate in private mode and added a public-mode denial test that verifies provider generation is not called.
- Corrected README's stale Top 10,000 status description: status GET is read-only and does not start provider work.
- Exact-head CI pending. No Render settings, environment variables, secrets, paid resources or production deployment changed.



## 2026-12-25 — Forced hourly refresh guard merged and audited

- PR #67 merged to main as `4f680236b7ba7463177fd88c4384b9f923444158`.
- Exact-head push CI run `51677397278` passed: 212 backend tests / 1 existing warning; frontend JavaScript syntax passed; 22 frontend market-data regressions passed.
- `GET /api/v1/research/hourly/latest?force=true` now requires `APP_ACCESS_MODE=private`; existing HTTP Basic middleware authenticates the request. The five-minute process-local cooldown remains.
- The history endpoint remains read-only; normal latest/history reads and the frontend refresh button are unchanged. The frontend does not send `force=true`.
- Corrected README Top 10,000 status documentation to reflect read-only status and no provider work.
- Dedicated audit: `docs/research/HOURLY_FORCE_REFRESH_ACCESS_AUDIT.md`.
- No Render access settings, secrets, paid services, or production deployment changed.


## 2026-12-25 — Render architecture correction and security/metrics verification

- Corrected `docs/research/CONTINUATION_AUDIT_2026-12-25.md`: `new-research-market-dashboard` is an intentional separate React/TypeScript Binance Futures site from `subediujwal/New-research` branch `website`; its frontend calls Binance public Futures REST directly and does not currently depend on `crypto-live-data-network-api`. The earlier source-mismatch finding is withdrawn.
- The `crypto-live-data-network-api` Render service remains behind its own GitHub main branch, but its integration role with the static dashboard is unconfirmed. Do not redeploy or repoint it without a concrete integration requirement.
- Current main contains the private-only forced hourly refresh guard (PR #67 / commit `4f680236b7ba7463177fd88c4384b9f923444158`) and private-only aggregate request-budget diagnostics at `GET /api/v1/ops/request-budgets` (commit `2c6e327669f27d53cd5746bd91542058ae38e1d8`). Public force requests return 403; public metrics requests return 404; private mode is protected by existing HTTP Basic middleware.
- Exact-head CI run `51677494187` passed on `4f680236b7ba7463177fd88c4384b9f923444158`: 212 backend tests / 1 existing Starlette deprecation warning, frontend JavaScript syntax and 22 frontend market-data regressions.
- Next: audit the Top 10,000 refresh POST and other expensive operations; continue bounded analyst API integration, durable history, accessible OHLCV, scheduled research publication and live dashboard verification. Production deployment remains gated by access model, provider licensing and explicit approval.



## 2026-12-25 — Expensive/forced operation audit complete

- Audited all POST/PUT/PATCH/DELETE route decorators and explicit force parameters in `app/main.py`.
- Only POST route is the public, user-triggered Top 10,000 refresh. Its adapter returns ready cache, coalesces concurrent requests into one background thread, and enforces the longer of the five-minute local retry cooldown and provider Retry-After cooldown after failure.
- CoinLore provider calls are serialized and paced at approximately one request per second. The API returns HTTP 429 with Retry-After while cooldown is active.
- GET status is read-only; snapshot GET is cache-only. Both are safe to poll/read without initiating provider work.
- The only force query is hourly latest research; it is now private-mode-only after PR #67.
- Existing tests cover explicit retry, in-progress single-flight, local cooldown, provider cooldown, ready-cache short-circuit and API Retry-After.
- Main CI run `51677612274` on `677b7be9cd8d0fc2e9e845dc7ad7ca098bea8653` passed: 212 backend tests / 1 warning, frontend syntax and 22 frontend regressions.
- Decision: no additional limiter or auth gate needed for the public Top 10,000 POST; preserve the UI workflow. Detailed report: `docs/research/EXPENSIVE_OPERATION_ACCESS_AUDIT_2026-12-25.md`.
- No Render settings, secrets, paid resources, or production deployment changed.



## 2026-12-25 — Architecture documentation consistency audit

- Found stale `docs/ARCHITECTURE.md` text claiming endpoint request budgets were still pending, despite merged PRs #61 and #64.
- Updated the architecture record to describe the actual shared process-local sliding-window budgets, 429/Retry-After and RateLimit headers, private-only `/api/v1/ops/request-budgets` metrics, and the private-mode guard on forced hourly regeneration.
- Preserved the distinction between process-local aggregate limits and still-deferred per-client limits; no unverified proxy identity is used.
- Current architecture still records that `app/analysis/analyst.py` contains a pure five-timeframe contract that is not yet wired into an API route. This is the next implementation priority.
- Main CI after PR #70: run `51677612274` passed 212 backend tests / 1 warning, frontend syntax and 22 frontend market-data tests.
- Documentation-only change; no production or Render changes.


## 2026-12-25 — Private five-timeframe analyst API

- Implemented `GET /api/v1/analysis/analyst/{symbol}` on `feat/analyst-api-integration` from current main.
- Reused the pure analyst contract, existing Binance candle cache, Binance recent trades, Bybit Spot recent trades and Coinbase recent trades.
- Added Bybit execution-time parsing and freshness validation using the official public recent-trade endpoint.
- Added private-mode-only access, HTTP Basic protection through existing middleware, and a separate shared process-local budget of 3 requests per 60 seconds.
- Added regression coverage for public denial, authentication, all five intervals, partial coverage, quote compatibility, cache reuse/fresh trade refresh, and Bybit trade validation.
- Exact-head CI `51679083015` passed: 224 backend tests, JavaScript syntax, and 22 frontend regressions (one existing warning).
- No deployment, Render configuration, secrets, paid resources or trading functionality changed. The static public website remains disconnected from this private-only endpoint.


## 2026-12-25 — Analyst API merge and post-merge verification

- Completed source review and merged PR #73 to main via squash commit 646d1f40bf55ab0708b415e46ee076a74f4ae024.
- PR-head CI 51679366438 passed on c1a8f50a17e88572132cda924bbfd2a3903e39c1.
- Post-merge main CI 51679469581 passed: 224 backend tests, frontend JavaScript syntax, and 22 frontend market-data regressions (one existing warning).
- Rechecked Render service configuration: Free plan, autoDeploy=no, autoDeployTrigger=off, branch main. No deployment occurred.
- The private-only endpoint is now in main; it is not yet connected to the separate public static website. Do not expose private Basic-auth credentials in browser code.
- No paid resources, secrets, exchange credentials, account endpoints or trading actions were added.


## 2026-12-25 — analyst provenance and quote-aware request follow-up

- Preserved per-timeframe exchange/source URL, latest completed candle close time, timestamp semantics, receipt time, completed-candle status and candle cache age.
- Added explicit source timestamp coverage and tests for complete/partial provenance.
- Avoided Coinbase USD calls for non-USD pairs; added a regression test for USD-quoted Coinbase selection.
- API remains private-only, request-budgeted, read-only and not deployed to Render.


## 2026-12-25 — production website and analyst API follow-up

- New Research static website is live at https://new-research-market-dashboard.onrender.com. The website branch feature release commit is 222706b062007a25b8e2f7d8e933aca6175bf2c0; latest docs/catalogue deploy is a7b17e5fd82be40707ac9c63eb519a3b4dab15df. Production workflow 51679316860 passed homepage and four-report catalogue smoke checks.
- Crypto Live Data API analyst PR #73 and provenance follow-up PR #74 are merged; main commit 45004ccfdf736ef5076b2f6d09f07d57a0282e13.
- Exact-head main CI 51680172675 passed 227 backend tests / 1 existing warning, frontend syntax and 22 frontend regressions.
- Analyst endpoint remains private-only and is not deployed to Render. Public New Research frontend does not call it.


## 2026-12-25 — Master checklist and next sequence

Created `docs/WEBSITE_COMPLETION_CHECKLIST.md` as the single durable source of truth for remaining website work. It records verified baseline features, the current CI failure and its correction, and ten sequential phases covering CI stabilization, route/data verification, global coin/profile coverage, source expansion, signal quality, historical validation, accessibility/mobile UX, scheduling/operations, security/licensing, and release verification. Future work must start at the first unchecked task, audit current source before edits, run tests after each task, and update both checklist and handoff.


## 2026-12-25 — Conditional market signals, source attribution and CI

- Added visible Binance Spot data attribution and official terms/license links to the signal workspace; explicitly limits the use to non-commercial research and requires a written license before commercial use.
- Verified the public conditional signal API and UI: 1h/4h/1d completed Binance Spot candles plus fresh event-time trade, strict same-venue/quote/freshness gates, BUY/SELL/HOLD output, entry/trigger/invalidation/targets/risk-reward/evidence score, and no order execution.
- CI run 51682404051 passed on commit 3e12cb93f3b007230d82cf46a8d9f91542781ff4: backend, frontend syntax and frontend regression suites.
- Source PR #75 remains separate from production deployment; provider/access P0 gates remain before release.


## 2026-12-25 — Exact-head research-first dashboard verification

- PR #75 head ab6cdd50b33f59cbdbc42180a67851bf98f4dfbe passed CI runs 51682557174 and 51682551765 (backend tests, frontend syntax, frontend market-data regressions).
- Top 10,000 directory UI is removed; Global Coin Search and individual profiles remain. Conditional 1h/4h/1d BUY/SELL/HOLD research workspace is added with shared 6/60s request budget and Binance source attribution/license links.
- Source PR is ready for merge after review. Production deployment remains separately gated by public/private access decision and CoinPaprika Free redistribution review.


## 2026-12-25 — Website stabilization and Futures provenance audit

- Verified PR #75 merge `0e824bc1812378bb3fa7cc7d148483065f5a7151` and exact-head CI `51682692783` success. Source checks: 89 unique HTML IDs; global search suggestions, Enter fallback, pagination, retry handling and new-tab profiles present; Top 10,000/Gainers/Losers UI and fetch paths absent; Top 100 retained.
- Audited public signal route: shared 6/60-second process-local budget, 15-second candle bundle cache, fresh trade request each time, same-venue completed 1h/4h/1d candle checks, timestamp/freshness gates and HOLD fallback. Bybit fallback cannot create a directional signal. Evidence score is not a probability. Tests cover major eligible/ineligible paths.
- Audited Futures research: shared 12/60-second route budget; 60-second per-key cache and same-key single-flight; 8-second per-upstream-call timeout; upstream cooldown; section provenance/freshness and server-time-based completed candle filtering.
- Corrected pre-request receipt timestamp in PR #77; merged as `a6ad9a0fa81254d55eb837ddc4e902c2ea29f8a8`. Exact PR-head CI `51683051986`: 243 backend tests passed / 1 existing warning; frontend syntax passed; 22 frontend market-data regressions passed.
- Remaining: Spot candle closure uses local clock rather than fetched Binance server time; no aggregate multi-timeframe deadline; restricted/malformed failure tests and permitted live endpoint checks remain. No production deployment.


## 2026-12-25 — Spot signal server-time integrity gate

- PR #78 merged to main as `114cd6e41735571da47e3386f5bf551af798af03`.
- Added a five-second process-local Binance Spot server-time cache and a server-time parameter for candle normalization. Multi-timeframe signal requests fetch one server-time reference and pass it to all three 1h/4h/1d candle calls.
- Each timeframe records its completion-time reference/timestamp. The signal builder only accepts `exchange_server_time`; local-clock fallback or a failed time endpoint produces HOLD rather than a directional scenario.
- Exact PR-head CI run `51683629862`: 249 backend tests passed / 1 existing warning, frontend JavaScript syntax passed, 22 frontend market-data regressions passed.
- Remaining: aggregate request deadline, malformed/restricted-provider regression coverage and permitted live endpoint verification. No production deployment.


## 2026-12-25 — Aggregate deadline for conditional signal candle collection

- PR #80 merged as `2469cdf6fea76aef9162cbd0cc694ba5f359691c`.
- The server-time plus 1h/4h/1d candle bundle now shares a 12-second aggregate deadline. Binance/Bybit requests receive only the remaining time; expired rows are explicitly unavailable and tagged `deadline_exceeded`.
- If no timeframe completes, the route returns 503 with per-timeframe deadline states. The fresh latest-trade event is requested after the candle bundle and is not counted inside this 12-second deadline.
- Exact PR-head CI run `51684280392`: 251 backend tests passed / 1 existing warning, frontend syntax passed, 22 frontend regressions passed.
- Remaining: malformed/restricted-provider regression coverage and permitted live endpoint checks. No production deployment.


## 2026-12-25 — Restricted-provider and malformed-source audit

- PR #81 merged as `65b5f401f37795a7fdc92dc5962993c528839b8c`. Binance Spot HTTP 403/418/429/451 stops further requests and never triggers Bybit fallback. Signal returns HOLD with restriction and upstream diagnostics. Spot 403/451 use a five-minute default shared cooldown.
- Binance Futures adapter stops remaining sections after HTTP 403/451 using shared cooldown; malformed JSON/response-shape sections remain unavailable rather than inferred. The Futures route preserves HTTP 451 if an exception reaches it.
- Added tests for server-time and candle HTTP restrictions, no alternate-provider fallback, Futures HTTP 451, malformed Futures JSON/shape and shared cooldown. Exact PR-head CI run `51685040168`: 261 backend tests / 1 existing warning; frontend syntax passed; 22 frontend regressions passed.
- PR #83 adds a focused malformed Binance Spot candle/mixed-venue HOLD API regression. Its first two Actions attempts failed before a runner was allocated (runner_id 0; no steps/logs); no test execution occurred. It remains open and unmerged pending a successful exact-head CI run.
- No regional restriction was bypassed, and no deployment/provider access/paid resource/secret/trading behavior changed.


## 2026-12-25 — Global Search provider-ID support (pending CI)

- Official CoinLore v2 reference distinguishes text `/search/` (name, symbol, slug, contract address; up to 20) from exact `/price/?ids=...` resolution for numeric IDs.
- PR #86 implements numeric ID search and tests name, ticker, slug, numeric provider ID, ambiguous ticker and zero-result behavior.
- Exact-head workflow `51685826741` failed before runner allocation (`runner_id=0`, no steps/logs); no test execution occurred. PR #86 remains open and unmerged pending a successful CI run.


## 2026-12-25 — Provider licence audit

- Reviewed official CoinPaprika pricing/API terms and CoinLore API v2 docs/Terms of Use. CoinPaprika Free is personal-use only and public redistribution requires Enterprise; CoinLore's API documentation says free with attribution, but its Terms of Use prohibit redistribution without express written consent.
- No paid plan was purchased or changed. Public display of these aggregated provider fields is not marked license-cleared. Written permission or a clearly licensed replacement is required before release.


## Coin Metrics Community alternative (research only)

Coin Metrics Community API is a possible non-commercial source for selected asset/network/reference-rate metrics. Its API documentation describes Community data as free for non-commercial use under a Creative Commons licence, and its public data archive identifies CC BY-NC 4.0. Coverage is metric/asset-specific, rate-limited, and not a drop-in replacement for broad market-cap rankings or live exchange candles. Do not switch providers until the website's non-commercial status and the exact metrics' Community availability are confirmed. References: https://github.com/coinmetrics/product-docs/blob/master/docs/access-our-data/api/README.md ; https://github.com/coinmetrics/data/blob/master/LICENSE.


## 2026-12-25 — Main-branch research audit and regression expansion

- Updated `docs/FRONTEND_AND_ANALYSIS.md` to reflect current main: Global Coin Search, Top 100, integrated Binance Spot Market Research & BUY/SELL Scenarios, and separate descriptive Futures research. Top 10,000 browser directory remains retired.
- Added `docs/research/BINANCE_FUTURES_RESEARCH_PROVENANCE_AUDIT_2026-12-25.md` and `docs/research/MARKET_SIGNAL_ELIGIBILITY_AUDIT_2026-12-25.md`.
- Futures adapter now recomputes section freshness and overall coverage on cache hits, rejects stale premiumIndex candle-finality fallback, preserves exact query URLs on errors, and records explicit finality reference. UI displays cache age, finality and upstream status.
- Added Spot signal unit tests for malformed candle timestamps, non-finite momentum, malformed trade price and insufficient candle sample; added handler-level HOLD tests for malformed provenance and stale trades.
- Existing main code already blocks Binance 403/418/429/451 fallback and bounds aggregate signal candle fetches.
- GitHub Actions runner allocation failed before steps (`runner_id=0`, no logs); newest tests remain unverified.
- Render API service remains on older live commit `b59541ace443f72e92504773c18f96427c7bc421`; auto-deploy disabled; no production deployment. Provider licensing for CoinPaprika/CoinLore and Binance-derived public research remains unresolved.


## 2026-12-25 — Latest exact-head CI runner check

- Main HEAD `d4cc25e1c3c0db96c39b2ecacf4e3b7fdf1a0fae`, workflow run `51686566903`, failed before runner assignment (`runner_id=0`, empty steps/logs). No tests executed. Do not interpret as a code-test failure or a passing result.


Latest main verification attempt: commit `998b54d9e32b6d1c2e549ade6c8a1fccf21adabe`, workflow `51686727211`; runner_id=0 and empty steps/logs. No tests executed.


## 2026-12-25 — Live website integration sequence

- Confirmed the actual website is subediujwal/New-research (Render static site), separate from the API repository. The API repository's packaged app/web frontend is not the production static site.
- Confirmed the static website has no Top 10,000 directory. It has a Top 10 Futures overview and Research Insights; keep those. Global Coin Search is being integrated separately in New-research PR #4.
- API PR #85 merged strict CORS to main (094985a14ff4256ab362757a46ea6ae0f69b70df). API PR #86 merged exact numeric CoinLore provider-ID search (dd95723f86477ec732d48e53777a7cb34afffdb1).
- API PR #85/#86 GitHub Actions jobs did not acquire a runner (runner_id=0; no steps). Treat as not executed, not as test failures or passes. Website PR #4 exact-head CI passed npm test and npm run build on b007761b0a843fa42a9c6e62040c91702258c312.
- API CORS and numeric search are merged but not deployed. Render API auto-deploy is disabled. User authorized deployment, but must confirm the Render workspace “My Workspace” before tool access/deploy.
- After confirmation, deploy API main, monitor live, smoke-test health, global search text/numeric ID, profile route and CORS preflight from production website origin. Then merge New-research PR #4 to trigger static-site deployment and verify live UI.
- No paid resources, plan changes, secrets, or order execution.


## 2026-12-25 — Owner clarification of project purpose

## Project purpose and non-commercial scope

Owner-confirmed purpose (2026-12-25): this project is non-commercial. It exists to provide ChatGPT with timely, source-attributed cryptocurrency market data so that analysis and research can use fresher evidence and avoid unsupported assumptions. It is not intended to sell data, provide a paid customer feed, execute trades, or operate as a commercial data-redistribution service. The owner has not authorized subscriptions or spending; use genuinely free sources and disclose limits.

This purpose does not make every provider's terms automatically permissive. Distinguish private/internal AI research use from data displayed or redistributed to the public. Confirm the intended exposure and each source's licence before enabling or claiming public redistribution rights. Treat exchange-origin data, aggregator-derived rankings, reference rates, and analytics as separate source classes with independent attribution, freshness, and licensing rules.

The owner clarified that the website exists to make live crypto data available to ChatGPT so its research and decisions can use fresher evidence. This does not mean trading is automated or that paid data services are authorized.
State correction: PR #86 was merged at `dd95723f86477ec732d48e53777a7cb34afffdb1`; numeric CoinLore provider-ID lookup is now present on main. PR #83 remains open. PR #88 remains draft and reports a GitHub billing/spending-limit issue preventing CI startup. Check current Actions allowance without incurring spend.
Coin Metrics Community is a limited non-commercial candidate. Official docs describe a free community subset without an API key and a 10-request-per-6-second sliding-window limit. Granular reference-rate history is limited; check each exact endpoint/metric and asset before use. Do not replace all sources or claim full coverage.


## Verification status correction — 2026-12-25

PR #86 is merged, but its exact-head workflow `51687850163` completed as failure with `runner_id=0`, an empty steps array, and no runner logs. Therefore the PR's automated tests did not execute in GitHub Actions; merging is not evidence of a green CI run. The numeric-ID implementation is present on `main`, but it still requires successful test execution after the Actions allowance/runner issue is resolved. PR #83 run `51685386492` and PR #88 run `51703277420` show the same no-runner/no-steps pattern. PR #88's author reports a GitHub billing or spending-limit block; verify account/repository Actions allowance without enabling paid spend. No test pass is claimed for these runs.



## 2026-12-25 takeover audit — progress record

- Audited PR #88 and continued implementation on `feat/signal-rejection-audit`; latest head `f8e1061d44578b9a31050b050a976050468346e3`. Changes cover candle close interval checks, private analyst server-time validation, Bybit cooldown, bounded request locks/cache waits, shared 12-second strict-signal deadline, source timestamp semantics, and regression tests. **Not verified by a full test run; PR remains draft.**
- Latest exact-head GitHub Actions run `51708020025` failed with no executed steps and no usable logs. Do not count it as a code test.
- PR #89 was not modified.
- Audited the live Render deployment: public React static site auto-deploys from `website`; API auto-deploy is disabled and deployed commit remains `b59541a`. No deployment was performed.
- Audited Hourly Analysis: workflow is manual-only; API hourly data/history are process-local; old UI wording implies a schedule that does not exist; latest archive is unavailable and five summary requests returned HTTP 503.
- Audited Technical Analysis: public analysis and hourly summary routes do not yet enforce exchange server-time candle finality/continuity; old UI uses unsafe direct `.toFixed()`; React engine does not validate candle continuity/interval close and uses different RSI/ATR smoothing from Python.
- Audited React Market: current table is Top 10 by quote volume; market-wide gainers/losers absent. Global Coin Search in PR #4 is a separate tab and must be moved inside Market.
- Next sequence: finish PR #88 test/review gate; then Technical Analysis; Hourly Analysis; true market-wide gainers/losers; Global Coin Search inside Market. Do not push to auto-deploy `website` branch, merge unverified code, pay for services, or deploy production without explicit authorization.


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

- PR #88 code head `d1e227647eef6f624214990586078b652911afb9` includes current main ancestry; GitHub reports mergeable=true. PR stays draft.
- PR description now distinguishes earlier-head author-reported test results from current-head verification.
- No Actions run was returned for the exact code head. Last observed prior-head run had no executed steps/logs.
- Isolated candle continuity/interval, analyst evidence eligibility and TTLCache timeout checks passed; not full repository tests.
- Full backend pytest, FastAPI integration, BUY/SELL/HOLD route verification, frontend checks and compile checks remain open.


## 2026-12-25 — Latest Task A CI result

- PR #88 code head `903fd727bdb916bf828913b0cba02d2cb2b8cf6e`.
- Exact-head Actions run `51709687389` failed before any steps; job had zero steps and no retrievable logs. The specific reason was not available for this run.
- Full backend pytest and FastAPI BUY/SELL/HOLD route integration remain unverified. Isolated candle continuity, analyst eligibility, cache timeout and Binance price-range checks passed; these are not repository tests.
- Signal builder now fails closed to HOLD whenever aggregate deadline flag is true.
- PR #88 remains draft; do not merge or deploy.


## 2026-12-25 latest Task A checkpoint

- Code head `91e08d081a9ba730de340be1b5a63d6d76bd5d07`; Binance server-time cache-lock waiting is now bounded by the caller's remaining deadline.
- Exact-head Actions run `51710218500` failed before any steps; zero steps and no retrievable logs.
- Isolated logic checks passed, but full repository pytest and FastAPI BUY/SELL/HOLD route integration remain unverified.
- PR #88 remains draft; no merge or production deploy.


## 2026-12-25 — Manual Render and CI continuation checkpoint

- Added `docs/research/MANUAL_CONTINUATION_AUDIT_2026-12-25.md` with the exact service, commit, workflow and PR evidence.
- Read-only Render logs show the deployed app process, root HTML, CSS, JS and health endpoint responding with HTTP 200. Health is process-only, not upstream market-data verification.
- Live deployment is still commit `b59541ace443f72e92504773c18f96427c7bc421`; main `31360f508b113958b7a7010fd2c3761efe1fe781` is 207 commits ahead. Render auto-deploy remains disabled and no deployment was initiated.
- Main and PR #88 Actions attempts show `runner_id=0` and empty steps. No workflow commands ran; do not treat these as code test results. No paid plan/billing change is authorized.
- PR #88 remains draft and unmerged. Manual source inspection confirms its bounded cache wait and request-deadline propagation, candle continuity checks and stricter exchange parsing, but none is a substitute for exact-head automated tests.
- Next gate: owner checks Actions allowance; then run full PR #88 tests, complete independent review, and only then consider merge. Production deployment remains separately gated.


## 2026-12-25 — Global Coin Search and Technical Analysis audit

- Confirmed the original site's Market section (section#markets) already contains Global Coin Search. It submits text or numeric provider-ID queries to GET /api/v1/coins, supports pagination and loading/empty/error states, shows symbol and provider ID, and opens research profiles in a separate tab by click or keyboard.
- Confirmed CoinLore adapter uses /search/ for text and /price/ for numeric IDs; search supports names, symbols, slugs and contract addresses. Existing backend/frontend tests cover text search, numeric ID, pagination and separate-tab navigation. Ambiguous ticker result selection still needs a dedicated test fixture.
- Traced Technical Analysis from loadAnalysis() to GET /api/v1/analysis/binance/{symbol}, _get_binance_analysis_payload(), BinanceSpotAdapter.get_klines() and analyze_candles(). Analysis filters unfinished candles, but get_klines is called without server_time_ms and therefore marks candle finality against local receipt time. API omits latest completed candle close/finality metadata; UI does not show source, cache or freshness metadata.
- PR #88 already includes candle continuity validation; avoid duplicating it. PR #88 remains draft/unmerged and exact-head CI is unverified.
- Audit report: docs/research/MARKET_SEARCH_AND_TECHNICAL_ANALYSIS_AUDIT_2026-12-25.md (commit ad892852af5aeac66654bc635343546ebc166914).
- No application code, paid resources, secrets or production configuration changed in this audit.


## 2026-12-25 — Homepage market dashboard implementation
- Owner asked to redesign the homepage using the supplied market-app references before other project work.
- Created `feat/homepage-market-dashboard-20261225` from main.
- Replaced the workspace intro with a dark market dashboard containing BTC/ETH Coinbase latest-trade cards, Top 100 leaders, Top 100-scoped gainers/losers and research shortcuts.
- Reused existing APIs only: `/api/v1/last-trade/coinbase/{BTC-USD,ETH-USD}` and `/api/v1/coins/top-market-cap`. The page does not claim total global market cap or use hardcoded prices. Movers are explicitly scoped to the returned Top 100 and are not exchange-verified trades.
- CSS theme is scoped to the homepage view; other research sections keep existing styles. Added responsive/mobile layouts and frontend regression tests.
- Automated test execution and browser validation are still pending; no test pass is claimed. No production merge/deployment.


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


## 2026-12-25 — Original homepage data-integrity follow-up (PR #100)
- Scope: correct homepage rendering on subediujwal/crypto-live-data-network, branch feat/homepage-market-dashboard-20261225.
- Finding: Number(null) converted unavailable 24h percentage changes into zero, causing a false 0.00% display and potentially misleading mover eligibility. Missing prices could similarly coerce to zero.
- Implementation: renderHomeMarketBoard() now parses nullable 24h changes explicitly, displays unavailable values as an em dash, excludes missing/empty/non-finite prices, and reuses the validated parser for mover filters and sorting.
- Regression coverage added for null 24h change, null price, stablecoin exclusion and expected positive/negative mover results.
- Commits: app logic 9298296aac658868201c5adb9505d1129c1eeaff; frontend test 41b008c9c2a8f442c2175f54c3d712b8b1513cba.
- Verification status: source-level review only. GitHub Actions runs 51763809552 and 51763802999 had zero executed steps (runner allocation failure); no automated tests ran. Attempted local clone was blocked by DNS/network resolution to github.com. Do not report tests as passed.
- Safety: no main merge, production deployment, new provider, paid resource, credential, or trading functionality.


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


## 2026-12-26 — Scanner verification integrity fixes (draft branch)

- Started from PR #136 head `263103c5e433a4adb3b2aa6b09a16d19bb4e5e88`; no changes were made to `main`.
- F1: final verification now independently refetches all three completed candle timeframes instead of reusing the deep-analysis bundle. The final report marks `fresh_candle_refetch=true`; unavailable intervals remain explicitly unavailable.
- F2: final-verification slots are selected only from ranked candidates with a bullish or bearish directional research bias. Neutral and unranked rows cannot consume one of the three slots.
- F3: each interval obtains an exchange-time reference with an explicit cache bypass. The Binance adapter's normal five-second server-time cache remains the default for other callers.
- F7: adapter-returned payload mappings are copied before replacing their candle list; the source payload is not modified.
- Added regression coverage in `tests/test_universe_api.py` for fresh verification refetch, per-interval fresh server-time references, payload immutability, and neutral-slot exclusion.
- Request-cost note: this change adds three candle requests and three fresh server-time requests per final-verified candidate, and changes the initial analysis pass to obtain a fresh server-time reference per interval. Integrated the private-only process budget from PR #137: both universe POST routes share a maximum of 2 requests per 300 seconds. This bounds repeated full scans; exact upstream request weights and live behavior still require CI and owner-authorized validation. Do not enable provider flags pending provider-use clearance.
- Tests have not yet run on this branch. GitHub Actions must validate the exact head; inspect failures before further changes.
- F4 momentum voting and F5 ranking-quality scoring remain unchanged. No provider access was enabled, no production deployment occurred, and no merge was performed.


## 2026-12-26 — Scanner CI recovery and provider-access review

- Reproduced the exact-head CI failure on PR #142: three universe-scan endpoint tests returned HTTP 429 because the scan and deep-analysis POST routes shared a process-wide allowance of only two requests per five minutes.
- Corrected the request budgets in `app/request_budget.py`: private universe screening is limited to 10 POST requests per minute; private deep analysis remains limited to two POST requests per five minutes. The rules now match their exact route paths and are tested independently.
- Added regression assertions for the separated budgets in `tests/test_request_budget.py`.
- Exact updated head `240c935bc98ea74065d95281065d04a1ce4f4c44` passed GitHub Actions run `51880528660`: frontend syntax, full backend pytest suite, and frontend market-data regressions all passed.
- PR #142 is now a consolidated draft against `main` so CI validates the complete scanner stack. It remains unmerged and undeployed.
- Render inspection: the API service `crypto-live-data-network-api` is not suspended and its current live deployment is still on `main` (commit `f36c456d9daba2ee373a981953fba6f6c0f85a5e`). Health-check requests returned HTTP 200 in Render logs. Render auto-deploy is disabled. The scanner branch is therefore not running in production.
- Provider review:
  - CoinLore's v2 API documentation describes a keyless API covering 15,000+ assets and says it is free with attribution. Its API FAQ says commercial use is allowed with a visible CoinLore attribution and recommends steady polling around one request per second. Its published history coverage is up to 365 days of daily OHLCV and only the most recent 24 hours of 30-minute/hourly prices; this is not sufficient by itself for the scanner's 200-candle 1h/4h/1d verification requirement. References: https://api.coinlore.com/api/v2/docs/ and https://dev.coinlore.com/cryptocurrency-data-api
  - Binance's API Market Data Terms, version 1.0 dated 4 December 2026, apply to datasets obtained from documented API endpoints. They specify CC BY-NC-SA 4.0, require attribution/share-alike for redistributed derivatives, prohibit commercial use without a separate licence, and prohibit hosting or exploiting derivative real-time/historical feeds. Do not enable Binance data for a public-facing feed until the project's precise non-commercial display/derivative use is reviewed and approved. Reference: https://bin.bnbstatic.com/static/cms/cg08ou2ak0tn7mcplvfg/file/357e770240217327e18cb0709bffb5012253c00efaa7b52eb96add4d2fdb99c9.pdf
  - CoinPaprika's current Free plan is explicitly personal-use only; showing data to customers requires an Enterprise redistribution agreement. Exclude it from the public-facing product unless the licence changes. References: https://coinpaprika.com/api/pricing and https://coinpaprika.com/api/licensing
  - Bybit's API terms prohibit repackaging/reselling Service Data and commercially exploiting APIs; do not treat its public market endpoints as permission to redistribute market data. Reference: https://www.bybitglobal.com/common-static/compliance/legal/BYBIT/df1923006718fbba8ba70d7d762b9866.pdf
  - Kraken documents unauthenticated public OHLC endpoints with up to 720 completed candles, making it a technically promising candidate for 1h/4h/1d candle depth. Its applicable redistribution/display rights still need a separate terms review before public production use. Reference: https://docs.kraken.com/exchange/guides/general/historical-data
- Both provider flags `BINANCE_DATA_ACCESS_ENABLED` and `UNIVERSE_SCAN_BINANCE_ENABLED` default to false in code. Keep them disabled until source rights and the live provider path are approved.
- No live 10,000-asset scan, verified production scanner result, merge, deployment, or automated trading is claimed.
- Next steps: complete a Kraken terms review; confirm CoinLore attribution and rate-safe catalogue pagination; run exact-head tests after any further code changes; obtain explicit owner authorization before merging/deploying; then perform a bounded, read-only smoke scan and report discovered, exchange-matched, liquid, candle-valid, analyzed, and final-verified counts separately.


## 2026-12-26 — DeepSeek final deliverables incorporated as repository contracts

- Added `docs/SCAN_JOB_MODEL.md`: SQLite-backed durable scan-job design, state transitions, bounded checkpoints, restart recovery, heartbeat, idempotency, proposed status endpoints, and required tests. This remains a design-only proposal pending the owner's explicit build/defer decision; no queue, schema migration, or worker was implemented.
- Added `docs/SCAN_COVERAGE_CONTRACT.md`: nine-stage funnel schema, definitions, provenance requirements, monotonicity invariant, signal-count reconciliation rules, and a regression-test pattern. It explicitly labels placeholder values as unmeasured; the current API does not yet emit all nine measured stages, so no coverage counts are invented.
- Added `docs/PRODUCTION_SCANNER_VERIFICATION.md`: pre-deploy gates, ordered post-deploy verification, hard stops, evidence capture, and issue #139 handoff rules. This is a checklist only; no production scan or deployment verification was performed.
- Updated README with scanner reliability/release-contract links and clarified F8 decision semantics against the actual implementation: top-level `decision.signal` is conditional research direction; top-level `signal_eligible` is currently false for every aggregate decision; candidate-level final verification is not a published eligible setup; execution remains disabled. The suggested `research_status="verified_setup"` contract was not adopted because the current API does not implement that status or allow eligible setups.
- PR #142 remains draft, unmerged, and undeployed. These documentation-only changes do not change the prior exact-head test result (343 backend tests passed; frontend syntax and market-data regressions passed on code/test commit `240c935bc98ea74065d95281065d04a1ce4f4c44`). The new documentation head has not had a new Actions run yet.
- Remaining owner decision: choose whether to implement durable SQLite scan jobs in this release or explicitly defer them and accept/document loss of in-flight synchronous scans on restart.


## 2026-12-26 — SQLite-backed scanner job implementation (draft)

- Owner approved building the durable scan-job system. Created a separate branch, `feat/durable-scan-jobs-20261226`, stacked on the scanner verification branch; PR #142 remains untouched.
- Repository inspection found no existing SQLite database or persistence layer. Added a dedicated standard-library SQLite store in `app/scan_jobs.py`; no Redis, Celery, paid service, exchange credentials, or order execution was added.
- Added private endpoints: `POST /api/v1/scanner/scan` (HTTP 202), `GET /api/v1/scanner/latest`, and `GET /api/v1/scanner/scans/{scan_id}`. Job creation is gated by private mode and both existing Binance provider flags. Provider flags remain disabled by default.
- Added unique idempotency keys, one-active-job protection, a bounded versioned checkpoint, heartbeat updates every 10 seconds, stale-job recovery after 60 seconds, a two-retry cap, and terminal-state updates guarded by `state='running'`.
- Added a private-only POST request budget for job creation (two requests per five minutes, allowing one idempotent retry), plus store, worker, API and request-budget tests.
- Important implementation limitation: current `analyze_market_universe` is a monolithic synchronous function. The worker checkpoints stage start and final result but cannot resume completed candidate batches; after a stale interruption it retries the full scan from the beginning. Do not describe this as mid-batch checkpoint resume.
- Render durability is not yet established. Default Render filesystems are ephemeral; the owner must configure `SCAN_JOB_DB_PATH` on an already-authorized persistent disk and verify it. No disk was created/attached, no paid resources were added, and no deployment was performed.
- Worker design assumes one process and one Render instance. Multiple instances are unsupported because no cross-process lease exists.
- Tests have been authored but not yet run in this environment. Exact-head GitHub Actions is required before considering this PR review-ready. No merge, provider enablement, live scan, or deployment has occurred.


- Follow-up hardening: refactored the shared analysis core so durable jobs checkpoint the discovered candidate snapshot and each completed deep-analysis candidate. Restart recovery now restores completed candidates and skips them; unfinished candidates are reprocessed, and final same-venue trade verification is rerun to guarantee fresh observations. Added regression tests for candidate-level resume and checkpoint preservation. This supersedes the earlier statement that every interrupted scan restarts from discovery.

- Additional recovery fix: startup-only stale detection could leave a just-interrupted job stuck if its last heartbeat was still younger than 60 seconds at startup. The worker now periodically checks stale jobs while idle, so the job is requeued once its heartbeat actually crosses the stale threshold. Added a regression test for this delayed-staleness case.

- Added `GET /api/v1/scanner/scans/{scan_id}/result` for authenticated retrieval of the bounded completed report; queued/running jobs return HTTP 409 and responses are marked no-store.
- Exact code/test head `6439286230fe843820b2d6e91523b8513e79ef59` passed GitHub Actions run #4408: **354 backend tests passed, 5 warnings**; frontend JavaScript syntax and market-data regression checks passed. Subsequent branch commits were documentation-only. The PR remains draft, unmerged and undeployed.


## 2026-12-26 — Homepage CI regressions corrected (PR #140 branch)

- Tightened the cache-busting regression: both stylesheet and JavaScript URLs must include a non-empty version value of at least eight hash-like characters; empty or malformed `?v=` values fail.
- The next exact-head Actions run showed backend tests passing but two frontend failures. One test asserted obsolete literal sort expressions despite the null-safe `changeOf` helper; the other exposed that the homepage's market-leaders container was never populated.
- Updated the frontend regression to assert the current null-safe sort expressions and restored rendering of the five highest-ranked provider-backed market leaders using the same escaped asset markup.
- This PR now includes a small homepage behavior fix as well as test maintenance. It remains draft until the new exact-head Actions run passes. No deployment or merge performed.


## 2026-12-26 — Coin detail drawer and verification continuation

- Continued from PR #145 branch `feat/coin-detail-drawer-20261226`; draft PR remains open and targets main.
- Implemented/fixed source-aware coin detail drawer, CoinPaprika-to-CoinLore identity resolution, conditional-signal fail-closed display, docs and CI coverage for the new JavaScript file.
- Exact identity review found that an exact ticker could still be accepted when the provider name did not match. Hardened resolution to require exact name and ticker when name is supplied; ambiguous or absent matches are rejected. Added focused Node regression tests.
- Prior exact-head CI (commit `1b1d3897dfde402280049c1b036c0f548e636a62`) completed successfully twice: 286 backend tests passed with one Starlette/httpx deprecation warning; 28 frontend regression tests passed; app.js and coin-detail.js syntax checks passed.
- Follow-up hardening/test head: `6a0464cf6d077e282e64da9bee65835a5eac904d`; CI pending at time of this note. Do not mark latest head green until its workflow completes.
- No merge, production deploy, paid resource, secret change, automated trading or order execution.
- Remaining: verify latest CI; browser/iPhone runtime checks; live endpoint freshness and response-shape verification; licensing clearance; then continue unchecked items in website completion checklist.


## 2026-12-26 — PR #145 exact-head CI verification

- Exact PR head `868988e35aceb654be657a0cda63d8433e38d8fc` passed both GitHub Actions runs `51893974617` and `51893970550`.
- Each run: app.js syntax OK; coin-detail.js syntax OK; backend `pytest -q`: 286 passed, 1 Starlette/httpx deprecation warning; frontend Node regressions: 30 passed, 0 failed.
- The new identity tests now prove exact name+ticker matching, mismatched-name rejection, ambiguous ticker-only rejection, and unique exact ticker use only if provider name is absent.
- Render service inspection confirms the deployed service remains on main with auto-deploy disabled; no deployment was initiated. Recent error and 5xx log queries returned empty. HTTP request/latency metrics were empty. Web retrieval of live health and market endpoints was inaccessible; live correctness remains unverified.
- PR #145 remains draft/open and requires browser/iPhone testing, live endpoint verification, licensing review and owner approval before merge/deploy.


## 2026-12-26 exact-head scanner verification

- PR #143 branch was reconciled with current main using merge commit 61d15659b5cbfae79ba71d07e4695287a994cf2e; current feature head before this documentation update is 94023d8c5ee5af7fd475594507468427b3957ecb.
- Both exact-head Actions runs 51895919891 and 51895914209 passed: 361 backend tests passed (5 deprecation warnings), 28 frontend regressions passed (0 failed), and app.js syntax validation passed.
- The scanner now emits measured nine-stage coverage, deduplicates candidates by asset identity, records complete final candle-refetch status, and applies no-store to all /api/v1/scanner responses.
- No live provider scan has been run; provider flags remain disabled. SQLite job state is not durable on Render Free's ephemeral filesystem without an owner-authorized persistent volume.
- The project repository is public; private memory storage remains blocked until a separate private repository is created by the owner. No secrets, paid resources, merge or deployment were created.


## Final exact-head CI checkpoint — 2026-12-26

- Latest documented scanner feature head: 74e4fe252f7d6265074b6f79d98927f711c5a99d.
- Actions runs 51896087946 and 51896083086 both passed: 361 backend tests passed, 5 non-blocking deprecation warnings; 28 frontend tests passed, 0 failed; app.js syntax check passed.
- The latest tested head includes the coverage contract, unique-asset deduplication, scan completion timestamps, fresh candle-refetch completeness, SQLite job-ID propagation, no-store middleware and the documentation updates.
- No real provider-backed 10,000-asset scan was run; provider flags remain disabled. SQLite durability still requires an authorized persistent volume. Private AI memory remains blocked until a separate private repo exists.


## 2026-12-26 — PR #155 main integration and whole-market scanner

- [x] Rebased scanner work onto the latest main containing merged PR #145; preserve coin-detail and Coin-vs-Bitcoin functionality.
- [x] Add Binance-native exchangeInfo + 24h ticker pair discovery independent of CoinLore catalogue APIs.
- [x] Exclude inactive/non-Spot/non-USDT markets, stablecoin bases, identifiable leveraged tokens, malformed symbols and duplicate markets.
- [x] Preserve missing-ticker pairs in the denominator with explicit unavailable metadata.
- [x] Analyze completed 15m, 1h, 4h and 1d candles; add exact timestamp-aligned BTC-relative strength and seven-factor 100-point scoring.
- [x] Process up to 1,000 pairs per job in sequential 500-pair batches with two workers and per-candidate checkpoints.
- [x] Add measured Binance-native coverage funnel and provider circuit breaker for HTTP 403/418/429/451.
- [x] Add mobile-responsive private scanner dashboard and active-job-only polling.
- [x] Exact-head CI passed on PR #155 commit ba5ac30be8d15c0603297f5e04c3209f477918c8: 441 backend tests, 28 frontend tests, coin-comparison regression and JavaScript syntax checks.
- [ ] Resolve provider terms and decide whether the hosted scanner is owner-private or publicly accessible.
- [ ] Perform a permitted live scan and verify actual eligible pair count and complete candle coverage.
- [ ] Complete historical walk-forward backtesting.
- [ ] Resolve Render Free SQLite restart durability; no paid infrastructure is authorized.
- [ ] Merge and deploy only after required checks, access-model decision and provider-use clearance.
- Merged PR: https://github.com/subediujwal/crypto-live-data-network/pull/155 (merge commit `bdacb0103db71be2f15f9b0dcfaf1eeb2bd9afd2`)
- Previous draft PR #143 is superseded by PR #155 and must not be merged.
- No live whole-market scan or production deployment has been verified.


## 2026-12-26 — PR #169 private Futures scan dashboard and chart integration

- Added a manual dashboard flow for the owner-gated USD-M Futures async scanner: bounded scan settings, start request, status polling only after user action, persisted checkpoint progress, completed-result fetch, and separate BUY / SELL / WAIT / unavailable labels.
- Integrated the internal Binance USD-M candlestick workspace into the same branch. Selecting a scan result opens the selected contract in a new tab using the existing `?futures=SYMBOL` deep link. The chart renders only the Futures candle section when its API status is explicitly `available`; source URL, source timestamp, age and valid/returned counts remain visible. Failed requests clear the prior chart.
- Extended frontend regression coverage for manual job initiation, bounded polling, checkpoint progress, non-invented pending states, available-only chart rendering and separate-tab contract links. Added CI syntax checking for `app/web/futures-scan-jobs.js`.
- Exact PR #169 head `27d3171aaa9b5b6a25f004c9c374a27ff353055b` passed Actions run [51916881591](https://github.com/subediujwal/crypto-live-data-network/actions/runs/51916881591) and pull-request run [51916886732](https://github.com/subediujwal/crypto-live-data-network/actions/runs/51916886732): 553 backend tests passed (5 warnings), 53 coin-comparison regressions passed (5 warnings), 46 frontend regressions passed (0 failed), and all three JavaScript syntax checks passed.
- Dependency audit: PRs #156, #157, #159, #161–#166 and #168 were confirmed open, unmerged, mergeable and backed by successful exact-head CI; the chain remains deliberately stacked from main through PR #169. PR #167 was closed as superseded because its chart changes are now included in PR #169. PR #169 remains draft/open.
- No scanner run or Binance provider request was made. `APP_ACCESS_MODE=private`, `BINANCE_USDM_FUTURES_SCAN_ENABLED` and `BINANCE_USDM_FUTURES_DATA_USE_CLEARED` still require owner-controlled production configuration; written Binance hosted-data clearance remains outstanding. CI fixtures do not prove live data availability, data-use permission or signal profitability.
- Known operational limitation remains: the SQLite job store is single-process and Render Free filesystem restarts/ephemeral storage can lose state. No paid resources or persistent volume were provisioned.
- Remaining before release: test authenticated browser/iPhone behavior; verify the owner-private route and async job lifecycle in a permitted environment; resolve written data-use clearance; then perform a permitted live scan with source/freshness/coverage verification. Merge and production deployment remain blocked pending explicit owner approval.


## 2026-12-26 — Private Futures scan HTTP integration test

- Added `tests/test_futures_scanner_job_integration.py` to exercise the actual FastAPI HTTP middleware/routes, SQLite `ScanJobStore`, and `ScanJobWorker` using a deterministic mocked scanner runner. The test never calls Binance.
- Verified unauthenticated and wrong-password POSTs return 401 without creating a job; authenticated submission returns 202; the running endpoint exposes the persisted 7/10 checkpoint; premature result access returns 409; the completed status and full result are retrievable with no-store headers; and the result remains explicitly non-live and non-trading.
- Added a separate authenticated HTTP test proving the data-use gate returns 503 with `live_scan_performed=false` before worker startup.
- The first CI attempt exposed a test callback assertion that incorrectly expected the worker's checkpoint callback to return a boolean, and shared scanner request-budget state leaking into the neighboring Spot job test. Fixed the test to treat the callback as a void function and isolate/restore the in-memory budget around these tests. Production rate-limit rules were not changed.
- Exact PR #169 head `6fea1b3905138ac2728615d9a31773049ed3b3db` passed GitHub Actions run [51918230048](https://github.com/subediujwal/crypto-live-data-network/actions/runs/51918230048): **555 backend tests passed (5 warnings)**, **53 coin-comparison tests passed (5 warnings)**, **46 frontend tests passed (0 failed)**, and JavaScript syntax checks passed.
- Read-only Render audit: the service remains on the `main` branch, Free plan, one instance, with automatic deploy disabled. Its latest live deploy still uses commit `f9eb57f43e5d62c8aa366a3bb8bc91fb812983d1`, not PR #169. The service-level environment-key listing returned no keys; linked environment-group keys are not included by that listing, so effective runtime secrets/flags were not inferred. No Render configuration, secret, or deployment was changed.
- Remaining: authenticated browser/iPhone validation after a permitted private deployment; confirm effective private-mode credentials and both Futures gates without exposing their values; written Binance data-use/hosting clearance; and permitted live-provider verification. The hosted scanner remains gated and unverified. Merge/deploy remain blocked pending owner authorization.


## 2026-12-26 — Private dashboard and Futures chart entry-path security

- Added an HTTP integration regression for the real private dashboard entry route `/?futures=BTCUSDT` and same-origin `/static/futures-scan-jobs.js` asset.
- Verified both return 401 with no-store headers without owner credentials; valid Basic credentials can load the dashboard and job script; the job script uses same-origin fetch credentials and does not write credentials to localStorage/sessionStorage. The process-health endpoint remains the only intentionally unauthenticated application endpoint.
- Exact head `e82738e52e7eefe4e4c0b4cc1a934724dba17e87` passed both push run [51919315070](https://github.com/subediujwal/crypto-live-data-network/actions/runs/51919315070) and PR run [51919319220](https://github.com/subediujwal/crypto-live-data-network/actions/runs/51919319220): **556 backend tests passed (5 warnings)**, **53 coin-comparison tests passed (5 warnings)**, **46 frontend tests passed (0 failed)**, and JavaScript syntax checks passed.
- This verifies server-side HTTP auth boundaries and static asset delivery in the test client, not a real iOS Safari interactive credential prompt or a deployed Render configuration. No live provider request was made; no production setting or deployment was changed.
- Remaining release blockers are unchanged: private browser/iPhone validation after an explicitly permitted private deployment, confirm effective owner-controlled flags without exposing secrets, written Binance hosted-data clearance, and permitted live-provider freshness/coverage verification.


### 2026-12-26 — Consolidated USD-M Futures dashboard integration (PR #173)
- Started branch `feat/consolidated-usdm-futures-dashboard-20261226` from the tested PR #169 head `59dd8d0662f2ae001d6a0e4adc63ae6863dec01f`, retaining its owner-authenticated chart deep links.
- Replaced the older standalone job panel and its separate JavaScript module with the richer single top-50/top-100 scanner panel from PR #170. This avoids two Futures scan controls and duplicate polling implementations.
- Integrated the manual POST + bounded status/result polling into the existing dashboard bundle; explicitly set browser fetch credentials to same-origin for authenticated GET and POST calls.
- Preserved the Futures-only candlestick renderer and chart deep links. Added new-tab chart links to BUY/SELL candidate and WAIT cards.
- Removed the obsolete standalone `futures-scan-jobs.js` asset and its syntax-check step. Updated frontend/HTTP integration tests to cover the single scanner panel, owner authentication, same-origin fetch, chart links and one main/nav/footer structure.
- Preserved chart and scanner styles and applied a new static asset cache-buster.
- Render read-only inspection on 2026-12-26 found the service on Free plan, one instance, linked to `main`, auto-deploy off, and no persistent disk in the service configuration response. Latest live commit: `f9eb57f43e5d62c8aa366a3bb8bc91fb812983d1`. The default SQLite job path `data/scan_jobs.sqlite3` is on the ephemeral filesystem; restart/redeploy persistence is not guaranteed. No paid resource, disk, setting, secret, env var or deploy changed.
- No Binance Futures provider request, merge or production deploy was performed. Written Binance data-use/hosting clearance remains outstanding.
- Exact-head verification on `58f45bed7417d68be15d9bc312a18da41a1d5e6d`: push CI [#51924571047](https://github.com/subediujwal/crypto-live-data-network/actions/runs/51924571047) and PR CI [#51924572820](https://github.com/subediujwal/crypto-live-data-network/actions/runs/51924572820) both **SUCCESS**. Backend suite: **557 passed, 5 warnings**; coin-comparison regressions: **53 passed, 5 warnings**; frontend market-data regressions: **45 passed, 0 failed**; JavaScript syntax checks passed for `app.js` and `coin-detail.js`.
- The latest frontend update adds representative WAIT and unavailable-symbol evidence lists alongside candidates, with chart links for each outcome. The latest CI covers this change.
- Next: run exact-head CI, resolve integration failures, then complete review of the stacked scanner and offline backtest branches. Keep provider gates disabled pending data-use clearance.


### 2026-12-26 — Visibility regression found during independent UI audit
- Manual CSS/navigation audit of PR #173 found that the global single-view rule hid every `main > .section` by default, but the allow-list did not include either `futures-market-scanner` or `futures-research`. The scanner and existing Futures research page could therefore remain invisible after their resource-menu navigation actions, despite the sections and handlers being present.
- Fixed the view allow-list to explicitly reveal both Futures sections when their matching `body[data-view]` is selected.
- Added frontend regression assertions for both selectors. This issue was not covered by the prior 45 passing frontend tests; rerun exact-head CI is required.
- No provider requests, environment changes, merge or deployment.

- Extended the same navigation audit to all resource-menu views. It found the existing Spot `market-scanner` was also omitted from the single-view CSS allow-list; added its selector and a regression assertion. The API Docs menu item is a documentation action rather than an in-page section and is intentionally not included in this visibility list.


### 2026-12-26 — Continuous Spot scanner cooldown-loop verification

- Scope confirmed: repository `subediujwal/crypto-live-data-network`; production Render API service `crypto-live-data-network-api` (`srv-dcme15bl550s738dak50`). Do not confuse it with the separate static site service or the retired `New-research` repository.
- Render reports the latest production deploy as live: commit `bebb6355be0e75ca32a111a3af92e9c910934be9`, PR #234 one-tap continuous scanner. Service remains Free, Singapore, branch `main`, with auto-deploy disabled.
- Added functional frontend regression tests in PR #242 for the actual one-shot timer controller: zero cooldown, 120-second cooldown and 900-second cooldown each wait the full provider cooldown plus 60 seconds before restarting; Stop cancels the pending automatic restart.
- The first exact-head CI run caught a test-harness cross-realm deep-equality assertion (not an application failure). The assertion was corrected to compare the callback count and its `automatic` flag directly.
- Final exact-head CI run `51979146485` passed: backend **651 passed, 6 skipped, 5 warnings**; frontend **47 passed, 0 failed**; JavaScript syntax and coin-comparison regression steps passed. Both new scanner-loop tests passed.
- PR #242 was squash-merged as `50c62faa7497e20ef2423e88b9bb3dfde21c23ab`. It changed tests only. No application code, provider flags, secrets, billing, or production deployment changed.
- Render's latest deploy event is successful and health checks returned HTTP 200. The filtered scanner request-log query returned no scanner requests; a separate Render log retrieval attempt returned HTTP 503. Direct web retrieval of the production API was inaccessible from this execution environment. Therefore **no live market scan or current provider candle coverage is verified**.
- Remaining release gates: provider-use/redistribution permission, a permitted live private scanner smoke test, owner access-model confirmation, mobile/browser verification, and durable SQLite storage (Render Free's default filesystem is ephemeral). Keep provider gates fail-closed; do not bypass 418/429/451 or enable paid resources.
- Next: verify a read-only scanner run from the owner's authenticated website session only after the applicable data-use permissions and provider flags are explicitly cleared; capture job ID, coverage, source timestamps and failure states. Do not deploy as part of this checkpoint.


### 2026-12-26 — Public-mode deployment and scanner-page verification

- Owner approved temporarily removing the website password. Render environment variable APP_ACCESS_MODE was changed from private to public; all other environment variables were preserved.
- Render deployment dep-dcnv77sipgvc73dqhkqg completed with status LIVE on commit e7a615ebee5a96481fd45292fd3000b4cf2aff2d (documentation-only checkpoint commit). This confirms the configuration deployment completed; the owner-provided iPhone screenshot is the observed page evidence.
- Screenshot shows the Market candle scanner interface and controls are visible, but it displays PRIVATE MODE REQUIRED and says automatic scanning is paused because access/provider availability is not ready. The screenshot does not show a successful scan or completed candle coverage.
- Code inspection confirms current main deliberately returns 404 for scanner cooldown, scan creation, latest-job and job-result routes unless APP_ACCESS_MODE=private. Scan creation additionally requires BINANCE_DATA_ACCESS_ENABLED=true and UNIVERSE_SCAN_BINANCE_ENABLED=true; current project policy keeps provider access disabled pending written hosted-data/AI-relay clearance. Therefore public website mode removes the password but also makes private scanner APIs unavailable. This is a design/access-mode conflict, not evidence that the scanner has completed a live scan.
- Do not switch the whole website back to private without owner approval. Do not remove provider-use gates or enable Binance merely to clear the page message. Next safe engineering task: design a separate, owner-authorized scanner access mechanism that can coexist with a public read-only dashboard, then test it without enabling provider requests. Live scanning remains blocked until provider clearance and release approval.
- Staging PR #241 (integration/main-preserving-provider-gates) remains draft and unmerged. Its latest exact-head CI comment reports backend 659 passed, 6 skipped, 5 warnings; coin-comparison 53 passed; frontend market-data 45 passed; JavaScript syntax passed; and database migration workflow passed. These are staging-branch tests, not production verification; provider flags remain false and no provider was probed.
- No production application code was changed or deployed in this checkpoint. No live scan is claimed.


### 2026-12-26 — Current-main auth, candle-integrity, and provider-gate consolidation

- Owner-only scanner authentication was implemented in draft PR #245. It separates public dashboard access from signed owner sessions for scanner/operations/research routes, keeps the password out of browser storage, and re-prompts after session expiry. Exact-head backend/frontend/JS and PostgreSQL workflows passed (test run 51983543546; migration run 51983543498). The PR remains draft and is not deployed.
- Strict research-summary candle validation was ported onto a branch from current main in draft PR #246. It checks exchange server time, candle completion, OHLCV validity, continuity, stale/future windows, and same-venue trade attribution; it refuses Binance 403/418/429/451 fallback to Bybit. Exact-head backend/frontend/JS and PostgreSQL workflows passed (run 51984738802; migration run 51984738845).
- Provider data-use clearance was ported onto the current-main candle-integrity branch in draft PR #247. It guards provider transports, adapter cache hits, and API response/cache routes for Binance Spot, Binance USD-M Futures, Bybit, Coinbase, Kraken, CoinGecko, CoinPaprika and CoinLore. Data-use clearance is independent from connectivity flags. Exact-head backend/frontend/JS, Futures backtest integration and PostgreSQL workflows passed on code commit 2fb9fad62e153be7fe9900e8c3c4a1f79b8d69ab (runs 51986629737, 51986629727 and 51986629667).
- PR #247 is stacked on PR #246; review/merge the candle-integrity base first, then the provider-policy layer. PR #245 is the separate owner-auth layer; resolve any overlapping main.py changes before merge.
- Earlier staging PRs #240 and #241 were closed as superseded by #247 to prevent duplicate integration paths. PR #121 remains a source branch for additional reliability/publisher work but is not safe to merge wholesale: it is 264 commits behind and 411 commits ahead of current main with conflicts in core files.
- All provider data-use clearance flags remain false in .env.example. This code does not create provider permission. No provider was probed or enabled.
- The previously approved production APP_ACCESS_MODE=public setting remains as recorded in the earlier checkpoint. Production still shows the public dashboard, while deployed main's scanner API returns PRIVATE MODE REQUIRED because separate owner-session auth has not yet been deployed. PR #245 addresses this design conflict but is not live.
- No additional Render settings, secrets, provider flags, or production deployments were changed during this checkpoint. No live scanner run or production market-data freshness is claimed.
- Overall engineering progress estimate: 68%. Release readiness remains lower because the three draft PRs are not merged, owner authentication is not deployed, provider-use permissions are unresolved, and a permitted live scan has not been verified.
- Next: finish cross-PR merge/conflict review; confirm the intended Render workspace before inspecting logs; only after owner approval and provider clearance, perform a read-only live scanner smoke test and capture job ID, source timestamps, candle coverage, and provider failure states. Do not deploy without explicit approval.


### 2026-12-26 — Consolidated current-main integration and exact-head verification

- Created the consolidated current-main draft PR #249: https://github.com/subediujwal/crypto-live-data-network/pull/249. It combines public-dashboard/owner-session scanner auth, strict research-summary candle integrity, and default-deny provider data-use gates in one branch.
- Owner authentication now includes signed 30-minute HttpOnly/Secure/SameSite=Strict sessions, login/logout/status routes, same-origin mutation checks, failed-login rate limiting, public dashboard access, and legacy site-wide Basic auth compatibility.
- Candle integrity includes server-time completion checks, OHLCV and continuity validation, stale/future-window rejection, completed-candle-only indicators, and no Binance 403/418/429/451 fallback to Bybit.
- Provider data-use enforcement covers eight providers at adapter transport, adapter/cache-return, and API response/cache layers. All clearance flags remain false by default; no provider permission is claimed.
- Code/test commit c014b1845c5dd26ce06c92e91671427c64ec8cd4 passed: 711 backend tests passed, 6 skipped, 5 warnings; 53 frontend market-data tests passed; JavaScript syntax and coin-comparison regressions passed (run 51988363912). The current PR head a58048c4d8feee0f4f5388f7f862e9ae02710c91, which only adds documentation/step-record updates, also passed Tests workflow 51988554902.
- PostgreSQL scan-job migration workflow passed on the immediately preceding code commit eea4229991662d42e20f2e0dc201efce63efb91a (run 51988251164); no migration files changed after that run. Futures backtest API integration passed on the carried provider/candle code (run 51986629727).
- PRs #240, #241, #245, #246, #247 and stale integration PR #248 were closed as superseded. PR #249 is the single active integration review path. PR #121 remains a legacy source branch for additional reliability/publisher work and must not be merged wholesale.
- The earlier owner-approved production APP_ACCESS_MODE=public setting remains unchanged. The new owner-auth code and provider gates are not deployed. SCANNER_OWNER_PASSWORD and SCANNER_SESSION_SECRET remain blank in .env.example; all provider-use flags remain false. No Render environment, secret, provider flag, or deployment was changed during this work.
- No live provider request, scanner run, or production freshness claim is made. Owner login alone does not enable provider access.
- Overall engineering progress estimate: 72%. Release readiness remains lower because PR #249 is draft/unmerged, owner secrets are not configured in Render, provider clearances are unresolved, and live production scanner verification has not been approved/performed.
- Next: complete final security review of PR #249, confirm the intended Render workspace before read-only log inspection, then obtain owner approval for any secret configuration/provider permission changes and run a read-only live scanner smoke test. Do not deploy without explicit approval.


### 2026-12-26 — Public-repository exposure spot-check

- GitHub metadata reports this repository is currently public. No repository-visibility change was made.
- A limited default-branch pattern check found no matches for common private-key/API-token markers (BEGIN PRIVATE KEY, ghp_, github_pat_, AKIA, sk_live_, xoxb-) or direct DATABASE_URL=/APP_ACCESS_PASSWORD= assignments.
- `.env`, `.env.production`, and `.env.local` are not tracked on main; `.gitignore` excludes `.env*` except `.env.example`.
- This is not a complete secret-scanning or git-history audit and does not prove that no credentials were ever committed. Do not publish real credentials; rotate any value that may have been exposed.
- The existing public dashboard setting is separate from repository visibility. Confirm whether the intended state is a public dashboard with a private GitHub repository before changing either.


### 2026-12-26 — Binance cooldown and scanner auto-loop audit

- The current-main Binance adapter parses Retry-After as seconds or an HTTP date and persists provider cooldown state through the scan-job store, so a Render restart does not simply erase the cooldown.
- When Retry-After is absent, conservative defaults are 120 seconds for HTTP 418, 60 seconds for 429, and 300 seconds for 403/451. Requests are suppressed while a provider cooldown is active.
- The scanner's opt-in automatic loop waits until the provider cooldown ends plus an additional 60-second safety buffer, has a Stop control, and pauses rather than retrying when cooldown state cannot be verified.
- This is source/test-verified in the current integration branch; no live Binance request or production cooldown timing was tested. These are retry-safety controls, not a guarantee that Binance will unblock the Render IP.



### 2026-12-27 — Consolidated PR verification and production acceptance audit

- Re-checked the authoritative repository and active integration: `subediujwal/crypto-live-data-network`, draft PR #249, head `a443743b119c156fc07af4784e63b8f25ea84407`, base `main` at `109a3bee1a2bb65d5be63f56acc4e94d8b6a1c40`.
- GitHub reports all three check-runs attached to the exact PR head as completed/success: `test`, `migrate`, and `test`. The full code/test run on `c014b1845c5dd26ce06c92e91671427c64ec8cd4` passed 711 backend tests (6 skipped, 5 warnings), 53 frontend market-data tests, JavaScript syntax, and coin-comparison regressions. The PostgreSQL migration workflow passed on `eea4229991662d42e20f2e0dc201efce63efb91a`; no migration files changed afterward.
- Compared the exact full-test commit to the current PR head: five commits ahead, with only `README.md` and `docs/PROJECT_STEP_RECORD.md` changed. This confirms the current-head delta after the full code/test run is documentation-only.
- Updated Issue #120 with this checkpoint, the current PR identity, exact CI evidence, and explicit remaining acceptance criteria. The previous concern about the shared summary cache requiring both Binance and Bybit clearance was withdrawn after confirming the existing test deliberately protects a cache that may contain either venue.
- Reaffirmed the production boundary: PR #249 remains draft/unmerged; no Render settings, secrets, provider flags, or production deployment were changed. The owner has not yet approved the pending read-only Render inspection. Provider data-use clearance remains false by default; no written hosted-use clearance or permitted Render-origin live scan is verified.
- The repository's earlier evidence notes that Bybit's restricted-jurisdiction notice excluded Singapore while the Render service was located in Singapore. Do not enable Bybit based only on public endpoint availability; obtain written provider clearance for the actual service region and ChatGPT-facing use, or identify a provider with compatible terms.
- Acceptance remains blocked on owner-approved Render inspection, provider permission, fresh completed candles plus same-venue recent trades, scanner/UI smoke tests, and explicit approval before merge/deployment. Green CI is not production readiness.
- Overall engineering progress estimate: **80%**. This estimate reflects the consolidated code path, exact-head checks, documentation audit, and incident handoff. Release readiness is materially lower until the production acceptance gates above are satisfied.
- Next: complete the final code-path/security review and test-evidence audit. Do not select a Render workspace, change secrets/settings, enable a provider, merge, or deploy without the owner's explicit approval.

### 2026-12-27 — Production scanner 404 root-cause confirmation

- Inspected Render service metadata for `crypto-live-data-network-api`: service is active, Free plan, branch `main`, auto-deploy disabled, and the live deployment is commit `e7a615ebee5a96481fd45292fd3000b4cf2aff2d` (deploy `dep-dcnv77sipgvc73dqhkqg`). Render service settings last updated 2026-12-26T17:05:10Z.
- Compared the deployed commit with current `main`: current main is only one documentation commit ahead; the application source is the same.
- Confirmed the production 404 root cause in deployed `app/main.py`: `POST /api/v1/scanner/scan` is registered, but the handler explicitly raises HTTP 404 whenever `APP_ACCESS_MODE != private`. Production is intentionally configured for public dashboard access, so scanner requests are hidden as 404 despite the route existing. This is an authorization/configuration mismatch, not a missing route or a frontend URL typo.
- The active consolidated PR #249 removes the direct private-mode-only route gate and replaces it with central owner-session authorization while preserving public dashboard access and provider-clearance checks. Its middleware tests cover anonymous denial, valid owner cookie reaching the handler, same-origin mutation protection, and the independent provider-access denial. The code path is present in the PR branch but is not deployed.
- The PR branch owner-auth contract requires `SCANNER_OWNER_PASSWORD` and `SCANNER_SESSION_SECRET` to be configured securely in Render. If absent/weak, the auth status endpoint reports unavailable configuration (503); do not invent credentials or write them into the repository. Provider clearance flags remain default-deny and independent from owner login.
- Render application logs around the prior 404 show the scanner POST returning 404 while health checks return 200. A filtered Render request-log query did not return separate request records; the application log lines are the retained evidence.
- No Render environment values/secrets, provider flags, deploys, repository visibility, or production data requests were changed. PR #249 remains open/unmerged; no live scanner or provider-data success is claimed.
- Next release gates: review/merge PR #249 only after exact-head checks; owner configures scanner secrets in Render; provider-use permission must be documented and explicitly enabled separately; then obtain explicit deployment approval and run an authenticated read-only smoke test. Render Free's ephemeral filesystem means SQLite cooldown state is not guaranteed across instance restart/redeploy.
- Overall engineering progress estimate remains **80% implementation**; production scanner readiness is blocked by the confirmed auth-mode mismatch until PR #249 is integrated, owner secrets are configured, and permitted provider access is available.

## 2026-12-27 — PR #249 follow-up fixes from independent audit

- Verified and corrected four reported issues: Spot scan results incorrectly gated on both Spot and Futures clearance; public-mode scan POST budgets were skipped; automatic scanning retried after HTTP 451 provider-policy denial; and concurrent login attempts could pass a check-before-record rate limiter.
- Result retrieval now checks clearance for the saved job's actual scanner type. Spot requires Spot clearance only; USD-M Futures requires Futures clearance only; unknown scanner types fail closed. HTTP 451 remains default-deny and reports that no upstream request was made.
- Scanner POST request budgets now apply in both public-dashboard and private Basic-auth modes while owner-session authorization remains separate. Spot/Futures budgets remain independent.
- Automatic scan now stops on HTTP 451 and uses the shared error presentation rather than labeling every 404 as private-mode-required.
- Login attempts are atomically reserved under the process lock before password verification. This closes the in-process concurrent-check race; the limiter remains process-local and needs proxy/multi-instance validation.
- Added tests for Spot-only result retrieval, venue-specific clearance, public-mode request budgets, actual frontend error handling, and concurrent login throttling.
- Follow-up problem report: `docs/PROBLEM_REPORT_PR249_FOLLOWUP_AUDIT_2026-12-27.md`.
- Exact-head GitHub Actions passed for code commit `726733b7145618698bc5dcba6ae8b8343cb6e4a2`: backend, frontend market-data, JavaScript syntax, coin-comparison, PostgreSQL migrations, outage/concurrency, schema/constraint, and idempotent-rerun checks all succeeded (test run `52015623802`; migration run `52015623818`). An earlier frontend test-only assertion failure was corrected before this passing exact-head run. No local full-suite run is claimed. No merge, deployment, Render configuration, secret, provider flag, or live provider scan was changed.
- Overall engineering estimate remains **80% implementation** until exact-head CI, browser acceptance, production owner configuration, written provider clearance, and read-only live smoke test are complete.


## 2026-12-27 — PR #249 merged and deployed to Render

- Owner explicitly instructed: “Complete it and deploy.” PR #249 was marked ready for review and squash-merged after exact-head CI succeeded.
- Merge commit: `d9e4979a7b241d9bd3fe170da0da7630ca129727`; PR #249 is closed/merged.
- Render service: `crypto-live-data-network-api`, `srv-dcme15bl550s738dak50`, Free plan, Singapore, branch `main`, auto-deploy remains disabled.
- Manually triggered deploy `dep-dco4u3rtqb8s73enbdvg` for the exact merge commit. Render reported status `live`; build succeeded.
- Production runtime evidence: application startup completed, Uvicorn bound to `0.0.0.0:10000`, configured health endpoint `GET /api/v1/health` returned HTTP 200 twice, and public dashboard `GET /` returned HTTP 200. No Render error-level logs were returned for the deployment window.
- No provider access/clearance flags or secrets were changed. All provider-use gates remain default-deny; no live market-data scan or fresh signal is claimed.
- Direct service environment-key listing still shows only `APP_ACCESS_MODE`, legacy access credentials, `BINANCE_DATA_ACCESS_ENABLED`, and `UNIVERSE_SCAN_BINANCE_ENABLED`. Render's direct listing omits linked environment-group values, so presence of `SCANNER_OWNER_PASSWORD` and `SCANNER_SESSION_SECRET` remains unverified. Owner must verify both in the Dashboard without sharing values; missing/weak values make owner-auth routes fail closed with 503.
- Render Free's filesystem remains ephemeral. Automatic scanner loop remains gated on confirmed durable cooldown storage; provider access remains disabled pending written permission.
- Direct outbound HTTP probing from this execution environment was unavailable (DNS resolution failed); production smoke evidence is therefore Render's successful health-check and root-request logs, not a full authenticated browser/API acceptance.
- No production settings, secret values, provider flags, plan, or auto-deploy settings were modified. No automated trading is enabled.
- Release status: **code merged and deployed; public app health verified; owner-auth secret verification, browser/mobile acceptance, provider permission, and live-provider scanner acceptance remain outstanding.** Do not mark the overall project 100% until these checks pass.


### 2026-12-27 — Kraken API terms follow-up
- Reviewed Kraken's official API introduction, Global Terms §8, Exchange API overview, protocol comparison, and WebSocket FAQ.
- Confirmed Kraken documents public unauthenticated Spot and Derivatives market-data endpoints. The API introduction says prior permission is required for certain uses, including non-personal commercial use of publicly accessible market data, and directs requests to marketdata@kraken.com. Global Terms §8 limits use of Kraken content to the user's own benefit and requires prior permission for other purposes.
- Interpretation: these documents do not establish that this exact non-commercial hosted ChatGPT-facing use is automatically prohibited or automatically permitted. Obtain written clarification describing the service, audience/access model, derived analytics, and data supplied to ChatGPT before enabling Kraken.
- Updated `docs/PROVIDER_DATA_USE_POLICY.md` in commit `26eb058a1a6a3d1b1ef5fceb33f4ddc1581e5f3d`; fetched the file again and verified the section is present.
- No Kraken adapter or provider flag changed; no live Render request, test run, merge, or deployment. No provider is confirmed as a working, cleared source from production.
- Next: seek Kraken's written clarification; if permission covers the use, implement a default-deny, source-isolated Kraken adapter with Spot/Derivatives provenance, completed-candle and same-venue trade freshness validation, bounded budgets, and deterministic tests before any approved live probe.


### 2026-12-27 — Free aggregator licensing review
- Reviewed official CoinPaprika licensing page and API Terms. Free Keyless is scoped to personal use; customer-facing redistribution is assigned to Enterprise; Free API integration/development rights do not establish permission to redistribute the data through this hosted product. Attribution is required.
- Reviewed current CoinGecko licensing guidance. Free Demo/keyless access does not include public display commercial rights; public display requires a paid plan and redistribution requires custom rights. Paid options are outside the owner's no-paid-services constraint.
- Updated `docs/PROVIDER_DATA_USE_POLICY.md` in commit `13b229fd2b045afe383cfc4af6a01f447ac18b24`; re-fetched and verified the new section.
- Added findings to Issue #122. No adapter, provider flag, live request, test run, merge or production deployment.
- Conclusion: no reviewed provider is currently confirmed both free and licensed for the project's public hosted/ChatGPT-facing data delivery. Continue with written permission requests or locate a provider whose free license expressly covers the exact use; keep source gates default-deny.
