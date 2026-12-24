# Five-Timeframe Analyst API Integration Audit

**Date:** 2026-12-25  
**Repository:** `subediujwal/crypto-live-data-network`  
**Base:** `main` at `9bc77539f0c05333753db27801094d972303dfe5`  
**Working branch:** `feat/analyst-api-integration`  
**Exact implementation commit tested:** `e8d77b0b6f5dd36d633c4f27c8b0c1f9a3e3c38e`

## Objective

Wire the existing pure five-timeframe analyst contract into a bounded API without weakening its quote-currency, event-time, missing-data or research-only guarantees.

## Existing foundation inspected

- `app/analysis/analyst.py` already validates the five required intervals (15m, 1h, 4h, 6h, 1d), candle coverage, duplicate rows, base/quote compatibility, recent-trade freshness, cross-venue event-time skew and bounded evidence scoring.
- `app/analysis/indicators.py` computes deterministic indicators from completed candles when candle-finality metadata is supplied.
- `app/main.py` already has a 15-second Binance analysis candle cache shared with the single-timeframe analysis route.
- `app/request_budget.py` already has process-local shared request budgets. The route adds a private-only dedicated budget rather than creating a second public analysis quota.
- Binance and Coinbase recent-trade adapters already expose exchange event timestamps and receipt timestamps. Bybit previously exposed ticker snapshots but no event-time-verified recent-trade method.

## Implementation

### API route

Added `GET /api/v1/analysis/analyst/{symbol}`.

- Loads Binance Spot OHLCV for 15m, 1h, 4h, 6h and 1d, requesting 250 candles per interval.
- Reuses `_BINANCE_ANALYSIS_CACHE` (15 seconds) through a shared `_get_binance_analysis_payload` helper. Candle history is cached; recent trades are not.
- Fetches fresh recent trades from Binance Spot, Bybit Spot and Coinbase in parallel.
- Uses a bounded `ThreadPoolExecutor(max_workers=24)`; individual result waits are limited to 8 seconds.
- Missing/failed/timed-out intervals and trade observations remain explicitly unavailable. They are not replaced with estimates or values from another venue.
- The pure analyst contract selects a reference only when base asset, quote currency and event-time freshness are compatible. It withholds cross-venue spread if event timestamps exceed the configured 5-second skew.
- The report preserves candle coverage separately from recent-trade freshness. Confidence scores are rule-based evidence weights, not probabilities.
- `is_trading_signal=false` and `execution_enabled=false`; no account, wallet, position, order or trading endpoint is called.

### Bybit recent-trade adapter

Added event-time-verified Bybit Spot support using the official public endpoint:

- `GET https://api.bybit.com/v5/market/recent-trade?category=spot&symbol=BTCUSDT&limit=1`
- Validates response code, returned symbol, execution ID, finite positive price/size and exchange execution timestamp.
- Compares the event timestamp with service receipt time and reports stale observations as stale, not live-verified.
- Official API reference: https://bybit-exchange.github.io/docs/v5/market/recent-trade

### Access and cost protection

- Endpoint is private-mode-only. In public mode it returns HTTP 403 before provider tasks are submitted.
- In private mode the existing HTTP Basic middleware authenticates requests.
- A dedicated `analyst-report` budget allows 3 requests per 60 seconds across all visitors on the single application process. It is active only when `APP_ACCESS_MODE=private`.
- The route fetches at most 8 upstream observations per request (5 candle windows and 3 recent trades); the 15-second candle cache can reduce repeated candle calls.
- Request budgets, executor and caches are process-local. They reset on restart/sleep and do not coordinate multiple instances. Render remains one Free instance; no new resources were provisioned.
- This is an on-demand route, not a scheduled collector or durable historical archive.

## Validation

Exact-head GitHub Actions run for commit 6d33be590cd4d83bd93bd920df91d15a2be42ed8: https://github.com/subediujwal/crypto-live-data-network/actions/runs/51679695059

- 227 backend tests passed.
- One existing Starlette/httpx deprecation warning.
- Frontend JavaScript syntax check passed.
- 22 frontend market-data regression tests passed.
- Additional regression tests cover private-mode denial, HTTP Basic authentication, all five timeframe rows, partial candle coverage, quote-safe reference selection, 15-second candle-cache reuse with fresh trade refresh, Bybit trade freshness and malformed/mismatched Bybit responses.

Intermediate CI failures were reviewed and corrected before the exact-head run: the private-only budget needed an `os` import; the OpenAPI assertion and expected budget path were updated to the final route name. Do not cite intermediate failed runs as final verification.

## Important integration boundary

The separate public website `subediujwal/New-research` currently calls Binance Futures directly from the browser. It does not call this API. The new analyst route is private-only, so it is not yet visible on that public website. The website access model and provider/licensing posture must be decided before any public API integration. Do not change the route to public merely to make a browser call work.

## Deployment and safety

- No Render service settings, environment variables, secrets or deployment settings changed.
- API Render auto-deploy remains disabled.
- No production deployment was triggered.
- No paid services, API subscriptions or paid infrastructure were added.
- No exchange credentials, private account endpoints, trading orders or automated execution were added.
- The feature branch has not yet been merged at the time of this audit.

## Remaining work

1. Review the complete branch diff and open a PR against current `main`.
2. Verify PR-head CI and merge source changes only after review; do not trigger a Render deployment.
3. Decide whether the website/API should be private or public before wiring this route into the separate static site.
4. Add a selected-coin analyst panel only after the access model is settled; keep the public UI from calling a private-only route.
5. Keep scanners, lifecycle evaluation, archival and scheduled collection as separate future tasks with their own request-cost, access and persistence audits.


## Follow-up review — per-timeframe provenance and quote-aware provider budget

- The report now preserves each candle window's exchange, source label, source URL, source timestamp semantics, latest completed candle close time, receipt time, completed-candle flag and 15-second cache status/age.
- Provenance coverage is reported explicitly rather than hardcoded true.
- Coinbase trade requests are now made only for USD-quoted symbols. USDT/BUSD/FDUSD requests no longer spend a provider call on an incompatible USD product.
- The API contract explicitly labels the candle product as spot, so consumers do not mistake this endpoint for the separate Futures dashboard.
- Added pure-contract and API regression tests for source timestamp preservation, partial provenance and quote-aware provider selection.


## Exact-head follow-up verification

- Branch head: `6d33be590cd4d83bd93bd920df91d15a2be42ed8`.
- GitHub Actions run `51679695059` passed: 227 backend tests, one existing Starlette/httpx deprecation warning, frontend JavaScript syntax check, and 22 frontend market-data regression tests.
- The follow-up adds per-timeframe exchange/source URL/latest completed candle close time/receipt time/cache age, explicit source timestamp coverage, and skips Coinbase requests for non-USD quote pairs. Regression tests cover these cases.
- PR #73 remains a source-only change; Render API auto-deploy is disabled and no production deployment was triggered.
