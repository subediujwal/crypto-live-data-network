# All-market signal scanner — implementation plan

**Status:** implementation in progress; this document is not evidence of a completed scanner or production release.

## Initial market universe

The first supported universe is every Binance Spot market that is:
- actively trading (`status=TRADING`);
- permitted for Spot trading;
- quoted in USDT.

The universe must be discovered from the venue at runtime and refreshed periodically. Do not maintain a hard-coded coin list. Exclude inactive, delisted, leveraged-token, and non-USDT markets from the initial scanner unless they are explicitly classified and supported later. Preserve the exact venue symbol; do not merge assets or quote currencies across venues.

## Scan design

1. Discover the current eligible symbol universe and retain the source timestamp.
2. Obtain a venue-wide 24-hour ticker snapshot and perform a broad first-pass screen for every eligible symbol.
3. Rank deeper-analysis candidates using transparent liquidity/activity filters. The broad screen must clearly distinguish screening observations from verified trade events.
4. Run the existing strict three-timeframe research (completed 1h/4h/1d Binance Spot candles plus a fresh same-symbol Binance trade) in bounded, resumable batches. Keep a cursor/checkpoint so a timeout or process restart does not silently skip symbols.
5. Expose coverage counts: total eligible, screened, detailed-analysis complete, pending, unavailable, excluded, and last successful scan time.
6. Show per-symbol reasons. Missing, stale, restricted, mixed-venue or incomplete data must remain HOLD/unavailable; never fabricate BUY/SELL.
7. Cache provider snapshots and results, respect Binance shared cooldown/Retry-After, use bounded concurrency and request budgets, and stop on 403/418/429/451. Never bypass a restriction through another venue.
8. Do not run the entire universe synchronously inside one homepage request. The free Render web service is not a durable worker; if persistent background scheduling is required, design a restart-safe free-tier-compatible checkpoint mechanism and document limitations before enabling it.

## Product and safety constraints

- Research only. No exchange credentials, account endpoints, order placement, or automated trading.
- No paid APIs, paid infrastructure, or spending.
- Do not claim that every coin has a full directional signal merely because it was included in the broad screen.
- Keep provider attribution, source/event timestamps, receipt timestamps, and data-quality reasons visible.
- Keep production merge/deployment separate; no production deployment is performed by this implementation branch.

## Required verification before release

- Unit tests for dynamic universe filtering, malformed exchange metadata, duplicate symbols, inactive markets, quote filtering, pagination/checkpoint recovery, rate-limit cooldown, partial failures, and honest coverage counts.
- Integration tests with mocked exchange responses for a complete scan cycle.
- Run JavaScript syntax/frontend tests and full backend pytest on the exact branch head.
- Browser-smoke test at mobile and desktop widths.
- Verify the public endpoint from the actual Render region before claiming live market coverage.


## Implementation progress — first vertical slice (2026-12-25)

Implemented on `feat/dynamic-all-market-signal-scanner-20261225`:
- Binance adapter now exposes public `/api/v3/exchangeInfo` metadata with source URL, receipt time and an explicit non-live-verified status.
- A pure eligibility filter discovers all metadata rows that are `TRADING`, USDT-quoted and explicitly Spot-permitted; it excludes malformed rows, duplicate symbols and known leveraged-token suffixes with reason codes.
- `GET /api/v1/scanner/binance-spot/universe` exposes the dynamic point-in-time universe with eligible/excluded counts, source provenance and a 60-second process-local cache.
- Focused tests cover eligibility, exclusions, malformed metadata, adapter contract, endpoint output and provider failure without cross-venue fallback.

Not implemented yet:
- Broad 24-hour ticker collection and liquidity/activity screening.
- Bounded resumable multi-timeframe analysis batches.
- Persistent checkpoints, scan status/coverage API and coin detail UI integration.
- Additional exchanges.
- CI execution, full test suite and browser/live production verification.

The endpoint must not be described as an all-market signal scanner. It is only the first universe-discovery layer. The cache is process-local and not durable across Render restarts or multiple instances. Known leveraged tokens are filtered by base-asset suffix convention (UP/DOWN/BULL/BEAR), which is a heuristic and should be reviewed against provider metadata before release.
