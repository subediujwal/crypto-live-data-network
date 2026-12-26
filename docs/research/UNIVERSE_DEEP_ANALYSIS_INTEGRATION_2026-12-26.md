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
- The provider gate remains disabled in production pending written clearance for the actual hosted use. Current provider checks found:
  - Binance API Market Data Terms, updated 4 December 2026, grant a non-commercial CC BY-NC-SA licence, require a separate written enterprise licence for commercial use, and prohibit hosting datasets or derivative real-time/historical data feeds. This is a material blocker for the current hosted scanner architecture unless Binance confirms the exact use is permitted: https://bin.bnbstatic.com/static/cms/cg08ou2ak0tn7mcplvfg/file/357e770240217327e18cb0709bffb5012253c00efaa7b52eb96add4d2fdb99c9.pdf
  - CoinLore API v2 documentation says free personal/commercial use is available with attribution and recommends roughly one request per second, but the separate Terms page prohibits automated bots/data mining and copying, redistribution or commercial use without express written consent. The conflict needs written clarification before hosted collection is enabled: https://api.coinlore.com/api/v2/docs/ and https://www.coinlore.com/terms-of-use
  - CoinPaprika Free is personal-use only, limited to 2,000 assets and daily OHLCV; commercial use starts on paid plans and redistribution requires Enterprise. It is not a free drop-in replacement for this 10,000-asset customer-facing scanner: https://coinpaprika.com/api and https://coinpaprika.com/api/licensing
- Do not infer permission from public endpoint accessibility. No provider flags were enabled or changed. This audit is an engineering release gate, not legal advice.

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


## 2026-12-26 scanner job and coverage follow-up

- The connected pipeline now emits the nine-stage measured coverage object in the full analyze report. The first-pass scan route reports only measured stages 1–5 and returns null for candle/analysis/final-verification stages.
- Draft PR #143 adds a private SQLite-backed job API with checkpointed results and a single-process worker. It is not production-durable on Render Free's ephemeral filesystem; a persistent volume would require separate owner approval and may incur cost.
- Final verification records `fresh_candle_refetch_complete` separately from the fact that a refetch was attempted. Coverage stage 8 requires complete fresh candles, live-verified same-venue trade and a valid conditional scenario. Stage 9 remains zero unless `signal_eligible` is explicitly true.
- No live scan was run; provider flags remain disabled pending written provider-use clearance.


## 2026-12-26 exact-head scanner verification

- PR #143 branch was reconciled with current main using merge commit 61d15659b5cbfae79ba71d07e4695287a994cf2e; current feature head before this documentation update is 94023d8c5ee5af7fd475594507468427b3957ecb.
- Both exact-head Actions runs 51895919891 and 51895914209 passed: 361 backend tests passed (5 deprecation warnings), 28 frontend regressions passed (0 failed), and app.js syntax validation passed.
- The scanner now emits measured nine-stage coverage, deduplicates candidates by asset identity, records complete final candle-refetch status, and applies no-store to all /api/v1/scanner responses.
- No live provider scan has been run; provider flags remain disabled. SQLite job state is not durable on Render Free's ephemeral filesystem without an owner-authorized persistent volume.
- The project repository is public; private memory storage remains blocked until a separate private repository is created by the owner. No secrets, paid resources, merge or deployment were created.


## Final exact-head CI checkpoint — 2026-12-26

- Latest documented scanner feature head: 74e4fe252f7d6265074b6f79d98927f711c5a99d.
- Actions runs 51896087946 and 51896083086 both passed: 361 backend tests passed, 5 non-blocking deprecation warnings; 28 frontend tests passed, 0 failed; app.js syntax check passed.
- The latest tested head includes the coverage contract, unique-asset deduplication, scan completion timestamps, fresh candle-refetch completeness, SQLite job-ID propagation, no-store middleware and the documentation updates.
- No real provider-backed 10,000-asset scan was run; provider flags remain disabled. SQLite durability still requires an authorized persistent volume. Private AI memory remains blocked until a separate private repo exists.
