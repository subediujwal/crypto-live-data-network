# All-market signal scanner — implementation plan

**Status:** partial API implementation on the feature branch; not yet production released or fully verified.

## Initial market universe

The first supported universe is every Binance Spot market that is:
- actively trading (`status=TRADING`);
- permitted for Spot trading;
- quoted in USDT.

The universe is discovered from Binance at runtime. The exact venue symbol is preserved. Inactive, non-USDT and Spot-restricted markets are excluded. Leveraged-token suffix exclusions (UP/DOWN/BULL/BEAR) remain a naming heuristic and require provider metadata review.

## Implemented API layers

1. `GET /api/v1/scanner/binance-spot/universe` — dynamic point-in-time eligible universe and exclusion reasons.
2. `GET /api/v1/scanner/binance-spot/screen` — obtains one Binance venue-wide `/api/v3/ticker/24hr` snapshot, joins it to every eligible universe symbol, reports missing ticker rows, and ranks matched pairs by rolling 24-hour quote volume.
3. `GET /api/v1/scanner/binance-spot/research-batch?offset=N&batch_size=2` — runs existing strict three-timeframe signal research over a bounded slice of the ranked screen. Batch size is capped at three. The response includes a caller-managed `next_offset` cursor, per-symbol report or unavailable reason, and batch coverage.

The ticker adapter validates rows, skips malformed/duplicate symbols, preserves source URL and receipt time, and explicitly marks rolling ticker statistics as `live_verified=false`. The 24-hour screen is activity ranking, not a directional signal.

## Remaining implementation and release work

- The feature branch now includes a responsive scanner workspace with coverage cards, ranked market rows, per-symbol ticker gaps, user-triggered research batches, and a sessionStorage-backed cursor. The user advances batches explicitly; there is no automatic full-universe loop.
- Improve cross-tab/restart recovery and aggregate scan-run coverage. Current API cursor is stateless/caller-managed; the UI sessionStorage state is per browser tab session, and no durable server-side checkpoint exists.
- Add aggregate scan-run status/coverage across multiple batch calls, including durable last-success time if an allowed free-tier mechanism is feasible.
- Review leveraged-token classification against exchange metadata.
- Add more exchanges only with distinct venue-native identities and attribution.
- Execute exact-head CI, full backend/frontend tests, browser checks, and real production-region endpoint checks before release.

## Safety, limits and operational behavior

- Research only: no exchange credentials, account endpoints, orders or automated trading.
- No paid APIs, infrastructure, spending, or plan upgrades.
- Binance requests share the adapter's serialized request gate and cooldown. 403/418/429/451 restrictions must stop requests; never bypass a restriction through another venue.
- The screen snapshot is cached for up to six hours in process memory to keep paged research on one stable ranking; it is not durable across restarts or multiple instances. Each batch submits the screen generated_at value; the API returns HTTP 409 if the snapshot changed, preventing silent cursor drift.
- The detailed research endpoint is request-driven, not a background worker. It processes at most three symbols per request to bound provider load and response duration. The caller must persist and submit the cursor to resume.
- Existing signal eligibility remains strict: completed Binance Spot 1h/4h/1d candles plus a fresh same-symbol Binance trade. Incomplete evidence remains HOLD/unavailable; never fabricate BUY/SELL.
- Do not claim all coins have verified directional signals merely because they were included in the broad screen.
- No production merge/deployment is performed by this implementation branch.

## Required verification before release

- Unit tests for dynamic universe filtering, malformed/duplicate ticker rows, missing ticker coverage, ranking, cursor progression, batch bounds, partial provider failures, rate-limit cooldown and honest coverage.
- Full backend pytest and frontend tests on the exact PR head.
- Browser-smoke test at mobile and desktop widths.
- Verify all public endpoints against the live Render deployment before claiming live market coverage.
