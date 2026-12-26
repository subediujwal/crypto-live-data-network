# Binance USD-M Futures whole-market scan foundation

Status: draft implementation; not connected to a public route or production dashboard.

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
- The request asks for one more row than the requested completed-history count so an in-progress latest candle can be discarded without silently reducing the desired history.
- A timeframe is `available` only when the requested number of completed candles is present; otherwise it is `partial`.
- No local clock, Spot price, mark-price timestamp or alternate provider is used to guess candle finality.
- If exchange server time, exchangeInfo or the 24-hour ticker snapshot is unavailable, the scan stops before candle collection.

## Request budget and rate limiting

The scanner has a scan-wide Binance request-weight budget (default 120):

| Request | Reserved weight |
|---|---:|
| `/fapi/v1/time` | 1 |
| `/fapi/v1/exchangeInfo` | 1 |
| `/fapi/v1/ticker/24hr` (all symbols) | 40 |
| Each `/fapi/v1/klines` request | 1 |

The ticker endpoint's all-symbol weight is treated conservatively as 40. Verify current Binance USD-M documentation before changing these assumptions or enabling scheduled/production scans. Budget is reserved before dispatch, so failed requests still consume local budget. The default budget leaves 78 weights for candles, i.e. at most 26 symbols with all three intervals. The scanner never exceeds the configured budget.

Concurrency is fixed at one worker. This deliberately serializes calls through the existing adapter's shared cooldown and avoids a burst while Render Free capacity and upstream behavior remain unmeasured.

## Result statuses

- Scan: `complete`, `partial`, or `unavailable`.
- Per timeframe: `available`, `partial`, `stale`, `unavailable`, or `not_requested_budget_exhausted`.
- Coverage distinguishes completed, partial, unavailable, budget-skipped and ticker-unavailable symbol/timeframe pairs.
- `live_verified` is always false in this foundation; a successful mocked test is not evidence of a live provider request.

## Usage in Python

```python
from app.analysis.binance_futures_candle_scanner import BinanceFuturesCandleScanner
from app.exchanges.binance_futures_research import BinanceFuturesResearchAdapter

adapter = BinanceFuturesResearchAdapter()
scanner = BinanceFuturesCandleScanner(
    adapter,
    request_weight_budget=120,
    max_pairs=50,
    candle_limit=100,
)
report = scanner.scan()
```

Do not expose this through an unauthenticated public route or background scheduler until provider/data-use permission, visitor quotas, request limits, job persistence and abuse controls are reviewed.

## Not implemented yet

- API/job route and authentication/visitor quotas.
- Persistent checkpoints and cancellation.
- Technical indicators, BTC-relative analysis, deterministic scoring or directional signal eligibility.
- Walk-forward/backtest and out-of-sample validation.
- Dashboard progress/results UI.
- Live provider verification and production deployment.

The next engineering slice is a pure candle-quality/feature layer with explicit sample and gap checks, followed by tests for trend, momentum, volatility and relative strength. BUY/SELL must remain unavailable until those checks and a separate signal specification are in place.


Request-weight source: Binance USDⓈ-M Futures REST API documentation, `GET /fapi/v1/klines` request-weight table and `GET /fapi/v1/ticker/24hr` all-symbol weight: https://developers.binance.com/en/docs/catalog/core-trading-derivatives-trading-usd-s-m-futures/api/rest-api/market-data
