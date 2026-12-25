# Emergency CTO Takeover Audit — 2026-12-25

**Baseline:** `f68c0899146cceadf22e15695b90d58fb5ed0d92` on `main`  
**Audit window:** 2026-12-25 UTC  
**Deadline:** 2026-12-26 morning  
**Scope:** `subediujwal/crypto-live-data-network` only  
**Production changes:** None made  
**Release posture:** NO-GO for a public market-data/ChatGPT release until the provider-rights and live-verification gates below are resolved.

## 1. Executive assessment

The repository contains a substantial FastAPI market-data application, exchange adapters, deterministic analysis modules, a browser dashboard, and a large regression suite. The production API service is live at the hosting-provider level. The project is **not yet verified as a dependable live-data service for ChatGPT**.

The decisive gaps are not cosmetic:

1. The public directional signal in `main` is Binance Spot **1h/4h/1d**, not the required Bybit Spot **1h/4h/6h**.
2. Bybit Spot candle and recent-trade adapters exist, but current production Bybit connectivity and the required combined same-venue signal response have not been verified.
3. A draft implementation for the required Bybit path exists in PR #123; its exact-head CI job failed before runner allocation, and its live API smoke test has not been performed.
4. The available production evidence confirms application health and some Coinbase requests, not Bybit or Binance feed health.
5. Provider terms materially restrict public redistribution and/or AI processing. Non-commercial intent alone does not resolve those restrictions.
6. No project-owned MCP server or ChatGPT custom app is present in the repository. The existing HTML assistant bridge is not proof of an installed ChatGPT integration.
7. GitHub Actions jobs are failing before any test steps execute. No current full test suite has been run successfully in this audit.

**Conclusion:** Stabilize the data contract and obtain provider permissions before enabling any public/AI-facing feed. Until all three required Bybit windows and a fresh same-symbol Bybit Spot trade are retrieved and validated, the trading workflow must return HOLD / insufficient evidence.

## 2. Repository and deployment baseline

### Repository

- Repository: `subediujwal/crypto-live-data-network`
- Visibility: private
- Default branch: `main`
- Baseline main SHA: `f68c0899146cceadf22e15695b90d58fb5ed0d92`
- Repository tree inspection: complete recursive tree; application, adapters, docs, scripts, tests and two GitHub Actions workflows are present.
- The root contains `AGENTS.md`, `CLAUDE.md`, `README.md`, architecture/data-contract/frontend docs, project records, and dated audits. Repository instructions explicitly require tracked changes, no production edits through the dashboard, no costs, no credentials, and evidence-based reporting.

The latest inspected main commits after the deployed SHA are documentation/audit commits. The production API is therefore on code commit `f36c456d9daba2ee373a981953fba6f6c0f85a5e`; main is at `f68c0899146cceadf22e15695b90d58fb5ed0d92`.

### Render API service

- Service: `crypto-live-data-network-api`
- Service ID: `srv-dcme15bl550s738dak50`
- URL: `https://crypto-live-data-network-api.onrender.com`
- Plan: Free; region: Singapore; one instance
- Auto-deploy: disabled
- Latest inspected live deployment: `dep-dcn6puks728c73dd8d2g`
- Deployed commit: `f36c456d9daba2ee373a981953fba6f6c0f85a5e`
- Render reported build and deployment success at 2026-12-25 13:18:26Z.
- Render health checks returned `GET /api/v1/health 200`.

**Interpretation:** the service process is running. Health checks do not test any upstream exchange or confirm that a signal can be generated.

### External retrieval limitation

The available web retrieval client could not open either the production health URL or the candidate Bybit signal URL. This prevents a direct live response-body inspection in this audit. Render logs were inspected as a separate source of evidence. No production deploy was triggered.

## 3. Market-data pipeline findings

| Source | Code capability | Production evidence in this audit | Rights / release status |
|---|---|---|---|
| Binance Spot | ticker, recent trades, OHLCV, server time, signal | Historical access restrictions have been recorded; no current live candle bundle verified | **NOT CLEARED** for hosted/redistributed data feed; obtain written clarification |
| Bybit Spot | 1h/4h/6h OHLCV and recent trade adapters | No successful Bybit request/response verified in the inspected production log window | **NOT CLEARED** for repackaging/public delivery; obtain written clarification |
| Coinbase | recent trades and candles | Render logs contain successful Coinbase recent-trade/candle HTTP 200 requests | **NOT CLEARED** for third-party display or AI processing absent express written consent |
| CoinPaprika | aggregated Top 100 market-cap feed | Configured in code; no live provider probe performed here | Free plan is personal-use; public redistribution/customer-facing use is not established |
| CoinLore | global directory, quotes, profiles, research | Configured in code; no live provider probe performed here | API-specific docs now describe free website/research use with attribution, but generic ToS still prohibits copying/redistribution without written consent; clarification required |
| Kraken | exchange adapter / comparison data | No live provider probe performed here | **NOT CLEARED** pending review of the exact API terms and intended use |

### Bybit

The main-branch adapter supports Bybit V5 Spot klines for 1h, 4h and 6h and a separate recent-trade endpoint. It preserves response-level exchange server time, local receipt time, candle boundaries, OHLCV, and the trade execution timestamp.

That is useful code, not production proof. No Bybit live response was obtained. The public same-venue signal endpoint is not in main.

