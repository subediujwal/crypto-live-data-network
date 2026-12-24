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


### 2026-12-24 — Shared continuous AI engineering mandate added
- Task: DOCS-AI-MANDATE-001.
- Owner request: improve the website layout and real-time data display, add background market analysis with evidence-based buy/sell research signals, fix defects, make the interface attractive and accurate, and provide a shared repository instruction for Claude and other AI contributors.
- Baseline: read `CLAUDE.md`, this record, README, architecture, and data-contract documentation on the current default branch. Repository currently documents FastAPI, Binance/Coinbase public data, chart/analysis APIs, and known limits: no persistent collector, no WebSocket consumer, no durable database, and candle/ticker verification limitations. These are README/documentation claims pending source and runtime verification.
- Open PR observed: #2, `fix/missing-market-values-display`, remains open and unmerged at inspection. Do not overwrite its branch; review its CI and diff separately.
- Decision: add an append-only shared mandate on a dedicated documentation branch; keep the project free-only, prohibit trading execution and secret handling, and require explicit deployment authorization. Background scanning must be honest about free-host sleep/restart and persistence constraints; no false promise of uninterrupted execution.
- Files changed: `docs/AI_AGENT_MANDATE.md` (new); `CLAUDE.md` (link to shared mandate).
- Tests: not run; documentation-only changes.
- Production: not checked; no deployment or infrastructure changes.
- Commit SHA: pending final documentation commit and branch/PR review.
- Remaining limitations: application code, real-time chart rendering, signal scanner, and the five requested candle intervals have not been changed or verified by this documentation task.
- Next: inspect source tree and latest CI/PR state; reproduce chart invisibility and the five known data defects; implement chart/data fixes first; then design and test the background research scanner within free-tier constraints.


### 2026-12-24 — Initial implementation audit after mandate
- Task: AUDIT-CHART-001.
- Reviewed the current `fix/missing-market-values-display` branch frontend, chart API route, Binance candle adapter, analysis code, frontend documentation, roadmap, and the latest PR #2 workflow runs.
- Evidence: frontend includes a canvas-based OHLCV renderer in `app/web/app.js`, chart panel sizing/visibility rules in `app/web/styles.css`, and calls `loadChart()` on initial page load. It requests the Binance/Coinbase candle endpoints and refreshes the latest REST chart snapshot every 30 seconds while the page is visible. The chart is explicitly labelled candle-bucket data and not latest-trade verified.
- Evidence: Binance candle adapter returns OHLCV plus `is_closed`, `received_at`, `data_status=timestamped_candles`, and `live_verified=false`. Indicator code filters out candles that are not explicitly closed when the finality flag exists.
- CI evidence: PR #2 head commit `a60cbf58372a993ca55b77c3022397ae4f2b2735` has completed successful GitHub Actions runs for “Frontend regression tests” and “Tests” at inspection time.
- Production check: direct production homepage and candle endpoint could not be opened by the available web inspection tool; no production rendering or live-feed verification is claimed.
- Decision: do not make a speculative chart-code change without a reproducible runtime failure. Next investigation must obtain browser/production evidence (canvas dimensions, console/network response, API candle count and response) and reproduce the blank chart. Add a robust regression test for the proven root cause before changing renderer code.
- Files changed in this audit: none.
- Tests: no new tests run; existing PR #2 CI evidence recorded above.
- Documentation branch: `docs/continuous-ai-engineering-mandate`; PR #3: https://github.com/subediujwal/crypto-live-data-network/pull/3.
- Mandate documentation commit: `fd8e350eb7d2819386cb63565b8d54564ee4bc9b` (latest documentation branch commit at audit time).
- Remaining limitations: no browser visual verification, no confirmed root cause for the user's invisible chart, no true WebSocket stream, and no verified continuously running scheduled scan on the free hosting plan.
- Next action: inspect GitHub Actions and signal workflow implementation/configuration; verify whether the scheduled scanner can run within free limits; reproduce and fix the chart display issue before claiming it solved.
