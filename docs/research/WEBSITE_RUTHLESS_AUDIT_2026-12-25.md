# Ruthless Website and Project Audit — 2026-12-25

**Repository:** `subediujwal/crypto-live-data-network`  
**Audit base:** `main` at `f68c0899146cceadf22e15695b90d58fb5ed0d92`  
**Production service:** `crypto-live-data-network-api` (`srv-dcme15bl550s738dak50`)  
**Latest live deploy observed:** `dep-dcn6puks728c73dd8d2g`, commit `f36c456d9daba2ee373a981953fba6f6c0f85a5e`  
**Audit branch:** `audit/website-ruthless-review-20261225`  
**Scope:** read-only source, GitHub workflow/PR, and Render operational audit. No application code, secrets, Render settings, deployment, merge, paid resource, or trading action changed. The old `subediujwal/New-research` project was not inspected or modified.

## Executive verdict

**Not production-complete.** The repository contains a substantial source-aware API and website, but the project has accumulated more features than it has verified end-to-end. The main risks are not visual polish: data rights, false operational expectations, stale UI state, unfinished candle verification, unmerged feature branches, and the absence of a successful full test run.

The site is live as a Render service and the site-wide dark theme was deployed. That is not proof that all sections work, that live providers are reachable, or that ChatGPT can reliably consume the data. No end-user browser session or live provider smoke test was completed in this audit.

## Production and repository evidence

- Render reports the API service as **live**, Free plan, one instance, Singapore region, auto-deploy disabled, public IP allowlist `0.0.0.0/0`, and health path `/api/v1/health`.
- Latest live deploy is commit `f36c456d9daba2ee373a981953fba6f6c0f85a5e`. Current `main` is `f68c0899146cceadf22e15695b90d58fb5ed0d92`, four commits ahead. The compare result contains no application-file changes, so the live application code is at the current main application-code baseline; the difference is documentation commits.
- Render showed low CPU and roughly 74–86 MB memory in the inspected samples. HTTP request-count and latency metrics were empty. The queried seven-day request/error log windows returned no entries. Empty logs/metrics are **not** evidence that provider requests succeeded or that the site is error-free.
- The external Render URL and its health/data-quality/OpenAPI endpoints were inaccessible to the available web retrieval client. No real user-browser smoke test could be completed.
- Latest main push workflow runs `51817737583` and `51814950347` both concluded failure. Their jobs returned `steps: null`, `logs_url: null`, and no runner assignment. No checkout, dependency install, JavaScript check or pytest command ran. This is a CI provisioning failure, not evidence that test assertions passed or failed.
- GitHub search returned **29 open PRs**. Several branches touch the same high-churn files (`app/main.py`, `app/web/app.js`, `app/web/index.html`, `app/request_budget.py`, tests and shared analysis modules). Merging them wholesale would be unsafe.

## Findings by severity

### P0 — Release blockers

#### F-01. Provider data rights are not cleared for the public site or AI use

The repository's own issue #114 records unresolved restrictions:
- Coinbase Market Data Terms were reviewed as restricting third-party display/redistribution and use of data to develop, train, validate, benchmark or otherwise improve AI/ML systems without prior written consent. This conflicts directly with a public site and the project's ChatGPT-facing purpose.
- CoinPaprika Free is documented as personal-use only, with customer-facing display/redistribution requiring Enterprise rights.
- CoinLore API v2 documentation appears permissive with attribution, while its generic Terms of Use restrict copying/redistribution without express written consent. The precedence and scope are unresolved.

There is also an internal code/documentation contradiction: `app/main.py:data_quality()` and the CoinLore adapter docstring say CoinLore permits free personal and commercial use with attribution, while `docs/DATA_CONTRACT.md` says generic terms prohibit redistribution without express written consent. This is not a settled license position.

**Impact:** The public website currently displays provider-derived data, while the project's AI integration objective depends on provider data. Attribution alone does not resolve this.  
**Required:** Obtain written permission for the actual display/AI-processing use, or replace each affected source with a clearly licensed alternative. Keep this release gate open.

#### F-02. The core ChatGPT integration is not proven

`/assistant/market/{symbol}` is an HTML rendering of the existing research summary with `no-store` and `noindex`. The code and docs correctly describe it as a transport compatibility layer, not a custom ChatGPT connector. The current web retrieval client could not fetch the Render host. No supported connector/MCP integration to this API was verified.