PR #123 adds a dedicated endpoint:
`GET /api/v1/analysis/bybit-signal/{symbol}`

The draft implementation requires all three Bybit Spot windows and a fresh Bybit Spot trade for the exact same symbol, validates timestamps/finality/continuity/OHLCV, and fails closed to HOLD. It now distinguishes `insufficient_data`, `no_trade`, `potential_setup_awaiting_confirmation`, and `verified_actionable_setup`; BUY/SELL is emitted only after a completed 4h close and current Bybit trade remain beyond the prior 20-candle breakout trigger. Evidence strength is explicitly not a probability/win rate, and `historical_validation.status=not_performed` is returned. It has no order execution. It remains draft pending full repository CI execution, live smoke verification, and licensing clearance. Targeted local tests passed: 16 builder cases and 3 FastAPI route cases; these do not prove live exchange connectivity.

**Audit change on the PR branch:** isolated the Bybit signal route from the shared `analysis-candles` budget into a dedicated process-local budget of 6 requests per 60 seconds, and added a regression assertion. Commits:
- `4d9e75b75efb015167162a8d0a996ec908555010` — budget isolation
- `ee3686431b31e564d72a08ff796048ef4f9b6030` — regression test

This prevents unrelated analysis routes from consuming the Bybit route's allowance. It does **not** solve the broader per-instance/all-visitors fairness limitation. Twelve targeted local request-budget regression cases passed; exact-head GitHub Actions still fails before any test steps, so full CI remains unverified.

### Binance restrictions

The Binance adapter's restriction handling must remain fail-closed. HTTP 403/418/429/451 are access/rate restrictions, not invitations to rotate egress, proxy, or substitute another source invisibly. The public Binance signal route uses 1h/4h/1d and must not be relabelled as 1h/4h/6h.

## 4. Signal and technical-analysis integrity

### Confirmed contract mismatch

- Public `/api/v1/analysis/signal/{symbol}` on main uses 1h/4h/1d Binance Spot windows.
- Private `/api/v1/analysis/analyst/{symbol}` uses 15m/1h/4h/6h/1d and is private-mode-only; it is not the requested public same-venue Bybit 1h/4h/6h workflow.
- A separate Bybit Spot 1h/4h/6h signal path is therefore required.

### Technical Analysis

The current handoff audit identifies that the single-timeframe Binance Technical Analysis route does not pass Binance server time into the candle loader. This means its candle-finality classification can rely on local receipt time rather than exchange-clock verification. PR #115 proposes server-time revalidation on cache hits, exclusion of forming candles, continuity/OHLCV checks, and null-safe UI provenance. It is draft and unverified.

PR #90 also contains related candle-continuity and hourly research work. Reuse/review the strongest implementation; do not merge both overlapping branches without reconciling their diffs.

### Signal labels

A BUY/SELL scenario must remain conditional and evidence-backed. It is not an executable order or a probability. Missing/stale/malformed data, mixed venues, invalid indicators, incomplete windows, or an unavailable source clock must force HOLD/no-trade. The candidate Bybit report follows this fail-closed pattern at source level, but its complete route/test/live behavior is not verified.

## 5. Website and API findings

- `/api/v1/health` correctly describes process health separately from market-data health.
- `/api/v1/data-quality` currently reports `configured_not_checked` and `live_verified=false`; this is truthful configuration reporting, not an active provider-health check.
- The public dashboard's BTC/ETH overview uses Coinbase recent trades and Coinbase candles. Candles are not latest-trade verification.
- The existing `/assistant/market/{symbol}` HTML bridge renders an existing research JSON snapshot; it is not an MCP server or a persistent ChatGPT connector.
- Hourly research is on-demand and process-cache based. The checked-in `.github/workflows/hourly-research.yml` is `workflow_dispatch` only; its `scheduled_interval_hours` field is descriptive metadata, not an active schedule. The current cache/history are process-local and can be cleared by Render sleep/restart.
- The dedicated Top 10 Gainers/Losers navigation/workspace is retired on main. The homepage currently shows only the top five positive and negative movers within the returned Top 100 snapshot; it is not a full-market Top 10. PRs #94 and #95 are overlapping attempts to restore a dedicated Top 10 view; this is secondary to verified data and licensing.
- Homepage cache-busting was deployed, but end-user browser/iPhone rendering and fresh asset retrieval have not been independently confirmed in this audit.
- The API's CORS allowlist is not authentication. The application defaults to public mode; opt-in private mode uses HTTP Basic and fails closed if configured without a sufficiently strong password. Health is intentionally exempt from the access middleware.
- Request budgets are process-local and shared across all visitors on a single instance. They are not per-user or distributed quotas. A busy visitor can consume the allowance available to others.

## 6. Provider licensing and privacy gate

This is an engineering release gate, not legal advice. Obtain written permission or qualified legal review for the exact data path before enabling it.

### Coinbase — BLOCKED for ChatGPT-facing use absent consent

The Market Data Terms last updated 7 August 2026 restrict third-party redistribution/display of Market Data and derived works, and prohibit use of Market Data or Derived Works to develop, train, validate, benchmark or otherwise improve AI/ML models, chatbots, agents or other automated systems without prior express written consent.

The production dashboard's Coinbase feed may be useful for its current display, but it must not be passed into the ChatGPT-facing research pipeline unless Coinbase grants written consent covering this use.

