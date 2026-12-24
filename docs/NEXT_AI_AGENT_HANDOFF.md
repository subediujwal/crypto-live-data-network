# Next AI Agent Handoff — Crypto Live Data Network

Last updated: 2026-12-24 19:12 NPT

This is the current task handoff for the next ChatGPT, Claude, or other AI coding agent. Read this before doing more work. The durable project rules remain in `CLAUDE.md` and `docs/PROJECT_STEP_RECORD.md`; this file adds the latest branch/PR state and the exact next actions.

## Repository and production

- Repository: https://github.com/subediujwal/crypto-live-data-network
- Production dashboard/API: https://crypto-live-data-network-api.onrender.com
- Current working feature branch: `feat/primary-analysis-signal-strip`
- Current PR: https://github.com/subediujwal/crypto-live-data-network/pull/4
- PR #4 latest known head before this handoff: `07a26c7e2629b56cdd3d6bd279e427d29deed2a2`
- PR #4 is stacked on PR #2. PR #2 must be reviewed/merged before PR #4 can be cleanly integrated.
- PR #2: https://github.com/subediujwal/crypto-live-data-network/pull/2
- PR #2 latest known head: `314df62a8b741d4290afb830c9b29d51ca161314`
- Do not assume these SHAs are still current; inspect GitHub before every operation.

## Owner's objective

Build a professional, dependable, source-aware cryptocurrency market-data and research platform. The owner wants AI agents to collaborate through the same repository and leave clear durable handoffs. The intended dashboard hierarchy is:

1. Coin search at the top.
2. Selected coin research/signal snapshot directly below search.
3. Selected coin name, symbol, exchange/venue and key metadata.
4. Visible candlestick chart with 15m, 1h, 4h, 6h and 1d timeframes.
5. Remaining analytics, workspaces and research details below.

Prioritize correct market data, provenance, freshness, transparent uncertainty and reproducible research over cosmetic polish or unsupported predictions.

## Latest engineering state

### PR #2 — missing market values / search-first dashboard base
- Open at the time of this note.
- CI passed on head `314df62a8b741d4290afb830c9b29d51ca161314`: backend **163 passed, 1 warning**; frontend syntax check passed and **2 frontend tests passed**.
- Contains the search-first layout and workflow branch-filter adjustments required for stacked PR CI.
- Review PR and its dependency/base before merging.

### PR #4 — selected coin analysis and four-hour workflow repair
- Open at the time of this note; stacked on PR #2.
- Adds selected-coin research snapshot after search, automatic analyst report loading on initial page/coin selection, request-ID protection against stale responses, evidence/data-quality/timeframe/source metadata, and a fix for workflow installation from `pyproject.toml` instead of a nonexistent `requirements.txt`.
- Code/test head `0820ac8de0f79c05e02fd1313a2809795a167270` passed CI:
  - Backend: **164 passed, 1 warning**.
  - Frontend: JavaScript syntax check passed; **2 passed, 0 failed**.
- Latest known handoff/audit commit: `07a26c7e2629b56cdd3d6bd279e427d29deed2a2`. The later change was documentation-only; do not claim a new test run for that docs-only head unless you verify it.
- Existing Python warning is the Starlette TestClient/httpx deprecation notice.

### Production and chart status
- Render service `crypto-live-data-network-api` is on Free plan, Singapore region, one instance. Auto-deploy is OFF; health path `/api/v1/health`.
- Latest known live deployment commit: `6f2d2b91ae054a43128f37521ead7be8e4eb2aff`.
- Production source does not contain `id="quick-search"`; PR #2 branch does. The new layout is therefore not yet in production.
- Render metadata/log/metrics were inspected read-only. No app error or 5xx request logs were returned in the inspected windows; this does not prove provider or endpoint health.
- Direct HTTP/browser inspection was unavailable in the prior session. Live candle payloads, API response freshness, browser console/network trace, chart canvas size/rendering and mobile layout remain **NOT VERIFIED**.
- Do not diagnose the candle/chart failure from the layout mismatch alone.

### Background signal scanner
- Four-hour workflow install command defect fixed and CI-tested in PR #4.
- Recurring schedule remains disabled behind `SIGNALS_SCHEDULE_ENABLED`.
- Scheduled job has not been manually dispatched/verified. Render archive token and archive branch connectivity remain unverified.
- Do not enable recurring runs until free GitHub Actions allowance/usage and archive configuration are checked.

## Immediate next actions for the next AI agent

