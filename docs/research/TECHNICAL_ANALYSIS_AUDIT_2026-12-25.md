# Technical Analysis — Server-Time and Candle-Integrity Audit

**Date:** 2026-12-25  
**Repository:** `subediujwal/crypto-live-data-network`  
**Feature branch / PR:** `fix/technical-analysis-server-time` / draft PR #115  
**Base:** `main` at `69b7a359d9eedda99ad4870e6d3076c95fa8c687`  
**Status:** Source hardening implemented; full repository and live-provider verification NOT VERIFIED.

## Scope and actual failure mode

The single-timeframe endpoint `GET /api/v1/analysis/binance/{symbol}` previously relied on a short-lived candle cache and adapter-side local-receipt candle finality. Cached candles could remain the input for indicators without a fresh exchange-clock finality check, and the response did not provide sufficient last-completed-candle provenance for a downstream AI consumer.

The feature branch now fetches Binance server time on each route request (the adapter's clock cache is five seconds), then independently revalidates the cached candle window. The API remains historical technical analysis; candle data is not represented as a latest trade or as `live_verified`.

## Implemented validation and response contract

- Fixed interval map: 1s, 1m, 3m, 5m, 15m, 30m, 1h, 2h, 4h, 6h, 8h, 12h, 1d, 3d and 1w. Weekly candles use an explicit Monday 00:00 UTC alignment offset; calendar-month (1M) candles are rejected because month length is variable.
- Symbol, venue and timeframe identity are checked against the request.
- Candle open/close times must be parseable, timezone-aware, aligned to the requested interval, strictly chronological, contiguous, and have Binance's inclusive close boundary (open + interval - 1 ms).
- OHLC values must be finite and positive; volume finite and non-negative; high/low bounds internally consistent. JSON booleans are explicitly rejected as OHLCV numbers rather than converted to 1/0.
- Candle completion is recomputed using `close_time < Binance server_time_ms`; the forming candle is excluded. At least 34 completed candles are required for MACD(12,26,9).
- Latest completed close is limited to one interval plus 15 seconds old relative to exchange server time; local receipt age must be no more than 30 seconds (with a 5-second future tolerance).
- Response distinguishes the last completed candle close, exchange server-time finality reference and timestamp, source/receipt ages, input/completed/requested counts, cache status/age, and `live_verified=false`.
- HTTP 403/451 and 418/429 restrictions are surfaced. The adapter-wide shared cooldown is preserved, and any restriction invalidates a previously cached server-time value so a cached clock cannot mask a new access restriction.
- Raw payloads used by the strict server-time route are stored under a separate cache key from the legacy analyst path, whose consumer still expects a precomputed analysis object. This prevents the raw `analysis=None` cache entry from contaminating the analyst cache.
- The route validates provider response shape and all timestamp/continuity/OHLC evidence before calculating indicators; malformed `None` provider payloads and malformed values return an explicit upstream-data error rather than an internal TypeError/500.

## Regression coverage added

- `tests/test_analysis_candles.py`: interval alignment, inclusive close boundary, gaps, duplicates, order, malformed/naive times, empty data, invalid interval, invalid OHLC bounds, non-finite/non-positive values, boolean OHLCV values, and non-object candle rows.
- `tests/test_app_features.py`: valid source-aware output with independently calculated EMA20 fixture; malformed bool/None OHLCV; non-object provider payload; route behavior and cache/clock scenarios; analyst vs server-clocked cache separation.
- `tests/test_binance_adapter.py`: server-time caching, invalid clock payload, shared rate-limit cooldown, HTTP 451 and invalidation of the previously cached server clock.
- `tests/frontend_market_data.test.cjs`: independent symbol/timeframe control, provenance display, null-safe indicators, freshness/error states.

## Verification evidence and limitations

- An isolated copied-source helper harness ran `pytest -q tests/test_analysis_candles.py`: **26 passed**. This is limited to the copied candle-helper file and its test file; it is not the repository-wide test suite or a full FastAPI/frontend run.
- The connected GitHub workflow is repeatedly failing before runner allocation. Latest observed PR run `51802155616` on head `1f6153463a69338c5961dd097710cfc59476d554` was queued at the latest check; earlier PR runs for this branch completed failure with `runner_id=0` and `steps=[]`. No checkout, dependency installation, pytest, Node syntax check or frontend regression command has run on the current head.
- A local full repository clone was attempted, but this runtime could not resolve `github.com`; full local repository testing could not be performed.
- No live Binance endpoint probe, actual browser/device visual review, production merge or deployment was performed.
- Keep PR #115 draft until exact-head CI runs in a functioning no-cost environment and a live read-only verification can be completed without bypassing exchange restrictions. Do not merge/deploy without the owner's separate approval.

## Next actions

1. Execute focused adapter/API/frontend tests and the full backend/frontend suite against the exact current PR head using a functioning free runner or owner-authorized local checkout.
2. Independently verify Binance server-time, candles, event-time and receipt-time behavior with public endpoints only; if region/access restrictions apply, stop and report them.
3. Validate UI behavior in desktop and iPhone Safari, including stale, partial, malformed, rate-limited and unavailable states.
4. Recheck the private multi-timeframe analyst and hourly research paths against the same finality contract; their server-time hardening is now included on this branch and must pass exact-head tests.
5. Keep provider licensing and production deployment as independent release gates.



### 2026-12-25 — Technical Analysis completed-window status correction
- Independent route review confirmed the indicator function filters candles with `is_closed=True`, but the API's `window_status` was computed from raw candle count. A response containing the requested number of raw rows but one still-forming candle could therefore be labelled `complete` even though the completed indicator window was one candle short.
- Changed completeness to compare `len(completed)` against the requested limit. A raw 60-row response with 59 completed candles now reports `partial_candle_window` / `freshness.status=partial`, while the indicator sample remains 59 completed candles.
- Added an isolated-symbol API regression asserting raw count, completed count, indicator sample size and partial status.
- Commits: `0d5c0bad59257c68b65a3dfcef45a74949b00172` (route) and `58a7ee1c2ada26e8a1a9f49892e280bab884198c` (regression), on `fix/technical-analysis-server-time`; draft PR #115.
- Exact-head push/PR Actions attempts continue to fail before runner allocation. Run `51804189148` / job `160154101881` and run `51804207596` / job `160154162889` show `runner_id=0` and `steps=[]`; no test command executed. This fix is source-reviewed but NOT TEST-VERIFIED.
- No live Binance call, production change, merge, deployment, paid resource or trading action.



## 2026-12-25 — Private multi-timeframe analyst candle-finality hardening
- Independent audit found the private five-timeframe analyst path still called the candle cache without a Binance server-time reference. The adapter classified candle closure using local receipt time; the report then trusted `completed_candles_only` and did not independently revalidate candle continuity, OHLCV, source age or receipt age. This was weaker than the single-timeframe Technical Analysis path.
- The analyst route now obtains one Binance server-time reference before launching its five timeframe jobs. If the clock is unavailable/restricted/invalid, it fails closed before fetching candles; it never falls back to local time.
- Each timeframe now revalidates exact fixed-interval alignment and Binance inclusive close boundaries, full-window continuity, finite/positive OHLCV, completed-candle count, latest completed-candle age (one interval + 15s), and response receipt age (30s). It recomputes `is_closed` from the shared exchange clock even on cache hits and calculates indicators only from completed candles.
- Analyst output now preserves the finality reference, completion clock, raw/completed counts and source/receipt freshness per timeframe; the API contract also exposes the shared Binance server-time timestamp.
- Added API regressions for no local-clock fallback when Binance server time is restricted, 249 completed observations from a 250-row window with the forming candle excluded, and per-timeframe finality/freshness metadata. Updated existing analyst fixtures to provide realistic contiguous, timestamped OHLCV windows.
- Additional Technical Analysis correction: a raw candle count equal to the requested limit is no longer sufficient to label a window complete; completeness is based on completed candles, with a regression for 59 completed out of 60 raw rows.
- Code/test commits include `cf31a9d08f6dd43b4a648611f26d1176923c60af`, `aeb51777214106005e43548b4de54b7e15a47e58`, `23d8e44b09ae68f86b4204f2a333cfcdb4644c7c`, `8bdc58824005da2ecc7ac3b9a02644659a267494`, `9b19f362b98fc16161fb458d773fba70cb018894`, `46d9cd5ffe9181e09ceaf50dd92efe25f17548cd`, `19cf01a81fbd608cf421b7c64f7b744c21a6a3ed`, and `dce89b0e44aa648840d58fd948b082d0bfb3138e`, on `fix/technical-analysis-server-time`; draft PR #115.
- Exact-head PR Actions run `51804639921` / job `160155541531` failed before runner allocation (`runner_id=0`, `steps=[]`). No pytest, JavaScript syntax or frontend regression command executed. All new and existing tests remain NOT VERIFIED.
- Source-level review only; no live Binance request, production change, merge, deployment, paid resource or trading action.



### 2026-12-25 — Analyst partial-window coverage semantics and exact-head CI
- Refined analyst coverage semantics: all five timeframe analyses may be usable with 249/250 completed candles each, but the report's `candle_coverage_status` is now `partial` when any required timeframe's requested candle window is missing a completed candle. Conditional scenarios remain possible only because each timeframe still has at least 34 validated completed observations; this is not labelled complete coverage.
- Added API assertions for per-timeframe input/completed counts, freshness, finality metadata and partial aggregate coverage.
- Latest feature head: `71c41558bd274b8d26653fd450cd9a789ac9b61c`. Exact-head PR Actions run `51804792492` / job `160156032509` completed failure before runner allocation (`runner_id=0`, `steps=[]`). No test command executed.
- Private analyst clock/finality changes and the aggregate partial-coverage correction remain source-reviewed only; tests NOT VERIFIED. PR #115 remains draft/open/unmerged and production is unchanged.



### 2026-12-25 — Analyst contract requires explicit Binance exchange-clock finality
- Hardened the pure analyst report normalizer so a timeframe is not counted as successful merely because its analysis contains 34+ samples. It now requires both `completed_candles_only=true` and `finality_reference=binance_server_time`; rows based on local receipt time or missing finality metadata are excluded and listed as missing.
- The aggregate quality summary now exposes `exchange_clock_finality_timeframes`, allowing downstream consumers to verify the number of accepted timeframes with explicit exchange-clock provenance.
- Added unit regressions for false completed-candle metadata, local-receipt finality and missing finality references; added API regressions for stale/gapped cached analyst candle windows.
- Latest exact feature head `979c40cb4219b8741b4bde750c254201d526f8b5`; PR run `51805142319` / job `160157122074` failed before runner allocation (`runner_id=0`, `steps=[]`). No test command ran. The stricter analyst contract remains NOT TEST-VERIFIED.


### Remaining public multi-timeframe API risk — 2026-12-25
- Separate public `GET /api/v1/analysis/multi-timeframe/{symbol}` still defaults `require_server_time=false`. The Binance adapter uses local receipt time when no `server_time_ms` is supplied, so direct API consumers can receive locally-finalized candle evidence through this legacy endpoint.
- Website source audit found the frontend does not call this endpoint directly; it calls the public signal endpoint, and the private analyst/signal paths explicitly require exchange-server time. This does not remove the risk for direct API consumers.
- The legacy multi-timeframe candle cache also needs source-age/finality revalidation on cache hits. Required follow-up: make exchange time mandatory and reject explicit false; validate each timeframe's continuity, OHLC, completed-candle count and source age; add cache-age revalidation; prohibit fallback after Binance 403/418/429/451; add regression tests for default/false mode, clock failure, stale cache and fallback provenance.
- Finding recorded in GitHub issue #112. No code changed for this audit finding; no merge/deployment. Keep this endpoint out of decision-grade claims until fixed and tested.


### Public multi-timeframe local-clock bypass closed — 2026-12-25
- Commit `f4afbe1807f53be1e9f1dcaf2df1cb69bb137168`: public `GET /api/v1/analysis/multi-timeframe/{symbol}` now defaults to `require_server_time=true` and rejects explicit false with HTTP 422.
- If Binance server time fails transiently, Binance klines are not called with `server_time_ms=None` (the adapter's local-receipt-time path). Separately attributed Bybit candles may be used with Bybit response server time. Binance 403/418/429/451 restrictions still stop fallback.
- Added regressions for default server-time mode, explicit local-clock rejection, transient clock failure with Bybit fallback, and no fallback after Binance 429.
- Exact-head push run `51805812503` / job `160159232659` failed before runner allocation (`runner_id=0`, `steps=[]`). No test command executed; NOT TEST-VERIFIED.
- Remaining public multi-timeframe follow-up: validate continuity/OHLC and latest completed candle age for every timeframe, then add cache-age/finality revalidation on cache hits. The local-clock bypass is closed, but the route is not yet release-cleared for decision-grade use.
- Evidence recorded in issue #112. No merge/deployment.