**Impact:** The website is not yet demonstrated to provide ChatGPT with reliable, repeatable live data in this environment.  
**Required:** Implement/enable a supported integration path, then test real requests from the intended ChatGPT workflow and retain source/freshness evidence.

#### F-03. No full exact-head automated test suite has been executed

Current main's latest Actions jobs failed before runner allocation. Existing static checks and syntax checks are useful but are not substitutes for pytest, Node regression tests, API integration tests or browser QA.

**Impact:** Regressions in shared routing, adapters, UI, security and data normalization may be present without detection.  
**Required:** Restore an approved free CI/local test runtime. Run `node --check app/web/app.js`, `node --test tests/frontend_market_data.test.cjs`, and `pytest -q` on the exact candidate commit. Do not pay for runners without owner approval.

### P1 — High-priority correctness and product gaps

#### F-04. Hourly Research UI claims scheduling that the backend does not provide

The current `app/main.py` implementation calls `_generate_hourly_research_snapshot()` on demand and stores the result in process-local memory. The history route explicitly reports `storage: process_local`; Render sleep/restart clears it. The current HTML still says “Automatic Research · Hourly Target”, “Waiting for scheduled report”, “Next scheduled check”, “Last 24 runs retained”, and says a scheduled GitHub Actions workflow publishes the report.

The current “Refresh report” button calls `loadHourlyResearch(true)`, but the `true` value only bypasses the browser's one-load guard. The request URL does not include `force=true`; the API therefore returns the existing cached report while its TTL is valid. The UI button does not force a new provider collection.

**Impact:** Users can believe a report is being generated hourly and that refresh obtains new market data when neither is guaranteed.  
**Required:** Either build and verify a real scheduler plus durable archive, or relabel this honestly as on-demand cached research and change the button to “Reload latest report”. Do not display a scheduled next-run time unless a real schedule exists.

#### F-05. Homepage “LIVE-VERIFIED” price status can remain on screen after it becomes stale

`loadPrices()` is called on initial homepage load and when Market Overview is opened. It fetches Coinbase recent trades and displays `LIVE-VERIFIED` plus an event age. There is no periodic refresh or age-state timer. The displayed status and age therefore remain frozen even after the observation passes the 30-second freshness threshold.

**Impact:** A price that was fresh at page load can continue to look live-verified indefinitely in an open tab. This is a data-integrity UI defect, even though the API correctly verified it at request time.  
**Required:** Either add a bounded/manual refresh with visible last-fetch age and an automatic stale transition, or remove the current live label after its verification window expires. Never leave a stale value visually marked live.

#### F-06. Top 100 rows do not reliably open coin profiles

The primary Top 100 source is CoinPaprika, whose asset IDs are slug-style identifiers. In `renderTopCoins()`, the asset name is turned into a profile link only when `coin.id` matches a numeric ID. The homepage market-board rows have a separate click handler that resolves slugs through CoinLore search, but the Top 100 table rows do not use that resolver or a delegated row handler.

**Impact:** Primary-source Top 100 rows can render as plain text rather than opening the research profile, while the home-board shortcut behaves differently.  
**Required:** Reuse one safe, exact-identity profile resolver for both components. Keep ambiguous ticker/no-match cases unavailable; do not guess.

#### F-07. Technical Analysis still has incomplete candle-integrity and provenance checks

The current main-branch audit record and implementation show that `_get_binance_analysis_payload()` obtains candles without passing Binance server time. The adapter therefore classifies candle completion using local receipt time on this route. The main path also lacks the strict fixed-interval continuity validation described in the pending Technical Analysis work. The UI renders indicator values but does not show source, receipt, cache age and completion-time reference.

The current frontend `loadAnalysis()` directly calls `.toFixed()`, `.toUpperCase()` and nested property access on returned indicators. A null/missing indicator can throw and replace the entire result with one generic “Analysis unavailable” message.

**Impact:** Incomplete or malformed candle windows can be treated as more trustworthy than warranted, and a single missing indicator can hide all valid indicators.  
**Required:** Integrate the shared server-clock/continuity work after review, return finality/provenance metadata, and render each missing indicator safely. PR #115 is draft and unverified; do not assume it is production-ready.

#### F-08. The main public signal timeframe does not match the owner's 1h/4h/6h requirement