1. Re-read `CLAUDE.md`, `README.md`, `docs/PROJECT_STEP_RECORD.md`, and relevant API/data-contract/frontend/roadmap documentation. Note that `docs/AI_AGENT_MANDATE.md` was not found at the time of this handoff; do not assume it exists. Treat `CLAUDE.md` and the project step record as the authoritative instructions unless a newer mandate is added.
2. Refresh PR #2 and PR #4 metadata, branch SHAs, reviews, checks and mergeability. Preserve the dependency order: PR #2 first, then PR #4.
3. Inspect chart lifecycle code end-to-end before editing: candle request → response parsing/validation → timeframe mapping → chart data conversion → chart initialization/update/resize. Identify a concrete defect and add a regression test; avoid speculative UI-only changes.
4. Obtain real browser evidence if possible: BTCUSDT 1h candles, API status/body, console errors, network failures, chart container/canvas dimensions and mobile viewport. Record exact timestamp, provider, venue and freshness. If browser access is unavailable, state that clearly and leave it NOT VERIFIED.
5. Continue API contract/provider/freshness audit and fix the highest-risk proven issue with a small PR and tests.
6. Keep `docs/PROJECT_STEP_RECORD.md` updated after each meaningful task. Include commit SHA, files, exact test results, unresolved blockers, and next step. Add a short entry to this handoff when PR/deployment state materially changes.
7. Do not deploy unless the owner explicitly authorizes a production deployment. Render auto-deploy is off, and merging to `main` alone will not publish the new version.

## Non-negotiable safety and operating rules

- No spending, paid services, subscriptions, upgrades, purchases, paid databases or recurring costs without explicit owner approval. Prefer genuinely free tiers and disclose limits, sleep/expiry, quotas, persistence and reliability risks.
- No automated trading, order placement or execution.
- Never request, expose, commit or log exchange API secrets. Public market-data endpoints only.
- Keep venue data separate. Never silently blend Binance/Coinbase/other venues.
- Never call stale, cached, estimated, fallback or unavailable data live/verified. Show source, venue, event/observation time, retrieval time, timeframe, freshness, coverage and degraded/error status where relevant.
- Missing values must remain missing, never be silently replaced with zero.
- A healthy process or health endpoint does not prove market feeds are healthy.
- Respect provider rate limits, cooldowns, timeouts and backoff.
- Preserve existing functionality, branches and records. Avoid destructive changes and unreviewed merges.
- Do not claim tests, live checks, browser checks or deployments that were not actually performed.

## Handoff format required from every AI agent

At the end of each work session, update `docs/PROJECT_STEP_RECORD.md` and report:
- What changed and why.
- Branch, commit SHA and PR link.
- Exact tests/checks and pass/fail counts.
- What is VERIFIED vs NOT VERIFIED vs BLOCKED/DEGRADED.
- Whether production was changed/deployed (normally no).
- The next concrete task for the next AI agent.

Do not leave the next agent with only a chat message. The repository is the durable shared memory.


## 2026-12-24 19:12 NPT — second production data investigation

- Owner supplied a second external technical investigation. Treat it as a diagnostic proposal, not a verified root-cause report.
- Primary confirmed source-level blocker: production/main JavaScript registers a click listener on a missing `#refresh` element and throws before startup loaders. PR #4 guards the optional element. Verify exact current source and PR status before acting.
- Existing backend already has Binance `/api/v1/candles/{symbol}`, Binance public-data host `data-api.binance.vision`, normalized candle objects, ascending timestamp validation, indicator analysis and global market endpoint. Do not duplicate routes or copy raw Binance positional arrays into frontend without checking the existing contract.
- Current backend uses `urllib` with a 5-second default timeout; process health does not test upstream providers. Bybit/Kraken currently lack candle parity. Frontend chart is custom canvas.
- First diagnostic milestone: prove existing Binance BTCUSDT 1h candle flow from provider to backend to browser. Inspect the actual OpenAPI schema/route parameters first. Candidate checks: `/api/v1/health`, `/api/v1/candles/BTCUSDT?interval=1h&limit=5`, `/api/v1/last-trade/binance/BTCUSDT`, and `/api/v1/analysis/binance/BTCUSDT?interval=1h&limit=100`; adjust only after checking current schemas.
- Separate process health from cached/controlled provider diagnostics. Check Bybit `retCode` and Kraken `error` payload semantics in adapters/tests before changes. Keep provider hypotheses (egress, DNS, cold start, CORS, timeout, response mismatch, rate limits) unconfirmed until isolated by evidence.
- PR #4 code/test head: `c40a0a769bb26f4b89e31d29250b3874393b08db`; backend and frontend Actions completed successfully for this SHA. PR #4 remains open/stacked on PR #2; inspect fresh state before merge.
- Live provider connectivity, production candle response, browser Network/Console, CORS, cold-start timing and chart rendering remain NOT VERIFIED. No production deployment or Render configuration change.
- Next: inspect PR #2 diff; integrate in dependency order; obtain explicit deployment authorization separately; then perform the end-to-end Binance 1h verification and append exact evidence to `docs/PROJECT_STEP_RECORD.md`.


