# Binance USD-M Futures whole-market scan foundation

Status: connected on `main` to a private owner-only async scan-job route and dashboard panel. Provider gates default to disabled; no live scan is claimed. A one-click continuous repeat loop is on feature branch `feat/usdm-futures-continuous-scan-20261226` (stacked on PR #235), not yet merged/deployed.

## Scope

The Futures scan foundation is intentionally separate from the existing Binance Spot scanner.

- `app/analysis/binance_futures_universe.py` validates and ranks USD-M USDT perpetual markets.
- `app/analysis/binance_futures_candle_scanner.py` fetches Futures contract metadata, 24-hour tickers and bounded completed klines.
- `app/exchanges/binance_futures_research.py` remains the underlying read-only HTTP adapter and shared 403/418/429/451 cooldown owner.

No account endpoints, API keys, positions, leverage changes, or order endpoints are used.

## Market eligibility and ranking

Only symbols satisfying all of these checks are eligible:

- `status == TRADING`
- `contractType == PERPETUAL`
- quote asset and margin asset both match the configured quote (USDT by default)
- symbol is exactly base asset + quote asset
- symbol/base asset syntax is valid
- base asset is not in the stablecoin exclusion set

Candidates with missing, duplicate, malformed or stale 24-hour ticker rows remain in the eligible-market denominator and are visible in coverage. They do not receive a usable quote-volume rank. Fresh candidates are ordered by 24-hour quote volume descending, with symbol as deterministic tie-breaker.

The default shortlist is 50 pairs. A hard cap of 100 applies.

## Candle collection

The scanner fetches only Binance USD-M Futures klines for 15m, 1h and 4h.

- A fresh `/fapi/v1/time` response is mandatory.
- A candle is accepted only when its close time is strictly earlier than the exchange server timestamp.
- The request asks for two more rows than the requested completed-history count. This preserves the full history if the shared server-time snapshot is taken just before a candle boundary but the sequential kline request returns just after it: both the newly closed candle (which is not closed relative to the earlier snapshot) and the new in-progress candle can be excluded.
- A timeframe is `available` only when the requested number of completed candles is present; otherwise it is `partial`.
- No local clock, Spot price, mark-price timestamp or alternate provider is used to guess candle finality.
- If exchange server time, exchangeInfo or the 24-hour ticker snapshot is unavailable, the scan stops before candle collection.

## Request budget and rate limiting

The scanner has a scan-wide Binance request-weight budget (default 342):

| Request | Reserved weight |
|---|---:|
| `/fapi/v1/time` | 1 |
| `/fapi/v1/exchangeInfo` | 1 |
| `/fapi/v1/ticker/24hr` (all symbols) | 40 |
| Each `/fapi/v1/klines` request | Depends on requested `limit`: [1,100) = 1; [100,500) = 2; [500,1000] = 5; >1000 = 10 |

The official Binance USD-M documentation specifies weight 40 for all-symbol 24-hour tickers and limit-based weights for klines. The scanner requests `candle_limit + 2` (102 by default), so each default kline request costs 2. The default budget 342 exactly covers discovery (42) plus 50 symbols × 3 intervals × 2. A 100-symbol scan at the same history depth would require 642 weight. Ticker freshness is evaluated once against Binance server time when the ranked universe is created (and once again against fresh server time if a job resumes). It is not aged out during sequential candle collection: the ticker snapshot determines the ranked shortlist, while each candle response is independently checked for closed-bar finality and quality. Budget is reserved and checkpointed before dispatch, so failed requests still consume local budget. The scanner never exceeds the configured budget.

Concurrency is fixed at one worker. This deliberately serializes calls through the existing adapter's shared cooldown and avoids a burst while Render Free capacity and upstream behavior remain unmeasured.

## Result statuses

- Scan: `complete`, `partial`, or `unavailable`.
- Per timeframe: `available`, `partial`, `stale`, `unavailable`, `not_requested_budget_exhausted`, `not_requested_provider_halted`, `not_requested_ticker_unavailable`, or `not_requested_interrupted`.
- Coverage distinguishes completed, partial, unavailable, budget-skipped and ticker-unavailable symbol/timeframe pairs.
- `live_verified` is always false in this foundation; a successful mocked test is not evidence of a live provider request.

## Usage in Python

```python
from app.analysis.binance_futures_candle_scanner import BinanceFuturesCandleScanner
from app.exchanges.binance_futures_research import BinanceFuturesResearchAdapter

adapter = BinanceFuturesResearchAdapter()
scanner = BinanceFuturesCandleScanner(
    adapter,
    request_weight_budget=342,
    max_pairs=50,
    candle_limit=100,
)
report = scanner.scan()
```

Do not expose this through an unauthenticated public route or background scheduler until provider/data-use permission, visitor quotas, request limits, job persistence and abuse controls are reviewed.

## Not implemented yet

- API/job route and authentication/visitor quotas.
- Cancellation and a multi-instance/distributed job queue.
- Technical indicators, BTC-relative analysis, deterministic scoring or directional signal eligibility.
- Walk-forward/backtest and out-of-sample validation.
- Dashboard progress/results UI.
- Live provider verification and production deployment.

The next engineering slice is the private owner-only API/job integration, but it must remain disabled by default and require explicit data-hosting/processing clearance. The existing job store is single-process/single-instance; Render Free does not provide a cross-instance durable queue guarantee.


Request-weight source: Binance USDⓈ-M Futures REST API documentation, `GET /fapi/v1/klines` request-weight table and `GET /fapi/v1/ticker/24hr` all-symbol weight: https://developers.binance.com/en/docs/catalog/core-trading-derivatives-trading-usd-s-m-futures/api/rest-api/market-data


## Current dashboard integration

- Private job creation: `POST /api/v1/scanner/futures/scan` (HTTP 202; asynchronous, idempotent, bounded request-weight budget).
- Status/result: existing scan-job status and result endpoints. The Futures panel renders BUY, SELL, WAIT and unavailable results separately, plus coverage, freshness, request weight and provider circuit-breaker status.
- Candidate/WAIT/unavailable chart links open a new tab with the selected symbol loaded in the Futures research workspace and candlestick chart.
- Point-in-time historical backtest is available only for a completed scan and remains research-only; no orders are created.
- Continuous repeat is being added on the feature branch: read persisted Futures cooldown, wait remaining cooldown + 60 seconds, then queue the next job. Stop halts future repeats; no loop starts automatically on page load.

## Release gates

Private owner mode and both `BINANCE_USDM_FUTURES_SCAN_ENABLED` and `BINANCE_USDM_FUTURES_DATA_USE_CLEARED` must be enabled only after written provider-use/hosting clearance. The current Render Free local filesystem is ephemeral; durable scan history requires a durable database. Neither gate is enabled and no live provider request is claimed by the feature branch.


## Continuous loop limitations

The repeat loop is started explicitly by the owner from the Futures dashboard and runs only while that browser tab remains open. It is not a server-side scheduler; closing/reloading the tab stops future repeats. The loop waits persisted provider cooldown plus 60 seconds, but Render Free local SQLite is ephemeral and can lose cooldown/history on restart or spin-down. Do not treat cooldown persistence across restarts as guaranteed until a durable storage backend is verified.
