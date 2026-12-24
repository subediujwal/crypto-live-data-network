# Analyst and signal foundation review

**Review date:** 2026-12-25  
**Target baseline:** `main` at `45e453e6962c7330d0596e20b72986a6f1361890`  
**Reviewed proposal:** historical PR #2 and stacked PR #4; no proposal code has been merged into current `main`.

## Decision

Do not merge PR #2 or PR #4 wholesale. The analyst/scanner/signal proposal has useful research-only components, but it was authored against an older, diverged application state. Porting the UI before repairing the report contract would expose misleading quality and cross-quote scenarios. First establish a correct, independently tested analyst contract; only then add API routes, persistence, scheduling and UI.

## Existing current-main foundations to reuse

- Binance Spot adapter already validates symbols, candles and recent-trade event timestamps.
- Coinbase recent-trade adapter provides USD event-time observations.
- Bybit and Kraken read-only market adapters already exist.
- `app/analysis/indicators.py` already provides deterministic indicators and market-structure fields.
- Current API already has single-timeframe and 1h/4h/1d multi-timeframe analysis, on-demand AI research summaries and a separate read-only Binance Futures research adapter.
- The Top 10,000 directory, per-coin profile route, separate-tab navigation and CoinLore daily candlestick chart are already present. Do not rebuild these as part of the signal feature.

## Useful proposal components

- Five requested analysis intervals: 15m, 1h, 4h, 6h and 1d.
- A bounded Binance USDT-pair scan universe, with stablecoin and leveraged-token exclusions.
- Volatility and breakout scanners based on completed candles.
- Conditional research scenarios with reference levels, invalidation, targets and an evidence score explicitly marked as not a probability.
- Conservative signal outcome evaluation: a completed 4h close is required to activate; intrabar stop/target collisions are marked ambiguous rather than guessed.
- A versioned private GitHub archive branch, with local SQLite explicitly labelled ephemeral.
- A four-hour GitHub Actions workflow whose recurring schedule is disabled unless an explicit repository variable enables it; manual dispatch remains available.

These are design inputs, not accepted implementation. The old branch's historical CI success does not prove compatibility with current `main`.

## Correctness issues to fix before porting

### 1. Quote-currency mismatch can contaminate scenario levels

In the proposed `get_ai_analyst_report`, candle analysis is built from the requested Binance pair. For a symbol such as `BTCUSDT`, the report then gathers Binance/Bybit USDT observations and Coinbase/Kraken USD observations. `build_analyst_report` sorts Binance first, then Coinbase, then Bybit, then Kraken, and chooses the first verified observation as the reference price.

If Binance is unavailable but both Coinbase USD and Bybit USDT are available, Coinbase USD can be selected ahead of Bybit USDT. The selected USD price is then compared with support/resistance and ATR derived from Binance USDT candles. These are different quote currencies and must not be mixed without an explicit, verified conversion.

**Required foundation:** carry the candle quote currency in the analyst input contract. Select a reference trade only from the same quote currency. If no matching fresh trade exists, withhold scenarios. Keep all other venue observations visible as separate comparisons.

### 2. Cross-venue spread lacks event-time alignment

The proposal groups verified prices by quote currency, but calculates spread without checking the time difference between provider event timestamps. Two trades can each be within their individual freshness windows yet represent materially different moments.

**Required foundation:** calculate spread only for same-base, same-quote observations within a documented maximum event-time skew. Otherwise return `spread=null` with an explicit reason and award no exchange-agreement score.

### 3. “Verified” conflates fresh trades with historical candle coverage

The proposal marks overall `data_quality.status="verified"` when all five candle analyses succeed and at least one recent trade is fresh. The timeframe rows themselves have `live_verified=false` because they are historical candles. The UI displays the top-level status as “VERIFIED”, which can be read as verification of the entire report.

**Required foundation:** separate at least:
- candle coverage/completeness;
- recent-trade freshness and venue;
- quote/time alignment;
- scenario eligibility.

Do not label the whole report `verified`. A fresh reference trade does not make historical candles live-verified.

### 4. Duplicate timeframe rows can inflate completeness and confidence

The proposed analyst counts successful rows rather than distinct required timeframe keys. Its per-interval lookup overwrites duplicate keys, while completeness and alignment still count duplicates. Five duplicate rows could therefore satisfy the five-row completeness check while omitting required intervals; confidence components can also exceed their intended bounds.

**Required foundation:** validate exactly one row per required timeframe. Reject or explicitly degrade duplicate/unknown intervals. Compute coverage from the distinct required timeframe set and enforce a score range of 0–100.

### 5. Missing indicator fields are treated as negative evidence

The proposed confidence calculation adds false votes when RSI or MACD values are missing and assigns a fallback structure vote when breakout/market-structure evidence is absent. Missing data is not bearish evidence and should not be converted into a directional vote.

**Required foundation:** count only available, valid observations in each component. Report component coverage/denominators and keep missing evidence unknown. Keep data completeness as a separate score component.

## Operational and security gates