## New owner request — OKX source (2026-12-24)
- Owner requested adding OKX as an additional market-data source.
- Read `docs/OKX_INTEGRATION_RESEARCH.md` before implementing.
- Research is based on official OKX API v5 documentation. Public market-data endpoints need no authentication. Key implementation details: API-level `code == "0"` validation, native instrument IDs such as `BTC-USDT`, candle rows `[ts,o,h,l,c,vol,volCcy,volCcyQuote,confirm]`, milliseconds timestamps, and `confirm=1` for closed candles.
- Use UTC-aligned candle bars (including `6Hutc` where needed) for cross-venue comparability; do not mix OKX UTC+8 bars with UTC bars without explicit labeling.
- Integration is NOT implemented or live-verified. Next: inspect existing adapter abstractions/tests, implement isolated public OKX adapter, add mocked contract tests, then expose it in data-quality/API/UI without mixing venue data. Do not add secrets, paid services, or production changes.


## 2026-12-24 — live website market-data display checkpoint
- Owner priority is to restore reliable real-time/current market-data display before unrelated feature work.
- Confirmed source-level production startup crash: `app/web/app.js` on `main` binds a click listener to missing `#refresh`; `app/web/index.html` on `main` has no such element. The exception prevents subsequent initial data loaders from running.
- The feature branch already guards the optional button and starts the dashboard loaders. It refreshes BTC/ETH recent trades every 30 seconds, the latest chart every 30 seconds while visible and in latest mode, and global overview/rankings every 60 seconds. Do not treat this source inspection as proof that production endpoints or browser rendering work.
- PR #2 remains open/mergeable (45 files; broad scope) and PR #4 remains open/mergeable, stacked on PR #2. The Actions runs checked on their then-current heads completed successfully. Latest docs commit after that check: `dde341a215903dd2e3906ee4efd955be6ba83d18`; re-check CI for this new head.
- Project record: see the 2026-12-24 CLDN live website data display investigation entry in `docs/PROJECT_STEP_RECORD.md`.
- Await independent DeepSeek and Gemini review requested by owner before making new data-flow changes. Then reconcile their feedback with the code and tests. Review PR #2's full 45-file scope before merge. No merge, production deployment, Render configuration change, paid resource, or secret change is authorized by this checkpoint; production deployment still requires explicit owner approval.


## 2026-12-24 — Gemini review reconciled with private source and Render evidence
- Gemini's report correctly identified the deployed `#refresh` startup defect and correctly warned that it is not sufficient proof of working market data.
- Independent checks against the exact Render live commit `6f2d2b91ae054a43128f37521ead7be8e4eb2aff` confirm the missing `#refresh` element and unguarded listener. The feature branch already guards it; static DOM ID comparison found no other missing referenced IDs in either main or the feature branch.
- Render service is Free, Singapore, linked to `main`, with auto-deploy OFF. Do not assume pushes/merges deploy. Production deploy requires separate explicit owner approval.
- Binance host is `data-api.binance.vision`; the service is in Singapore, so the report's specific US-region geo-block hypothesis does not match observed configuration.
- Render app access logs show Binance candles/recent-trade/stats/analysis and CoinGecko directory requests returning 503; Coinbase candles, Bybit snapshot and Kraken snapshot requests returned 200 in observed examples. Binance 503 is consistent with upstream 418/429 or the adapter-wide cooldown because of the route's status mapping; exact upstream status/Retry-After is not in access logs. CoinGecko 503 cause is unresolved; missing/invalid Demo key is one possible cause.
- Health 200 is only process health, not provider verification. No live JSON response, current exchange-event timestamp, browser console/network trace, or screenshot has been verified yet.
- GitHub Actions for head `3f5be6164221d75bde357c14cc0305411ff9078c`: Tests and Frontend regression tests both completed successfully.
- PR #2: open, 45 files, head `314df62a8b741d4290afb830c9b29d51ca161314`, mergeable state clean but `rebaseable=false`. PR #4: open, 10 files, head `3f5be6164221d75bde357c14cc0305411ff9078c`, stacked on PR #2. Do not merge blindly.
- DeepSeek review remains outstanding. Next: reconcile both external reviews, then implement focused startup/provider fixes and tests. No deployment or Render configuration change has been authorized.