Official terms: https://www.coinbase.com/legal/market_data

### CoinPaprika — NOT CLEARED for public redistribution

The Free API is personal-use only. CoinPaprika's current pricing/licensing pages say customer-facing redistribution requires Enterprise licensing. No paid service is authorized. Keep the current public Top 100 feed disabled or clearly unavailable until written permission or a separately authorized source is established.

Official sources:
- https://coinpaprika.com/terms-api
- https://coinpaprika.com/api/pricing
- https://coinpaprika.com/api/licensing

### CoinLore — CLARIFICATION REQUIRED

The API v2 page now says its free API can be used for personal and commercial websites/research with visible attribution and advertises an AI MCP server. Its generic Terms of Use still say copying/redistribution or commercial use of CoinLore content is prohibited without express written consent. These statements are not reconciled for this project's public API and ChatGPT-facing use. Obtain written clarification for the precise deployment/distribution model and retain it in the repository.

Official sources:
- https://dev.coinlore.com/cryptocurrency-data-api
- https://dev.coinlore.com/terms-of-use
- https://dev.coinlore.com/crypto-mcp-server

### Bybit — CLARIFICATION REQUIRED

Bybit API Terms grant a limited API-use licence and prohibit repackaging or reselling API/Service Data. The terms also define API Client broadly to include software, websites and systems. Obtain written clarification that covers a non-commercial owner-operated API, public/private access, AI-agent processing, retention/caching, and derived analysis before exposing Bybit data through a public ChatGPT-facing endpoint.

Official terms: https://www.bybit.com/common-static/compliance/legal/BYBIT/df1923006718fbba8ba70d7d762b9866.pdf

### Binance — CLARIFICATION REQUIRED

The Binance API Market Data Terms version 1.0 (last updated 4 December 2026) cover market-data endpoints and derivative analytics. They grant a CC BY-NC-SA 4.0 non-commercial licence but prohibit hosting datasets or derivative real-time/historical data feeds, and impose attribution/share-alike requirements. Do not conflate these live API terms with the separate Binance Vision Dataset terms. Obtain written clarification for a private owner-only processing path versus public API/website redistribution.

Official terms: https://bin.bnbstatic.com/static/cms/cg08ou2ak0tn7mcplvfg/file/357e770240217327e18cb0709bffb5012253c00efaa7b52eb96add4d2fdb99c9.pdf

### Kraken — NOT CLEARED

The exact terms for the current endpoint and intended use have not been reviewed. Do not claim clearance.

## 7. ChatGPT integration status

**Status: BLOCKED / NOT VERIFIED.**

- No project-owned MCP server or ChatGPT app exists in the inspected repository tree.
- The REST API and OpenAPI documentation are present in application code, but production endpoint retrieval was not possible in this audit.
- The HTML assistant bridge is only a transport/rendering compatibility endpoint; it does not install a connector or guarantee ChatGPT access.
- OpenAI's current documentation describes custom remote MCP server connections for ChatGPT Business and Enterprise/Edu on the web. They must be configured and tested in ChatGPT; mobile support is not documented as available.
- Therefore, an MCP server is the most direct supported project-owned integration target, but implementation alone will not complete the integration. It requires a reachable HTTPS endpoint, read-only tools, provider permission, and an actual client connection test.

Official OpenAI setup: https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt

Recommended MCP tool surface after licensing is cleared:
1. `get_market_observation(symbol, venue)`
2. `get_candles(symbol, venue, timeframe, limit)` — strictly 1h/4h/6h for primary research
3. `get_bybit_spot_signal(symbol)` — returns HOLD unless all three complete same-venue windows and fresh trade pass
4. `get_data_quality()`
5. `get_provider_status()`

Every tool must return source, symbol, venue, timeframe, source timestamp, receipt timestamp, freshness, cache state, validation results and explicit errors. No write, wallet, order or execution tools.

## 8. CI and test evidence

### GitHub Actions

- Main-head push runs `51817737583` and `51814950347` completed as failures.
- Their jobs returned `steps=null`; no test command executed.
- PR #123 exact-head runs `51821337259`, `51823438515`, `51823443782`, `51824827960`, `51824830437`, `51825482844`, `51825487591`, and latest `51827416878` (push) / `51827424630` (pull request) failed with `steps=null` and no job logs. PR #124 runs `51824978144`, `51825250702`, `51825422855`, `51826350543`, and latest `51827677722`; PR #126 consolidated-head run `51825137398`; and PR #127 expanded-head runs `51825024559`, `51825286330`, and latest `51825523022` (attempt 2) have the same no-step/no-log failure. PR #125 run `51823934429` and earlier PR #126 run `51824198074` also failed before steps; PR #125 is now closed as superseded. These are consistent with previously documented runner-allocation incidents in issue #112, but the current run metadata exposes no step or job log, so the precise cause is unverified; no test assertion has run.
- These results are runner provisioning/allocation failures, not test assertion failures. They are **not** evidence that tests pass or fail.

### Local execution

This audit environment can inspect GitHub source and hosting metadata but did not have a checked-out repository/runtime to execute the project's Python and Node test suites. No unit, API, integration, frontend, mobile, or security test is marked passed from this audit.

### Required verification