- The current Render service is reachable from `0.0.0.0/0`; the user has not yet decided whether the website should be private or public.
- Current `main` does not implement authentication or general endpoint rate limiting. Proposed scanner and analyst routes can trigger multiple upstream requests; do not expose them before request-cost bounds, caching and access controls are designed.
- The proposed SQLite path is `/tmp` and is ephemeral on Render. It must never be presented as durable.
- The proposed durable archive is a private GitHub branch. The Render API needs a server-side read-only `GITHUB_ARCHIVE_TOKEN` to read it. No token has been configured or authorized; do not invent or request secrets in code or logs.
- The proposed four-hour workflow is schedule-gated by `SIGNALS_SCHEDULE_ENABLED`; keep it disabled until private-repository Actions quotas, archive write behaviour and user approval are checked. A manual run is not proof of recurring operation.
- The old proposal's separate `app/exchanges/binance_futures.py` and futures endpoints overlap the current main's `binance_futures_research.py` capability. Reuse the current adapter and port only a demonstrably missing data contract; do not create duplicate futures stacks.
- The current app already has the coin profile and separate-tab directory navigation. Do not port duplicate directory/profile UI from the old branch.

## Required implementation sequence

1. [x] Define a versioned pure analyst input/output contract with quote currency, source identity, event/receipt timestamps, completed-candle coverage and explicit availability states.
2. [x] Implement timeframe de-duplication, quote-compatible reference selection, event-time alignment, missing-aware bounded evidence scoring and non-misleading quality states.
3. [x] Add unit regression tests for duplicate/missing/unknown timeframes, USD-vs-USDT mismatch, stale/skewed trades, wrong base assets, missing indicators, non-finite values and score bounds.
4. Integrate the analyst API on a fresh branch from current `main`, with bounded upstream requests, cache behaviour and rate-limit/access-control design.
5. Integrate scanners only after verifying completed-candle filtering, universe selection, request limits and partial-failure semantics.
6. Integrate signal lifecycle and archive only after validating activation, expiry, ambiguous bars, durable storage, archive token permissions and workflow quota.
7. Add UI only after API contract and quality semantics are stable. Show evidence scores as non-probabilistic and preserve explicit HOLD/insufficient-data states.
8. Run focused and full CI, review the final diff, update roadmap/project record/handoff, then ask separately before production deployment.

## Scope exclusions

No order execution, exchange credentials, private account endpoints, paid data, paid infrastructure, recurring schedule enablement, Render secret changes or production deployment are part of this review.


## Implementation status — pure analyst contract

A first current-main-compatible implementation now exists in `app/analysis/analyst.py` on branch `feat/analyst-contract-foundation`. It is intentionally not wired to an API route yet. The module:
- requires a same-base, same-quote, fresh recent-trade reference for scenarios;
- rechecks event age at report time and selects the newest eligible reference;
- computes cross-venue spread only within a configured event-time skew;
- excludes duplicate/unknown timeframes and computes coverage from distinct required intervals;
- separates candle coverage from reference-trade freshness;
- treats missing momentum/structure indicators as unknown and bounds evidence scores to 0–100;
- requires positive finite scenario levels and documents completed-4h-close activation.

The branch's GitHub Actions run `51671619703` passed: 170 backend tests, frontend syntax and frontend market-data regressions. API integration, request-cost limits, authentication/rate limiting, scanner, signal lifecycle, archive and UI remain pending.


## Final merge verification

The pure contract is merged into current `main` at `3438b0282223c2a5f1571db6b6cabbfe731a11dc`. PR #42 head CI run `51671816234` and post-merge main CI run `51671918147` both succeeded. Final test count: 171 backend tests passed (one existing warning), frontend JavaScript syntax passed, frontend market-data regression tests passed. The pure module remains unconnected to API/UI until access control and request-cost controls are resolved.


## Implementation status — private analyst API integration (2026-12-25)

The implementation merged to main in PR #73 wires the existing pure contract into `GET /api/v1/analysis/analyst/{symbol}`:

- Five Binance Spot timeframe analyses: 15m, 1h, 4h, 6h and 1d, 250 candles each.
- Reuses the existing 15-second single-timeframe candle cache and refreshes Binance, Bybit Spot and Coinbase recent trades for each report.
- Bybit recent-trade support uses the documented public `GET /v5/market/recent-trade` endpoint and validates exchange execution time, freshness, symbol, price, size and execution ID.
- The route is private-mode-only and protected by existing HTTP Basic authentication. A separate shared process-local private-only budget permits 3 requests per 60 seconds.
- Candle and trade failures/timeouts remain unavailable rather than being filled with estimates. The pure analyst contract enforces quote/base matching and event-time alignment.
- The report explicitly marks itself as research-only: no trading signal and no execution. Confidence remains a non-probabilistic evidence score.
- Exact-head CI run `51679083015` passed: 224 backend tests, frontend JavaScript syntax, and 22 frontend market-data regressions (one existing Starlette warning).
- PR #73 is merged to main at 646d1f40bf55ab0708b415e46ee076a74f4ae024. PR-head CI 51679366438 and post-merge main CI 51679469581 passed (224 backend tests, frontend syntax and 22 frontend regressions; one existing warning). The route is merged but not deployed. The separate public static website does not call this API, and a private-only endpoint must not be exposed to that public frontend without an explicit access-model decision.

Remaining: decide the website access model, then integrate a selected-coin UI without exposing Basic-auth credentials; scanner/signal lifecycle/archive and production verification remain separate tasks.