Main's public `/api/v1/analysis/signal/{symbol}` and its UI use 1h/4h/1d. Issue #122 records this mismatch. PR #123 adds a separate Bybit Spot 1h/4h/6h path with same-venue candles and trade checks, but it is draft, has no verified exact-head CI, and has no live Bybit smoke result.

**Impact:** The existing public signal is not the requested 1h/4h/6h analysis.  
**Required:** Keep the 1h/4h/6h Bybit path separate from Binance restriction handling, complete tests and live read-only verification, then integrate the UI deliberately. Do not label 1h/4h/1d as 1h/4h/6h.

#### F-09. The data-quality endpoint is configuration metadata, not a live health check

`/api/v1/data-quality` returns `configured_not_checked`, hardcodes `sources_configured: 7`, and explicitly says it does not probe upstream connectivity. The homepage does call the endpoint but primarily displays “API online” and the configured-source count. A “SOURCE CHECK” visual label risks implying provider connectivity has been checked.

**Impact:** Application health can be confused with exchange/provider health. A healthy FastAPI process can coexist with Binance/Bybit/Coinbase access failures.  
**Required:** Keep process health and provider health visually separate. Either probe sources with bounded, cached health checks or explicitly label the section “Sources configured — not checked”.

#### F-10. Private AI Memory cannot be safely enabled as a private workspace alongside a public site using the current global access mode

The current `AccessControlMiddleware` applies HTTP Basic authentication to the entire dashboard, static assets and all API routes whenever `APP_ACCESS_MODE=private`, except the health endpoint. The draft memory PR #116 also requires private mode. Enabling it on the single shared service would therefore make the public website and public APIs private too.

The proposed GitHub-backed encrypted snapshot is not runtime-verified; its token/key are not configured in production. Git history also retains prior encrypted snapshots, so deletion from the current snapshot is not cryptographic erasure of old history.

**Impact:** The private memory feature is not yet a deployable isolated owner-only workspace on the existing public site.  
**Required:** Design an explicit public/private boundary (separate service or narrowly scoped authenticated memory routes with a reviewed threat model), configure keys server-side, test recovery and backup, and document Git-history retention. Do not switch the whole service to private mode without owner approval.

#### F-11. Shared global request budgets allow one visitor to exhaust capacity for everyone

The current request middleware deliberately shares process-local budgets across all visitors and does not use a verified client identity. This is documented in code, but on a public service a single visitor can consume the shared 6/minute signal or other route allowance and deny other visitors access. The budgets also reset on process restart. The public Top 10,000 refresh POST is not listed in `DEFAULT_GLOBAL_REQUEST_BUDGETS`; its internal single-worker and retry cooldown are useful safeguards but do not provide per-client fairness.

**Impact:** No user fairness or durable abuse control; shared limits can be exhausted by one visitor.  
**Required:** Keep the shared limit as a coarse upstream-cost guard, add a trusted edge/client rate-limit layer only when the proxy identity is verified, and put explicit bounded controls around expensive refresh triggers. Never trust arbitrary forwarded headers.

#### F-12. Market mover requirement is only partially met

The current homepage renders up to five gainers and five losers from the Top 100 snapshot. The master checklist's owner-priority task calls for separate Top 10 gainers and Top 10 losers inside the Market section. PRs #94/#95 are still open and not integrated into main.

**Impact:** The existing homepage mover cards do not complete the requested Market-section Top 10 feature.  
**Required:** Decide whether the intended deliverable is Top 5 homepage cards or Top 10 Market panels, implement the latter if still required, and keep the universe explicitly scoped to the returned provider set.

#### F-13. Historical strategy validation is still only a foundation

PR #99 adds a calibration evaluator foundation but is unmerged and does not generate forecasts, persist a forecast ledger or establish predictive accuracy. The current signal evidence score is not a probability and there is no verified walk-forward performance report.

**Impact:** The site can display conditional scenarios, but it cannot substantiate a profitability or calibrated-probability claim.  
**Required:** Build an out-of-sample, no-look-ahead evaluation harness with fees, spread, slippage, funding, drawdown, sample size and baseline comparison before any performance claim.

### P2 — Usability, accessibility and maintainability

#### F-14. Browser and mobile visual verification is still missing

The site-wide dark theme was merged and deployed, but no end-user desktop/iPhone Safari visual verification was established in this audit. Static CSS checks cannot prove layout, contrast, clipping, touch target sizing or chart behavior on a real device.