1. Obtain a functioning GitHub Actions runner or authorized local checkout/runtime.
2. Run `python -m pip install -e ".[dev]"`, `pytest -q`, `node --check app/web/app.js`, and `node --test tests/frontend_market_data.test.cjs`.
3. Run Bybit adapter and signal tests with malformed, stale, partial, future-dated, mismatched, gapped, restricted and timeout fixtures.
4. Run read-only live Bybit Spot probes for BTCUSDT 1h/4h/6h and a recent trade; record raw HTTP status, source/server timestamps, receipt times, completed counts, and validation result.
5. Verify the exact deployed commit and actual response from the public API after separate deployment authorization.
6. Verify ChatGPT tool invocation from the supported web client after the connector is installed.

## 9. Open pull-request triage

No pull request was merged or closed during this audit.

| PR | Classification | Takeover decision |
|---:|---|---|
| #123 | Required for deadline | Keep draft; review and test dedicated Bybit 1h/4h/6h path, strict setup classification and activation trigger; live and licence gates remain |

| #124 | Required audit record | Draft takeover audit and release-gate documentation; no production change |
| #125 | Superseded | Closed unmerged after its homepage/status and hourly-research changes were consolidated into PR #126 |
| #126 | Required frontend recovery | Draft consolidated homepage process-health refresh, truthful on-demand research UI, and null-safe Technical Analysis indicators/tests |
| #127 | Required data-integrity hardening | Draft strict Bybit response identity plus shared OHLCV validation before indicator calculations |
| #115 | Required / useful | Review for Technical Analysis server-time finality, candle continuity and null-safe UI |
| #90 | Useful, overlapping | Compare with #115/#117; consolidate only after exact diff review |
| #88 | Useful | Reuse fail-closed signal hardening where compatible |
| #83 | Useful | Malformed-data regression; verify before merge |
| #117 | Useful | Correct hourly provenance/on-demand refresh; reconcile with current source and #121 |
| #97 | Useful | Clarifies hourly report is on-demand; preserve truthful cadence |
| #71 | Useful | Capacity/request-budget audit documentation |
| #60 | Useful | Provider strategy documentation; update with current terms |
| #121 | Unsafe/incomplete | Adds a cron publisher that writes research to main; conflicts with current manual-only workflow and licensing gate; do not merge as-is |
| #118 | Unsafe/incomplete | Persistent scheduled archive and publication require data-rights and write-path review; not deadline priority |
| #119 | Useful but nonessential | Private analyst finality/provenance; not a substitute for public Bybit 1h/4h/6h |
| #94 | Duplicate | Overlaps #95; do not merge both |
| #95 | Duplicate/useful later | Prefer one source-aware implementation only after market-data rights are cleared |
| #96 | Obsolete/duplicate | Homepage multi-coin signal uses the wrong timeframe contract for this owner requirement |
| #93 | Duplicate/obsolete | Overlaps #96 and uses the wrong public signal timeframe contract |
| #111 | Useful but nonessential | Theme synchronization; compare against current main and keep only if a reproducible UI defect remains |
| #104 | Useful documentation | Verify against current deploy state before retaining |
| #98 | Duplicate documentation | Handoff/mandate content overlaps existing project records |
| #99 | Useful later | Forecast calibration is optional; no priority over live data integrity |
| #89 | Useful later | Risk metrics are optional; not a market-data recovery blocker |
| #107 | Optional / risky | Futures scalping workspace is outside the required Spot 1h/4h/6h recovery path and has separate licensing/data requirements |
| #103 | Optional / risky | Dynamic market scanner increases provider load; do not prioritize before provider rights and request budgets |
| #92 | Unsafe/incomplete | TradingView widget adds another third-party source, script dependency and licensing surface; not required for data recovery |
| #116 | Unsafe/nonessential | Private AI memory workspace is unrelated to live market-data recovery and adds sensitive-data/security scope |
| #102 | Unsafe / out of scope | Migration work involving a prohibited project boundary; do not inspect, merge or use |
| #4 | Obsolete | Older selected-coin/four-hour scanner workflow; review only if a concrete current requirement remains |
| #2 | Obsolete | Missing-price-as-zero correction is already represented in current main frontend handling/tests |
| #3 | Duplicate documentation | Continuous AI mandate already exists in repository instructions/docs |

## 10. Prioritized delivery plan

### P0 — before any signal is shown as tradable
1. Resolve Bybit/Binance provider-rights questions for the intended owner-only and public/ChatGPT distribution paths.
2. Finish review of PR #123; retain its isolated Bybit budget; add any missing regression tests.
3. Get CI or a local runtime executing tests. Do not merge on source review alone.
4. Verify live Bybit Spot 1h/4h/6h candles plus a fresh same-symbol Bybit trade.
5. Ensure any unavailable or incomplete input returns HOLD and visible provenance/error details.

### P1 — technical analysis and API integrity
1. Review/consolidate PR #115 and #90 for exchange-clock candle finality and OHLCV/continuity validation.
2. Audit every API response for source, symbol, timeframe, source timestamp, receipt timestamp, freshness and cache semantics.
3. Keep data-quality status as configured/not-checked unless a live probe actually ran.
4. Isolate route budgets where appropriate; document the remaining single-instance/all-visitors limitation.