## 2026-12-24 — market-data recovery iteration 1
- Mission priority: restore and prove genuine current data on the website. Do not work on unrelated redesign/features, do not spend money, do not use secrets/trading, and do not deploy without separate explicit owner approval.
- Reviews from Gemini and DeepSeek agree the production startup crash is caused by unguarded #refresh binding. Feature branch already guards it.
- Independent review identifies Coinbase public recent-trade and candle routes as working from production while Binance-dependent routes fail. The feature branch already supports Coinbase candles, but defaulted the chart to Binance and overview BTC/ETH price cards still depended on Binance.
- Implemented on feat/primary-analysis-signal-strip:
  - app/web/app.js: BTC/ETH overview cards now use Coinbase BTC-USD / ETH-USD recent trades, 30s event freshness, display event timestamp + receipt timestamp + event age + verified/stale/unavailable status, clear old price on request failure, retain in-flight overlap guard. Commit 911820986cda16937fa2f5a1c3ef9bd81fbe5014.
  - app/web/index.html: label cards as USD / Coinbase and default chart provider to Coinbase. Commit 1a2cb9832a0b62e9b44e5c7da7e251c600f75009.
  - tests/frontend_market_data.test.cjs: test Coinbase route mapping, freshness labels, failure clearing, overlap guard, startup guard, and Coinbase chart default. Commit 75f0dd0da2f6c4549c805b62cb3f9741efc204b5.
  - Frontend workflow updated to run the regression file: 42446b1205ea040065df3db0c790d6b61717596a.
  - Combined tests workflow updated to run frontend regressions alongside pytest: 8b5c9378ca6ff5c7e23aa84b45bcdfd07913c1cd.
- CI for exact head 8b5c9378ca6ff5c7e23aa84b45bcdfd07913c1cd produced frontend workflow run 51597854069; last checked status queued, not yet a passing result. Recheck.
- Production live endpoints could not be fetched by the assistant web opener in this iteration. No browser rendering, two-cycle timestamp advancement, production deployment, or screenshot is verified.
- Next: check exact-head CI, fix failures, confirm backend test workflow ran, retrieve actual Coinbase BTC/ETH recent-trade and BTC 1h candle payloads from Render, repeat trade poll after >=30s to prove advancing event timestamps, and only after explicit owner deployment approval run the production browser check and capture screenshot. Render auto-deploy is OFF.
- Mission status: IN PROGRESS; do not call website recovered.


## 2026-12-24 — recovery iteration 1 CI and docs checkpoint
- Coinbase data path implemented on feature branch: BTC/ETH overview cards use Coinbase BTC-USD/ETH-USD recent-trade endpoints with max_age_seconds=30, event timestamp, service receipt time, event age, explicit verified/stale/unavailable states, and old-price clearing on failure. Chart defaults to Coinbase while preserving Binance as a separate selectable source; Coinbase chart product mapping uses USD and is explicitly disclosed.
- Regression coverage added in tests/frontend_market_data.test.cjs for routing, freshness labels, stale/error states, clearing old prices, overlap lock, startup guard, default Coinbase venue, and missing optional DOM ID audit.
- Existing Python dashboard tests were updated to match the new source contract and default venue. Test fix commit: 96021740b7cb1e383ab9e638284d29423a78f299.
- Exact code/test head CI: 165 pytest tests passed with 1 warning; 7 Node frontend tests passed, 0 failed; JS syntax check passed. Successful runs: 51598213114 and 51598213102. An earlier CI run failed two assertions that still expected Binance stats/selector defaults; those stale assertions were corrected before the successful runs.
- Updated docs/FRONTEND_AND_ANALYSIS.md, docs/ARCHITECTURE.md, docs/DATA_CONTRACT.md. Commits 5390f2d8af15d7a8917444abcb2a1a425e28c1eb, e9694b5201026bd375b610a758d666d037365f4d, e9746d47d890a02f938f8209b05ae73d1c7bffa1.
- Latest docs head: e9746d47d890a02f938f8209b05ae73d1c7bffa1; re-check CI on this exact head.
- No production live payload, consecutive event timestamp progression, rendered browser verification, screenshot, or deployment has been obtained. The mission is NOT complete.
- Render auto-deploy is OFF; production tracks main. No merge/deploy or Render configuration change without separate explicit owner approval.
- Next steps: check CI on final docs head; obtain real Coinbase BTC/ETH recent-trade and BTC 1h candle payloads from Render; poll again after >=30 seconds and compare source_timestamp; after explicit deploy approval, verify the browser UI and refresh behavior, then capture and commit an unmodified screenshot under docs/evidence/. Continue investigation if any gate fails.


