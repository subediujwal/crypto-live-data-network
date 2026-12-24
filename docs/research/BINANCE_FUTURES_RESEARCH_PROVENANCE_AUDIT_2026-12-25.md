# Binance USD-M Futures research provenance and freshness audit

**Date:** 2026-12-25  
**Route:** `GET /api/v1/research/binance-futures/{symbol}?interval=1h&limit=100`  
**Implementation:** `app/exchanges/binance_futures_research.py`  
**UI:** on-demand Binance Futures Research workspace  
**Scope:** public USD-M Futures market data only; no account, position, order or execution endpoints.

## Route contract and limits

- Symbol is normalized to uppercase and validated; supported intervals are 15m, 1h, 4h, 6h and 1d.
- Candle limit is bounded (30–500; default 100).
- Shared process-local request budget: 12 route requests per 60 seconds across visitors on one service instance. It is not per-user and is not distributed across multiple instances.
- Adapter cache: 60 seconds, keyed by symbol, interval and candle limit; maximum 128 entries. Same-key concurrent requests are de-duplicated.
- Cache hits recompute section source age/status and overall coverage before returning the report. A section may become stale while the cached report remains available; the UI shows both section freshness and overall cache age.
- No browser polling or scheduled refresh runs. The user explicitly requests a report.
- The adapter serializes provider requests and applies a shared cooldown after HTTP 403/418/429/451 and 5xx responses, preserving provider Retry-After where supplied. The UI preserves the upstream HTTP status and cooldown hint. No alternate provider is used to bypass a Binance restriction.
- Invalid symbol/interval/limit requests are rejected; per-section provider failures normally produce an explicit partial/unavailable report instead of hiding successful sections.

## Per-section source and timestamp contract

All endpoints use the official Binance USD-M Futures REST host `https://fapi.binance.com`. Each section carries `source`, exact `source_url` (including request query parameters), `source_timestamp`, `received_at`, `freshness`, `status`, `data` and `error`. Receipt time is captured after the HTTP response or error is received.

| Section | Endpoint | Provider timestamp | Freshness threshold |
|---|---|---|---|
| `server_time` | `/fapi/v1/time` | `serverTime` | 15 seconds |
| `mark_funding` | `/fapi/v1/premiumIndex?symbol={symbol}` | `time` | 30 seconds |
| `funding_history` | `/fapi/v1/fundingRate?symbol={symbol}&limit=30` | Latest `fundingTime` | 12 hours |
| `open_interest` | `/fapi/v1/openInterest?symbol={symbol}` | `time` | 30 seconds |
| `open_interest_history` | `/futures/data/openInterestHist?symbol={symbol}&period={interval}&limit=30` | Latest `timestamp` | 3 × requested interval |
| `taker_flow` | `/futures/data/takerlongshortRatio?symbol={symbol}&period={interval}&limit=30` | Latest `timestamp` | 3 × requested interval |
| `global_long_short` | `/futures/data/globalLongShortAccountRatio?symbol={symbol}&period={interval}&limit=30` | Latest `timestamp` | 3 × requested interval |
| `order_book` | `/fapi/v1/depth?symbol={symbol}&limit=20` | Transaction time `T`, else event time `E` | 15 seconds |
| `candles` | `/fapi/v1/klines?symbol={symbol}&interval={interval}&limit={limit}` | Close time of latest completed candle | 2 × requested interval |

### Candle finality

- Binance server time from `/fapi/v1/time` is preferred.
- If that section has no usable fresh timestamp, a fresh `time` value from the `premiumIndex` section may be used as the explicitly labelled `mark_funding_time_fallback`.
- A stale or unavailable mark/funding timestamp is not used as a fallback.
- A candle is included only when its close time is strictly earlier than the selected fresh Binance exchange timestamp.
- If neither exchange timestamp is fresh, the candle section is unavailable. The Futures adapter does not use the local host clock to guess candle completion.
- The candle section exposes `finality_reference`; the UI displays it alongside source time, receipt time, age, status and source endpoint.

## Status and aggregation rules

- `available`: provider timestamp exists and its age is within the section threshold.
- `stale`: provider timestamp exists but exceeds the section threshold or is implausibly in the future.
- `timestamp_unavailable`: payload arrived but the provider did not supply a usable timestamp.
- `unavailable`: request failed, response shape was invalid, access was restricted, or candle completion could not be verified.
- Overall `research_status` is `complete` only when all sections are available; `partial` when at least one section is available or stale; otherwise `unavailable`.
- Cache hits deep-copy the report and recompute each section's age/status and overall coverage. The stored cached payload is not mutated.
- The report is always `live_verified=false` and `trading_enabled=false`.

## Derived metrics and interpretation

The adapter derives descriptive features such as mark/index basis, latest funding rate and funding z-score, open-interest value change, taker-flow imbalance, global long/short account ratio, order-book spread in basis points, depth imbalance and realized volatility from completed candles.

These are descriptive market-context measurements, not alpha signals, probabilities, win rates, risk limits, BUY/SELL recommendations or trading instructions. The UI explicitly states that this Futures panel is not Spot data, not latest-trade verification and not a buy/sell signal. The separate Spot signal panel uses its own strict 1h/4h/1d contract.

## Explicit exclusions and provider restrictions

- No API key is used.
- Top-trader account/position ratio endpoints requiring credentials are omitted.
- Liquidation-event streams and historical liquidation archives are not included; no liquidation-risk score is inferred.
- No private account, balance, position, order or execution endpoints are called.
- HTTP 403/418/429/451 cooldowns preserve provider restrictions and stop request bursts. Do not proxy, rotate, or otherwise bypass a regional/provider restriction.
- No alternate exchange is used as a workaround for a Binance restriction.

## UI audit

The Futures research panel is user-triggered and has no automatic fetch on navigation or periodic polling. It displays available/stale/unavailable counts, cache status and age, each section's status, provider timestamp, response receipt time, age, exact source URL and error, upstream HTTP status/retry hint, and candle finality reference. Raw section data is shown in a bounded, escaped detail view.

## Regression coverage

Adapter and frontend tests cover the public endpoint set, source receipt timestamps, malformed response shapes, partial/unavailable states, cache reuse, access restriction cooldowns, HTTP 451 no-bypass behavior, candle finality and the descriptive-only UI.

Additional main-branch regressions now cover cache-hit freshness recalculation, stale premiumIndex fallback rejection, exact query preservation in error source URLs, and visible cache/finality/upstream status in the UI.

## Verification status

The latest main-branch code and tests have not yet received an exact-head CI run. GitHub Actions jobs are currently failing before runner assignment (`runner_id=0`, no steps/logs); this is not evidence of a passing or failing test assertion. Live provider verification is also pending because the currently deployed Render API commit is older than the main branch and direct endpoint inspection from the current environment was unavailable. Do not merge/release or claim runtime verification until CI and a permitted live endpoint check complete.