### P2 — UI and integration
1. Verify homepage LIVE cards and mobile layout in a real browser/device.
2. Keep the dedicated gainers/losers feature secondary until source rights and data freshness are resolved.
3. Build a read-only project MCP server only after provider rights and deployment model are clear.
4. Test tool discovery and actual data retrieval in an eligible ChatGPT web client.

### Release gate
Do not trigger a production deploy, change Render settings, add paid resources, or expose a new public provider feed until the owner has approved the production operation and the relevant licensing/verification gates pass.

## 11. Current status summary

| Area | Status |
|---|---|
| Repository ownership/access | VERIFIED |
| Production API service metadata | VERIFIED |
| Production app health | PARTIALLY VERIFIED (internal health checks returned 200; external availability after graceful shutdown is unverified) |
| Current Binance feed | BLOCKED / not live-verified |
| Bybit Spot 1h/4h/6h production feed | UNVERIFIED |
| Bybit same-venue signal endpoint on main | NOT IMPLEMENTED |
| Bybit signal candidate PR | PARTIALLY VERIFIED (16 builder + 3 API route tests passed locally); draft, live feed unverified, and licensing blocked |
| Technical Analysis exchange-clock finality | INCOMPLETE |
| Data-quality configured/not-checked reporting | PARTIALLY VERIFIED in PR #126 source; not deployed, live provider checks absent |
| Provider rights for public/AI feed | BLOCKED / NOT CLEARED |
| ChatGPT MCP integration | NOT IMPLEMENTED / NOT VERIFIED |
| Full automated tests | PARTIALLY VERIFIED (50 targeted local tests passed); full repository CI blocked before job steps |
| Browser/mobile end-to-end | UNVERIFIED |
| Production deployment | VERIFIED at `f36c456`; no new deployment made |

**Morning delivery objective:** produce a conservative, source-attributed Bybit Spot 1h/4h/6h research endpoint that returns a truthful HOLD when evidence is missing, plus executed test/live evidence where the infrastructure and provider permissions permit. If those gates remain blocked, the correct delivery is a documented no-trade state—not an invented signal.


## 12. Additional takeover fixes opened after the initial audit

These are separate draft pull requests against the same main baseline; none is merged or deployed.

| PR | Finding addressed | Change | Verification |
|---:|---|---|---|
| #125 | Homepage process-health label only loaded on initial page entry and could remain stale; hourly UI claimed an automatic schedule although the workflow is manual/on-demand | 30-second visible-page process-health refresh with visibility wake-up; status copy explicitly says provider connectivity is not checked; hourly UI now says on-demand, shows server cache state/age, and removes next-scheduled-time claims | Draft; exact-head CI run 51823934429 failed before runner allocation (`steps=null`); not executed |
| #126 | Technical Analysis called `.toFixed()` on nullable indicators and nested fields, which could throw and replace the whole analysis with an error | Null-safe numeric formatters preserve zero but render missing/non-finite values as unavailable; optional nested Bollinger/support/resistance fields; hourly RSI/momentum null conversion corrected; dynamic regression tests | Draft; no exact-head workflow run observed at last check; not executed |
| #124 | Initial takeover audit and release gates | This document plus Project Step Record entry | Draft documentation PR; no code test required, no production change |

### Additional confirmed frontend defects

- `loadHealth()` was called on initial homepage load and on the overview view only; there was no periodic refresh. PR #125 adds a 30-second timer while the homepage is visible and an immediate refresh on tab visibility restoration. It only calls the local health and data-quality endpoints; it does not claim to probe exchanges.
- The Hourly Research UI stated "Automatic Research · Hourly Target", "Waiting for scheduled report", and computed a "next scheduled check" from the report timestamp. The checked-in workflow is manual-dispatch-only. PR #125 corrects the wording and shows the returned server cache state/age. "Reload latest report" does not force upstream regeneration; it reloads the latest server snapshot.
- The Technical Analysis renderer directly called `.toFixed()` on RSI, MACD, MACD signal, ATR, momentum and realized-volatility values, and dereferenced nested Bollinger/support/resistance fields without null checks. PR #126 replaces these paths with null-safe formatters and missing-field handling. The new regression cases are committed but not executed.

### Additional data-integrity issue found during source review
The main-branch Bybit adapter validates individual OHLCV bounds but accepts kline result payloads without requiring the response-level symbol/category and accepts recent-trade rows with a missing symbol. PR #127 adds fail-closed identity validation and fixtures, and extends the shared indicator engine to reject missing/null/boolean/non-finite OHLCV, negative volume, non-positive prices, inconsistent high/low bounds, malformed rows and mixed/non-boolean finality metadata. This is a source-level fix only; exact-head CI is blocked and no live Bybit response has been verified.

The existing Binance Spot adapter validates positive OHLC prices and non-negative volume but does not independently enforce the full candle relation (high must bound open/close/low and low must bound open/close/high). The Bybit primary path revalidates OHLCV in its builder; the Binance Technical Analysis path remains secondary and should receive equivalent validation if it is retained. This is not a reason to bypass Binance restrictions.


## 13. Production Render inspection (read-only, 2026-12-25 UTC)

