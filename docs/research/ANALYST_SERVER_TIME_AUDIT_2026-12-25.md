# Private Multi-Timeframe Analyst — Server-Time Finality Audit

**Date:** 2026-12-25  
**Repository:** `subediujwal/crypto-live-data-network`  
**Feature branch:** `feat/analyst-server-time-finality-audit-20261225`  
**Base:** `main`  
**Status:** Source hardening and regression tests added; complete test execution and live verification NOT VERIFIED.

## Finding

The private five-timeframe Analyst route (15m, 1h, 4h, 6h and 1d) previously called the shared Binance candle/analysis helper without passing Binance server time. The Binance adapter could therefore classify candle completion using local receipt time, and the analyst report normalizer primarily used indicator sample size as its eligibility condition. This was weaker than the fail-closed freshness and provenance rules required for directional scenarios.

## Implemented

### Exchange-clocked candle path

- The private analyst timeframe loader now fetches Binance exchange server time before obtaining the candle window.
- Invalid/missing server time returns an unavailable timeframe with the original upstream status and Retry-After where available; no local-clock fallback is used.
- The strict path has a separate cache key from the legacy local-clock candle-analysis path. It caches raw market data only, and recalculates candle finality and indicators using the current server-time reading on every cache read.
- Cached raw candle objects are deep-copied before their `is_closed` flags and metadata are updated, so a newer server clock cannot mutate the cached raw snapshot.
- The shared Binance adapter invalidates its short-lived server-time cache on HTTP 403/418/429/451 restrictions; a previously cached clock cannot mask a newly observed access/rate restriction.

### Candle integrity before indicators

For each strict analyst timeframe, the helper validates:

- Binance venue, exact requested symbol and timeframe.
- Fixed-duration interval alignment for 15m, 1h, 4h, 6h and 1d.
- Timezone-aware ISO open/close timestamps, Binance inclusive close boundary, strict ordering and contiguous intervals.
- Finite positive OHLC, finite non-negative volume, internally consistent high/low bounds, and explicit rejection of JSON boolean values in OHLCV fields.
- Completed-candle finality recomputed against the current Binance server time, not a cached `is_closed` flag.
- At least 34 completed observations for MACD(12,26,9).
- Latest completed candle age no greater than the timeframe duration plus 15 seconds.
- Candle response receipt age between -5 and +30 seconds relative to the exchange-clock observation.

Indicators are calculated only after all the candle/clock/continuity/OHLCV checks pass. The strict payload records the last completed candle close in Unix milliseconds, `source_timestamp_semantics=last_completed_candle_close_time_ms`, the completion reference/timestamp, source and receipt age, and completed/analysed candle counts. Historical candles remain `live_verified=false`.

### Report normalizer fail-closed behavior

The report normalizer now requires the expected request symbol and checks every timeframe row for:

- `exchange=binance` and exact symbol identity.
- `completion_time_reference=exchange_server_time` with a valid timezone-aware timestamp.
- A positive integer source timestamp equal to the declared last completed close.
- Explicit `completed_candles_only=true` at both row and analysis level.
- Valid receipt time and source age relative to the exchange server clock.
- `analysis_candle_count` equal to the indicator `sample_size`, with at least 34 observations.

Rows missing any required evidence are marked unavailable, omitted from the successful evidence set, and included in warnings/missing-timeframe coverage. They cannot contribute to a directional report.

## Regression coverage added

- `tests/test_analyst_data_integrity.py`: exchange-time forwarding; raw-cache reclassification of a formerly forming candle after a later server time; gap and boolean-OHLCV rejection; server-time HTTP 451 fail-closed behavior; missing finality metadata rejection; indicator sample-count mismatch rejection.
- `tests/test_analyst.py`: report fixtures updated to include consistent 2026 source/receipt/finality timestamps and completed-only/sample-count metadata; missing source timestamps are rejected.
- `tests/test_binance_adapter.py`: a previously cached Binance server clock is invalidated when an endpoint returns HTTP 451, and the next server-time lookup observes the shared restriction cooldown.

## Security and operational boundaries

- The analyst route remains private-mode/HTTP Basic protected as before.
- It is read-only and uses Binance public market-data endpoints; no account, position, leverage, margin, or order endpoint is added.
- No fallback to another venue is used to bypass Binance 403/418/429/451 restrictions.
- No secrets, paid services, automated trading or deployment changes are part of this branch.

## Verification status

**NOT VERIFIED:** The new tests have not executed on the exact branch head. GitHub Actions runner allocation has been failing on other project PRs with `runner_id=0` and `steps=[]`, meaning no checkout, dependency install, pytest or Node test steps started. Do not interpret the infrastructure failure as a code assertion failure or a passing test result.

**NOT VERIFIED:** No live Binance request or desktop/iPhone browser check was performed for this branch.

## Required next steps

1. Run focused analyst, candle-helper and Binance-adapter tests on the exact branch head.
2. Run full `pytest -q`, JavaScript syntax validation and frontend regression suite when a functioning no-cost runner or authorized local checkout is available.
3. Perform independent code review of cache behavior, indicator sample counts, missing-timeframe warnings and private route authorization.
4. Verify live read-only Binance candle finality only from a permitted environment; if the exchange returns an access/rate restriction, stop and retain the error.
5. Keep the branch draft/unmerged until the above checks and provider licensing gates are resolved. Production deployment requires separate explicit owner approval.