## 2026-12-24 — latest recovery iteration 2 handoff
- Working branch: `feat/primary-analysis-signal-strip`. PR #4 remains open and stacked on PR #2 (`fix/missing-market-values-display`). Do not merge either PR without owner authorization/review.
- Latest verified code/test head before documentation updates: `ee028036cecf5b55f2dc47b2bbd1532cacc3dafa`. CI passed on that exact code/test head: backend 169 passed, 1 warning; frontend 12 passed, 0 failed; JavaScript syntax passed. Runs: `51599564351` and `51599564239`. The later docs/record/handoff commits require a fresh exact-head CI check.
- New frontend safeguards: shared `get()` aborts after 15 seconds; superseded chart requests are canceled; stale request IDs remain guarded; chart venue/native symbol/timeframe and OHLCV/timestamp/receipt-time contract is validated before drawing; Coinbase recent-trade event age is recalculated once per second so a formerly fresh card becomes STALE after its source-event limit; tab visibility resume triggers an immediate refresh.
- New regression coverage: full app.js startup executes with the optional missing `#refresh` control; Coinbase recent-trade event age transitions to STALE; API timeout and caller cancellation are tested; chart provenance/candle-order checks are asserted; backend Coinbase 429, 451, 503 and timeout errors are tested.
- Workflow cost hygiene: backend tests run in `.github/workflows/tests.yml`; `.github/workflows/frontend-regression.yml` now runs only Node syntax/frontend tests rather than repeating pytest. Push filters are limited to main, PR #2's branch and this working branch.
- Render read-only configuration: service `srv-dcme15bl550s738dak50`, Free plan, Singapore, branch `main`, auto-deploy OFF, latest live deployment commit `6f2d2b91ae054a43128f37521ead7be8e4eb2aff`. Do not deploy or alter production configuration without separate explicit owner approval.
- Render access-log evidence from 2026-12-24 13:30–14:00 UTC: Coinbase BTC-USD candle and recent-trade routes returned HTTP 200; Bybit and Kraken ticker routes returned HTTP 200; Binance candle/recent-trade routes and CoinGecko `/coins` returned HTTP 503. Access logs do not contain payload bodies, upstream status codes, `source_timestamp`, or `live_verified`; do not infer freshness from these statuses.
- No ETH-USD Coinbase request was found in the inspected Render log window. Do not claim both BTC and ETH production feeds have been verified.
- Production remains NOT RECOVERED / NOT VERIFIED: main still contains the startup exception caused by an unguarded listener on absent `#refresh`; the working branch guards it. No production browser test, displayed values, visible chart, no-pageerror evidence, two successive advancing event timestamps, or screenshot exists.
- Latest documentation updates: `docs/FRONTEND_AND_ANALYSIS.md` commit `42953f4076473da88b7a5cb7e05566301f821330`; `docs/PROJECT_STEP_RECORD.md` commit `131cb9cac9dcd6dca0a1bb613add23827d26aea4`. Read the latest project step record for the full chronological attempt log.
- Next actions: refresh PR #2/#4 metadata and checks; recheck CI on the latest docs/handoff head; inspect the final diff; obtain live Coinbase BTC-USD and ETH-USD recent-trade JSON plus BTC-USD 1h candle JSON from an authorized HTTP/browser environment; verify `source_timestamp`, `received_at`, `freshness.age_ms`, and `live_verified`; poll again after >=30 seconds and verify event timestamp advancement; continue fixing any failed gates. Only after all code/API checks are ready, request separate explicit production-deploy authorization. After approval, verify the production browser, then capture an unmodified screenshot under `docs/evidence/` and update both records.
- Mission status remains IN PROGRESS. Do not report success until actual visible production data, two-cycle event-time progression, and browser evidence are verified.