- Service: `crypto-live-data-network-api` (`srv-dcme15bl550s738dak50`), public URL `https://crypto-live-data-network-api.onrender.com`, branch `main`, root directory `/`, Python start command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
- Current GitHub `main` is `f68c0899146cceadf22e15695b90d58fb5ed0d92`. Comparing deployed commit `f36c456d9daba2ee373a981953fba6f6c0f85a5e` with `main` shows 4 commits ahead, all documentation-only changes; no application-code drift was found. Render reports the service as `not_suspended`; latest deployment `dep-dcn6puks728c73dd8d2g` is `live` at commit `f36c456d9daba2ee373a981953fba6f6c0f85a5e` (2026-12-25 13:18:26Z). No later deploy was listed. Auto-deploy is `no`, so PR branch updates do not deploy automatically.
- Service is on the free plan with one instance in Singapore; health-check path is `/api/v1/health`; IP allowlist is `0.0.0.0/0`; PR previews are off.
- Render service-level environment-variable key listing returned an empty list. Linked environment groups are not included in that listing, so this does not prove there are no inherited variables/secrets.
- Application logs show repeated internal `GET /api/v1/health` responses returning 200 through 17:50:16Z, followed by a graceful process shutdown at 17:50:21Z. No later app logs were returned for the queried window; the Render events query returned no restart/failure/deploy events in that same period. The exact shutdown reason is therefore UNVERIFIED.
- Metrics for the queried hour showed low CPU and roughly 69–86 MB memory. HTTP request-count and latency series were empty, so they do not establish external user/API availability.
- The public health and data-quality URLs could not be opened by the available external web client. Therefore the production endpoint's reachability from ChatGPT or a normal external client remains UNVERIFIED. A Render deployment marked live is not proof of live provider connectivity or external API accessibility.
- No production settings, environment variables, deploys, or service state were changed during this inspection.


## 14. Provider licensing decision — updated official terms review (2026-12-25)

The project is non-commercial, but non-commercial intent does not itself grant public redistribution or AI-use rights.

### Coinbase — blocked for this project/ChatGPT use absent written consent

Coinbase Market Data Terms of Use (last updated 2026-08-07) state that the license is for the user/entity's personal or research purposes and may not be used to build an application for other end users (section 2); they prohibit redistributing/displaying Market Data or Derived Works to third parties outside the organization (section 3.2); and expressly prohibit use by the user or a third party for AI/ML model, chatbot, agent or automated-system development, validation, improvement or other AI-technology purposes (section 3.5). Written consent is required. This directly conflicts with the project's public dashboard and ChatGPT research purpose. Do not use Coinbase data in ChatGPT or publicly display/redistribute it absent written consent.
- Official terms: https://www.coinbase.com/legal/market_data

### Bybit — project-owned API wrapper not cleared; first-party AI integration is a distinct option

Bybit's API Terms & Conditions grant a limited, revocable, non-sublicensable API license (section 5.1), prohibit replicating Bybit products/services (section 6.5), and state that an API client must not repackage or resell the API or Service Data (section 6.7). A public project endpoint that republishes raw Bybit candles/trades is not cleared by the non-commercial purpose alone. Obtain written permission before exposing the project-owned Bybit feed.
- Official API terms: https://www.bybit.com/common-static/compliance/legal/BYBIT/df1923006718fbba8ba70d7d762b9866.pdf

Bybit separately publishes a first-party AI Integrations privacy policy describing read-only, no-account/no-authentication integrations that query public market data and return the response to AI platforms such as ChatGPT; it says the integration does not use data for model training. This is a materially different provider-operated route, not a license for this project to repackage Bybit data. Its actual availability/setup in the owner's ChatGPT client has not been tested.
- Official Bybit AI integrations privacy: https://agent.bybit.com/mcp/privacy
- Bybit official MCP announcement: https://www.bybit.com/en/press/post/bybit-ai-expands-to-infrastructure-layer-with-official-mcp-release-for-multi-agent-trading-blt11731f3b30877c7e

### Binance — public hosted feed remains a licensing gate

Binance's API Market Data Terms (version 1.0, last updated 2026-12-04) permit specified non-commercial research uses, but section 4.3 prohibits licensing, sublicensing, selling, renting, leasing, hosting, or commercially exploiting the datasets or derivative real-time/historical data feeds; section 4.5 requires attribution and share-alike licensing for redistributed derivatives; section 7.2 prohibits automated queries designed to circumvent rate restrictions. The project must not bypass HTTP 418/403/429/451 or expose a hosted feed unless the actual deployment/use is confirmed permitted or Binance gives written permission.
- Official Binance terms PDF: https://bin.bnbstatic.com/static/cms/cg08ou2ak0tn7mcplvfg/file/357e770240217327e18cb0709bffb5012253c00efaa7b52eb96add4d2fdb99c9.pdf

A Binance public-data repository copy contains an additional AI-processor clause not present in the official PDF reviewed above. Treat this as a source conflict; do not rely on the more permissive text until Binance confirms which terms govern the specific REST API use.

### Aggregators

- CoinPaprika Free is described as personal use only; its published pricing/terms say public display or redistribution requires an Enterprise licence.
- CoinLore API docs describe free attributed access, while its Terms of Use restrict copying/redistribution absent express written consent. This remains unresolved; attribution alone is insufficient.

### Release decision

No provider is currently cleared for a public, project-hosted raw market-data feed to ChatGPT. Keep provider-facing project endpoints fail-closed or explicitly disabled until written permission or a clearly applicable licence is obtained. The Bybit first-party AI integration is a possible direct market-data route for ChatGPT, but it is not a verified integration of this project and must be tested separately. Do not enable any trading/account APIs.