#### F-15. Canvas charts lack an equivalent accessible data table

The chart canvases have labels, but the checklist still calls for a tabular alternative and keyboard-accessible chart controls. A canvas label does not expose individual OHLC values to screen readers.

#### F-16. Documentation has drifted and is internally inconsistent

`docs/AI_PROJECT_MEMORY.md` still presents the homepage redesign as unfinished and does not include the later site-wide dark-theme production deployment. `README.md`, the handoff and checklist contain historical references to the separate New-research application and old deployment plans. Some are useful history, but current architecture and off-limits boundaries are easy to confuse. The handoff is very long and contains repeated checkpoint sections.

**Impact:** Future agents can work from stale status, repeat work or select the wrong website boundary.  
**Required:** Maintain one concise current-state section, move superseded details into dated history, and make the canonical current website explicit. Never modify `subediujwal/New-research` without the owner's explicit reversal of that restriction.

#### F-17. The current website still has feature gaps despite the large PR count

The current main UI does not include the draft all-market scanner (PR #103), AI Future Trade/scalping workspace (PR #107), private memory (PR #116), or the Bybit 1h/4h/6h signal (PR #123). Their existence in draft branches is not a shipped feature.

## Step-by-step master checklist assessment

| Master step | Audit status | Reason |
|---|---|---|
| 1. Stabilize feature branch | **Blocked** | 29 open PRs, overlapping branches, no successful exact-head CI |
| 2. Verify research routes/contracts | **Partial** | Source contracts exist; live endpoint and provider connectivity not verified |
| 3. Search and coin coverage | **Partial** | Global search is implemented; Top 100 profile navigation gap and coverage/licensing remain |
| 4. Source-verified research | **Incomplete** | 1h/4h/6h path not in main; live source verification incomplete |
| 5. Signal quality | **Partial** | Fail-closed rules exist; timeframe mismatch and full integrity/operational verification remain |
| 6. Historical validation | **Incomplete** | No verified out-of-sample performance or persisted forecast ledger |
| 7. Usability/accessibility | **Incomplete** | No device visual QA; chart table alternative missing; stale-live UI risk |
| 8. Scheduling/history/operations | **Incomplete** | Hourly feature is on-demand and process-local, not durable scheduled publication |
| 9. Security/access/licensing | **Blocked** | Provider permissions unresolved; private/public boundary not designed for memory workspace |
| 10. Release verification | **Incomplete** | Deployment is live, but provider smoke, browser QA, exact-head tests and licensing gates are outstanding |

## What is genuinely good

- The main service has a coherent FastAPI + native HTML/CSS/JavaScript architecture.
- Source identities are generally separated; aggregated quotes are not deliberately mislabeled as exchange trades.
- Binance restriction responses are treated as restrictions, not as a reason to bypass them with another venue.
- Recent-trade freshness and candle timestamp semantics are explicit in several adapters.
- The public signal is read-only; no account endpoints or order execution are present.
- The site-wide dark theme was deployed successfully as a Render deploy.
- The service is still on the Free plan; no paid resource or secret was created in this audit.

## Recommended repair order

1. **Freeze feature sprawl.** Do not merge 29 PRs. Select one canonical branch per shared concern and close/supersede duplicate branches only after preserving unique work.
2. **Resolve provider permissions and AI-processing rights.** Replace or disable uncleared data paths until written permission or a clearly licensed source exists.
3. **Fix data-integrity UI defects:** hourly scheduling/refresh wording, stale-live price state, Top 100 profile links, and null-safe Technical Analysis.
4. **Finish strict candle integrity and the requested Bybit Spot 1h/4h/6h path** with deterministic unit/API tests and real read-only source verification.
5. **Restore a test runtime.** Run the full backend and frontend suites on one exact candidate SHA.
6. **Design the private memory public/private boundary** before any runtime configuration or deployment.
7. **Prove ChatGPT integration** using a supported connector or a verified browser-readable route in the actual intended client.
8. **Complete iPhone Safari and desktop visual/accessibility QA**, then record exact deployed SHA and rollback path.

## Release decision

**NO-GO for declaring the complete system finished.** The currently deployed site-wide dark theme is live, but the system as a whole remains incomplete. Do not deploy or merge feature work based on this audit. No production mutation was performed. Re-audit each finding after a verified fix and exact-head test run.