## 2026-12-24 — release state correction after PR #5 merge
- PR #5 (`Fix production dashboard market data with Coinbase`) is already merged into `main` via squash commit `8932b84bdecae1b4fdaf5479202d2dd7f0d5e018`. Current main head: `dce34639e8ef829f705a458d555eb18e979b2112`.
- Current main source now guards the missing optional `#refresh` element, uses Coinbase BTC/ETH recent-trade endpoints for overview prices, and defaults the chart to Coinbase. The earlier handoff statements that main still contains the unguarded listener are superseded.
- Production is still running older deployment commit `6f2d2b91ae054a43128f37521ead7be8e4eb2aff`; Render is Free, Singapore, connected to main, auto-deploy OFF. Therefore production still serves the old unguarded startup code. No deployment has occurred.
- PR #2 is open, 45 files, head `314df62a8b741d4290afb830c9b29d51ca161314`, now `mergeable=false` / `dirty` and 3 commits behind main after PR #5. Do not merge until conflicts/release scope are deliberately reconciled.
- PR #4 is open, 14 files, based on `fix/missing-market-values-display` (PR #2 branch), currently mergeable/clean against that base. It is not a direct-to-main release and its branch history is heavily diverged from main; do not blindly merge, retarget, rebase or force-push.
- Latest tested feature-branch code/test head: `ee028036cecf5b55f2dc47b2bbd1532cacc3dafa` (169 pytest passed / 1 warning; 12 Node tests passed / 0 failed; syntax passed). CI also passed on the docs/handoff head `f517543c2161eab4b7c98f667c4564d822c4f761`: runs `51599795448` and `51599795255`.
- Additional feature-branch safeguards are not in the minimal PR #5 main hotfix yet: 15-second fetch timeout, cancellation of superseded chart requests, chart venue/symbol/timeframe/OHLCV/timestamp validation, continuously aging event-time freshness, immediate refresh on tab visibility return, expanded 451/429/503/timeout tests, and startup execution smoke test.
- Read the latest `docs/PROJECT_STEP_RECORD.md` correction for the full timeline and exact Render log observations. Preserve branches and all commit history.
- Next steps: recheck CI on the latest record/handoff head; review whether the additional safeguards should be ported to a focused branch based on current main or later integrated after PR #2's conflicts are resolved. Do not merge PR #2/#4 or deploy. Ask the owner for separate explicit authorization before deploying PR #5's merged main commit. After approved deployment, run the live browser acceptance checklist and capture an original screenshot only after two consecutive Coinbase trade polls show advancing exchange `source_timestamp` values.
- Mission remains IN PROGRESS. Production browser rendering, visible live prices/chart, advancing event timestamps and screenshot are still NOT VERIFIED.

## 2026-12-24 — latest code verification checkpoint
- Latest feature branch head before this handoff update: `69024b5f1bb4a8cffe33ede7eee0c0d9b4bd457f`. CI passed on this exact head with one PR-triggered workflow pair: backend 169 passed / 1 warning, frontend 12 passed / 0 failed, JavaScript syntax passed. Runs: `51600366196` and `51600366156`.
- Latest additional code guard requires every chart candle to carry explicit boolean `is_closed` metadata; invalid/incomplete candle finality is rejected rather than being labelled closed. Tests cover this contract.
- CI workflow push triggers now run only on main; feature branch checks run through pull-request events. This avoids duplicate push + PR workflow runs and conserves GitHub Actions minutes.
- Current `main` includes PR #5's Coinbase dashboard hotfix (merge commit `8932b84bdecae1b4fdaf5479202d2dd7f0d5e018`, current main head `dce34639e8ef829f705a458d555eb18e979b2112`). Current production deployment remains old commit `6f2d2b91ae054a43128f37521ead7be8e4eb2aff`, which has the unguarded missing-`#refresh` startup crash. Render auto-deploy OFF.
- PR #2 is dirty/unmergeable after main advanced (45 files, head `314df62a8b741d4290afb830c9b29d51ca161314`). PR #4 remains based on PR #2's branch and is clean only relative to that base (14 files). Do not merge, rebase, retarget, force-push or deploy without deliberate review/authorization.
- Latest chronological work and evidence: `docs/PROJECT_STEP_RECORD.md` commit `75cada08e7a0329f388d38a0e423f4a87c389290`.
- No production browser verification, visible live price/chart, advancing source timestamps, or screenshot yet. The next necessary end-to-end step is a manually approved Render deployment of the merged main hotfix; after approval, inspect live JSON and browser display, repeat Coinbase trade requests at least 30 seconds apart, and only then capture an original screenshot.