## 15. PR #121 disposition after detailed review

PR #121 is **useful but not essential; do not merge wholesale**. Its good parts include default-off `BYBIT_DATA_ACCESS_ENABLED` and `COINBASE_DATA_ACCESS_ENABLED` gates and a reusable candle-continuity validator. However:
- Its public signal uses 1h/4h/1d, not the required 1h/4h/6h.
- It still emits BUY/SELL while the 4h activation condition is pending and uses a "high confidence" label without historical validation; PR #123's stricter classification supersedes this.
- It adds an hourly scheduled workflow with `contents:write` and pushes research artifacts to `main`; this is an ongoing repository mutation and potential Actions usage, not approved for this deadline.
- It adds an additional CORS origin whose ownership/need is not verified against the authorized production frontend.
- The 934-line application diff overlaps several other PRs and increases merge risk.
Retain the provider gates and candle helper as candidate components for later extraction after tests and licensing review. Do not merge PR #121 as a unit.


### Additional Render request-log evidence

- Render app logs include repeated external requests to `/api/v1/candles/coinbase/BTC-USD?granularity=ONE_HOUR` that returned HTTP 200 on 2026-12-24. This confirms the Coinbase candle endpoint was publicly reachable and returned successful HTTP responses at that time; it does not prove the observations were fresh or that redistribution/AI use was licensed.
- Render app logs also include external requests to Binance `/api/v1/last-trade/binance/*`, `/api/v1/analysis/binance/*`, and `/api/v1/stats/24h/binance/*` returning HTTP 503 on 2026-12-24 and 2026-12-25. The application logs do not include the underlying provider error/status, so the reason for these 503 responses is not confirmed by Render logs. Separate owner-supplied UI evidence reported Binance HTTP 418 and zero completed candles; treat that as historical owner evidence, not a fresh provider probe.
- Searching application logs for explicit `418 Client Error` / `HTTP Error 418` messages returned no records. No Bybit request or successful Bybit candle/trade retrieval was observed in the queried Render logs.


## 16. Targeted local test evidence

A local isolated harness was assembled under `/tmp/crypto-targeted` because a full repository clone could not be fetched from GitHub in the container (DNS/network resolution failure). Exact source files were fetched from PR branches and tested without contacting an exchange:

- `tests/test_indicators.py` from PR #127: 13 passed.
- `tests/test_bybit_signal.py` from PR #123: 16 passed.
- `tests/test_bybit_signal_api.py` from PR #123: 3 passed using FastAPI TestClient, including a successful source-aware potential-setup response.
- 12 request-budget regression cases exercised the PR #123 `GlobalRequestBudgetMiddleware`, including isolated 6/min Bybit budget, shared scope, sliding-window expiry, and private-only rule behavior.
- Six additional local adapter contract cases exercised the exact PR #127 `BybitAdapter` source for matching/mismatched response symbol/category and recent-trade symbol/freshness. The harness used a minimal `ExchangeDataError` stub to satisfy the adapter import.
- Command: `PYTHONPATH=. python -m pytest -q tests/test_indicators.py tests/test_bybit_signal.py tests/test_bybit_adapter_local.py tests/test_bybit_signal_api.py tests/test_request_budget.py`.
- Result: **50 passed in 0.38s** (Python 3.13 environment).

This is targeted local evidence, not a full repository suite, not a full application integration test, and not live exchange connectivity. The request-budget test harness recreated the branch test cases; the adapter harness used a minimal exception-class stub. The full repository test suite and frontend Node tests remain unexecuted. Exact-head GitHub Actions runs continue to fail before any job steps/logs; their precise cause is not exposed.


### Frontend JavaScript targeted checks

Using the fetched PR #126 source in a local V8 harness:
- Full `app/web/app.js` and `tests/frontend_market_data.test.cjs` both compiled successfully.
- Formatter checks confirmed null/undefined/boolean/NaN are unavailable, valid numeric zero remains zero, and null prices/indicators render as `—`.
- `renderHourlyResearch` rendered null RSI and momentum as `—`, not numeric zero.
- `startHomeHealthRefresh` was exercised with mocked browser objects: 30-second interval configured; refresh ran only while the page was visible and on the home view; tab visibility restoration triggered a refresh.
- These are targeted V8 checks with mocks, not the full Node test suite, not a real browser session, and not a mobile-device layout test.


## 17. Security, privacy and access-control assessment

- The production Render service is publicly accessible. The application has an opt-in `AccessControlMiddleware`, but `APP_ACCESS_MODE` defaults to `public`; Render's service-level environment-variable listing was empty. Therefore private access control is not enabled in the inspected production configuration. The health endpoint is intentionally public.
- The middleware supports HTTP Basic auth in private mode and fails closed when configured incorrectly, but switching production to private would block public website/API access. No such change was made; owner approval is required before changing the production access model.
- CORS is not authentication. The current allowlist contains localhost plus an external origin whose ownership/need is not verified against the authorized project. Do not add further origins; review/remove the unverified one only with owner approval to avoid breaking a required client.
- The API has no user identity or API-key separation in the inspected public mode. The request budgets are process-local and shared across all visitors, not per-user; they are an abuse/cost guard, not access control.
- No database or persistent AI-memory store is referenced in the production `app/main.py`; the app uses in-process TTL caches. The private AI memory feature discussed in an unmerged draft PR is not deployed. There is no production private-memory data store to audit or isolate.
- Render's service-level environment-variable list is empty; linked environment groups were not visible in that listing, so inherited secrets remain unverified. No secret values were exposed.
- No automatic trade execution was found in the Bybit research endpoint; it explicitly sets `execution_enabled=false` and `is_trading_signal=false`. No trading credentials were found in the service-level environment listing.
- Security status: PARTIALLY VERIFIED. Production access is public; private-mode behavior is implemented but not configured. No production access-control, CORS, secret, or deployment setting was changed.


