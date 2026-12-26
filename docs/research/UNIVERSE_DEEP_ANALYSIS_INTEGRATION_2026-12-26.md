# Global universe deep-analysis integration — 2026-12-26

## Status

Implemented on feature branch `feat/universe-deep-analysis-api`, stacked on draft PR #135 and therefore dependent on PR #134. No merge or production deployment was performed.

## What changed

- Added `app/analysis/universe_pipeline.py` to connect the bounded batch runner to the strict 1h/4h/1d technical validator.
- Initial deep-analysis selection uses venue-specific 24-hour quote volume only. This is a liquidity prioritization rule, not a predictive score.
- Duplicate venue symbols are sorted by liquidity before deduplication so the highest-liquidity row is retained.
- Deep-analysis results are sorted by the technical research ranking score after analysis.
- Added `POST /api/v1/research/universe/analyze` to compose the existing global identity catalogue + spot liquidity screen with bounded technical analysis.
- The endpoint requests up to 201 candles for each of 1h, 4h and 1d, discards the in-progress candle(s), and retains the latest 200 completed candles, using Binance server time for completed-candle validation.
- Up to five candidates are analyzed by default, with a maximum of ten and two workers to bound synchronous request load.
- Candle/server-time failures are represented as unavailable timeframe rows and fail closed through the technical validator.
- Added unit tests for liquidity prioritization, duplicate handling, accounting, failure isolation, endpoint wiring, completed-candle filtering and final-verification routing.
- Updated README endpoint documentation.

## Safety and decision policy

- Existing `APP_ACCESS_MODE=private`, `BINANCE_DATA_ACCESS_ENABLED`, and `UNIVERSE_SCAN_BINANCE_ENABLED` gates are inherited from the existing scan route. This change does not bypass or enable them.
- The technical shortlist stage always returns HOLD and signal-ineligible. The endpoint then runs the existing final signal engine on at most the three highest technical-ranked candidates, using retained 1h/4h/1d completed candles plus a fresh same-Binance event-time trade (maximum age 30 seconds). Any BUY/SELL is a conditional research scenario only; `is_trading_signal=false` and `execution_enabled=false`. Missing, stale, mixed-venue, conflicting or malformed evidence remains HOLD.
- No exchange account credentials, order endpoints, automated trading, paid services, subscriptions, Render secrets, merge, or production deployment were added.
- The provider gate remains disabled in production until the owner resolves the provider-use policy. CoinLore's current API documentation says its free API is available for personal and commercial projects with attribution and recommends about one request per second; its separate Terms page still contains broad restrictions on automated data mining/copying/redistribution. Do not infer legal clearance from API accessibility alone.
- Binance provider-use restrictions remain unresolved; this endpoint must remain gated off until the specific hosted use is cleared.

## Verification status

- Tests were authored in `tests/test_universe_pipeline.py` and `tests/test_universe_api.py`.
- Exact-head GitHub Actions run **51875817095** on commit `e9cc862270b24c8e76b4406405f29cf190ca8359` passed: **339 backend tests passed, 1 existing Starlette/httpx deprecation warning; frontend JavaScript syntax passed; 28 frontend regression tests passed**. These are automated tests, not a live provider scan.
- No live provider scan was performed. No actual asset coverage, candle availability, candidate ranking or trading signal is claimed.
- The endpoint is synchronous and in-process. It does not persist scan jobs/results or resume work after a Render process restart. A durable worker/checkpoint store remains separate work.

## Next required work

1. Complete independent code review and validate the final-verification path against stale, future-dated, mixed-venue and restricted-provider cases.
2. Independently review endpoint access control, per-request rate budget, and worst-case execution time.
3. Resolve written/provider-terms clearance or replace the restricted exchange source before enabling the scan flags.
4. Add durable job/checkpoint persistence and resumable processing before claiming reliable 10,000-asset unattended scanning.
5. Keep BUY/SELL conditional and non-executable; add historical backtesting and calibration before treating research scores as predictive.
6. Add dashboard progress/history only after durable job semantics exist.
