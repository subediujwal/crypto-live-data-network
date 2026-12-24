# Binance USD-M Futures research provenance and freshness audit

**Date:** 2026-12-25  
**Route:** `GET /api/v1/research/binance-futures/{symbol}?interval=1h&limit=100`  
**Implementation:** `app/exchanges/binance_futures_research.py`  
**UI:** on-demand Binance Futures Research workspace  
**Scope:** public USD-M Futures market data only; no account, position, order or execution endpoints.

## Route contract and limits

- Symbol is normalized to uppercase and must match 5–20 alphanumeric characters.
- Supported intervals: 15m, 1h, 4h, 6h, 1d.
- Candle limit: 30–500, default 100.
- Global shared request budget: 12 route requests per 60 seconds across all visitors on one application process. It is not per-user and is not distributed across multiple service instances.
- Adapter cache: 60 seconds, keyed by symbol, interval and candle limit; maximum 128 entries. A per-key lock prevents duplicate simultaneous refreshes for the same key.
- Cached responses recompute every section's current source age and freshness state before being returned. A section can become stale while the overall report remains cached; the UI shows both section freshness and overall cache age.
- No browser polling or scheduled refresh is performed. The user explicitly presses Load Futures research.
- The adapter serializes outbound Binance requests and applies a shared cooldown after HTTP 418, 429 and 5xx responses using Retry-After where supplied. HTTP 451 creates a process-lifetime access block: no further requests are sent to Binance until the process restarts. The restriction is preserved and never bypassed.
- The API returns HTTP 422 for invalid symbol/interval/limit. The global budget returns HTTP 429 with Retry-After. Per-section upstream failures normally produce an explicit partial/unavailable report instead of hiding successful sections.

## Per-section source and timestamp contract

All endpoints use the official Binance USD-M Futures REST host `https://fapi.binance.com`. Each section carries `source`, exact `source_url` (including request query parameters), `source_timestamp`, `received_at`, `freshness`, `status`, `data` and `error`. Receipt time is captured after the HTTP response or error is received, not before the request.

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
| `candles` | `/fapi/v1/klines?symbol={symbol}&interval={interval}&limit={limit}` | Close time of the latest completed candle | 2 × requested interval |

### Candle finality

- Binance server time from `/fapi/v1/time` is preferred.
- If that section has no usable timestamp, a fresh `time` value from the `premiumIndex` section may be used as the explicitly labelled `mark_funding_time_fallback`.
- A stale or unavailable mark/funding timestamp is not used as a fallback.
- A candle is included only when its close time is strictly earlier than the selected fresh Binance exchange timestamp.
- If neither exchange timestamp is fresh, the candle section is unavailable. The Futures adapter does not use the local host clock to guess candle completion.
- The candle section exposes `finality_reference`; the UI displays it alongside source time, receipt time, age, status and source endpoint.

## Status and aggregation rules

- `available`: provider timestamp exists and its age is within the section threshold.
- `stale`: provider timestamp exists but exceeds the section threshold or is implausibly in the future.
- `timestamp_unavailable`: payload arrived but the provider did not supply a usable timestamp.
- `unavailable`: request failed, response shape was invalid, the source is blocked, or candle completion could not be verified.
- Overall `research_status` is `complete` only when all sections are available; `partial` when at least one section is available or stale; otherwise `unavailable`.
- Cache hits recompute section age and update section status, coverage counts and overall research status. The cached source payload is deep-copied before recalculation so the stored cache is not mutated.
- The report is always `live_verified=false` and `trading_enabled=false`.

## Derived metrics and interpretation

The adapter derives descriptive features such as mark/index basis, latest funding rate and funding z-score, open-interest value change, taker-flow imbalance, global long/short account ratio, order-book spread in basis points, depth imbalance and realized volatility from completed candles.

These are descriptive market-context measurements, not alpha signals, probabilities, risk limits, BUY/SELL recommendations or trading instructions. The UI explicitly states that this Futures panel is not Spot data, not latest-trade verification and not a buy/sell signal. The separate Spot signal panel uses its own strict 1h/4h/1d contract.

## Explicit exclusions and provider restrictions

- No API key is used.
- Top-trader account/position ratio endpoints requiring credentials are omitted.
- Liquidation-event streams and historical liquidation archives are not included; no liquidation-risk score is inferred.
- No private account, balance, position, order or execution endpoints are called.
- HTTP 451 is preserved in section error metadata and blocks further adapter requests for the process lifetime. Do not proxy, rotate, or otherwise bypass a regional/provider restriction.
- Upstream 418/429/5xx cooldowns preserve Retry-After when present and prevent a retry storm.

## UI audit

The Futures research panel is user-triggered and has no automatic fetch on navigation or periodic polling. It displays:
- available, stale and unavailable section counts;
- report cache status and cache age;
- each section's status, provider timestamp, response receipt time, age, exact source URL and error;
- upstream HTTP status and retry hint when supplied;
- candle finality reference where applicable;
- raw section data in a bounded, escaped detail view.

## Regression coverage

The adapter tests cover:
- all nine official public endpoints and descriptive derived metrics;
- un-timestamped and stale sections;
- 60-second cache reuse and same-key concurrent refresh de-duplication;
- response receipt time and exact source URL on errors;
- cache-hit freshness recalculation without mutating cached data;
- fresh mark-time candle-finality fallback and rejection of stale fallback time;
- exclusion of in-progress candles;
- invalid symbols, intervals and limits;
- 418/429 cooldown, 503 retry cooldown and HTTP 451 no-retry behavior.

The frontend regression suite checks user-triggered loading, no polling, source URLs, receipt timestamps, cache age, finality provenance, upstream status and the explicit descriptive-only disclaimer.

## Verification status

Exact-head CI run `51684610716` passed on commit `9fc3793df13801c2148550616dbddeec7e35f439`: 259 backend tests passed (one existing warning), frontend JavaScript syntax passed, and 22 frontend regressions passed. This run includes the receipt-time, exact error URL, cache freshness, finality fallback and stale-fallback regression cases. Later Spot-signal hardening changes are separate and remain unverified while GitHub Actions runners are unavailable.