## 18. Complete open pull-request triage (current GitHub open list)

The repository currently has ten open PRs. Classification and release decision:

| PR | Classification | Decision |
|---:|---|---|
| #90 | DUPLICATE / UNSAFE TO MERGE WHOLESALE | Broad candle/server-time/Hourly Research changes overlap #115, #117 and #119. Contains an extra CORS origin not verified for the authorized frontend and archive/scheduling dependencies outside the current approved scope. Extract only reviewed candle-finality logic; do not merge the full branch. |
| #115 | USEFUL | Focused Binance server-time finality and single-timeframe Technical Analysis hardening. Overlaps #90/#119 and remains untested on exact head; retain as a source for later consolidation, not a separate merge. |
| #117 | DUPLICATE | Useful on-demand research provenance/cache semantics, but overlaps #90 and #126, and its existing timeframe/data-provider flow is not the required Bybit-only 1h/4h/6h path. Prefer the smaller #126 UI correction and selected server-time logic only. |
| #118 | UNSAFE / OBSOLETE FOR THIS RELEASE | Adds a scheduled persistent publisher, GitHub write workflow, server-side read token and archive proxy. Conflicts with the on-demand-only release model and requires secret setup/ongoing workflow use. Do not merge or enable without explicit owner approval and a licensing-cleared source. |
| #119 | USEFUL | Private Binance analyst candle-finality/provenance hardening. It covers 15m/1h/4h/6h/1d rather than the primary 1h/4h/6h workflow, depends on Binance data rights and has no executed exact-head suite. Keep draft; extract only if the private analyst workflow remains in scope. |
| #121 | DUPLICATE / UNSAFE TO MERGE WHOLESALE | Provider gates and candle helper are useful, but the signal uses 1h/4h/1d, emits BUY/SELL before activation, adds an hourly main-writing workflow and an unverified CORS origin. PR #123 supersedes its signal logic. |
| #123 | REQUIRED FOR THE DESIRED 1h/4h/6h RESEARCH CONTRACT, BUT BLOCKED | Best-aligned Bybit Spot 1h/4h/6h signal endpoint; 16 builder tests, 3 API tests and 12 budget cases passed in targeted local harness. Do not merge/deploy until Bybit APIA §6.7 rights are cleared or the project switches to a separately approved first-party integration. |
| #124 | REQUIRED DOCUMENTATION | Emergency takeover audit, evidence ledger and step record. Documentation-only; no code or production change. Keep draft until owner review/branch policy permits merge. |
| #126 | REQUIRED UI STABILIZATION | Corrects stale process-health display, false hourly schedule claims and null-indicator crashes. Targeted V8 syntax/formatter/renderer/refresh checks passed; full Node suite and mobile browser remain unverified. |
| #127 | REQUIRED DATA-INTEGRITY HARDENING | Fails closed on Bybit response identity mismatch and malformed OHLCV/finality metadata. 13 indicator tests plus six adapter contract cases passed locally. Full suite/live Bybit connectivity and data rights remain unverified. |

### Consolidation decision

- Keep #123 as the single candidate for the required 1h/4h/6h research contract, subject to licensing.
- Keep #126 for the UI fixes and #127 for data integrity; do not merge until full exact-head tests can run and the licensing gate is resolved.
- Do not merge #90, #115, #117, #118, #119 or #121 wholesale. Reuse only reviewed, non-duplicated pieces when the target release actually needs them.
- Keep #124 as the documentation handoff.
- No PR has been merged, no branch force-pushed, no production configuration changed, and no deployment triggered during this takeover.

- Final exact-head CI checkpoint after the last audit and Bybit API-test commits: PR #123 run `51827424630` and PR #124 run `51827959965` and PR #126 run `51827862704` both completed `failure` with `steps=null` and `logs_url=null`. No test command executed; the precise runner failure reason remains unavailable.

- PR #126 final frontend regression: a targeted V8 run found and fixed a null `cache_age_seconds` conversion that would have displayed `0s`. The renderer now uses `finiteNumber`, and a regression test asserts `age unavailable`. Rechecked the updated `app.js` and test file: both compile; 13 targeted formatter/render/cache/refresh assertions pass. Full Node/browser/mobile tests remain unexecuted.

- GitHub's public Status API reported `All Systems Operational` at `2026-12-25T14:49:14Z` (`https://www.githubstatus.com/api/v2/status.json`). This reduces the likelihood of a broad GitHub Actions outage but does not verify repository/org Actions enablement, hosted-runner entitlement, usage limits or policy; those settings remain inaccessible through the connected integration.
