# 10,000-Asset Market Scanner — Engineering Audit

**Repository:** `subediujwal/crypto-live-data-network`  
**Parent implementation:** draft PR #132, branch `feat/market-universe-screening`  
**Hardening branch:** `feat/market-universe-hardening-v2`  
**Hardening PR:** draft PR #134 (stacked on #132)  
**Audit date:** 2026-12-26  
**Production:** unchanged — no merge or deployment

## Executive status

**PARTIAL IMPLEMENTATION. The full master mission is NOT complete and is NOT production-ready.**

The existing branch adds an owner-only, provider-gated, first-pass spot-market liquidity screen. This hardening slice makes the selected universe deterministic and caps it at 10,000 assets, reconciles provider catalogue counts before making venue requests, excludes markets without explicit Spot permission, and prevents false market-cap provenance. It also adds a pure technical-ranking helper for validated 1h/4h/1d candle bundles, including EMA200 and transparent directional score components.

This is still not an end-to-end multi-stage scanner: the technical helper is not yet invoked by a durable scan worker or the catalogue scan API. It does not produce verified BUY/SELL signals, persistent scan history, or a dedicated scanner dashboard.

## What the current code does

1. Reads the lightweight CoinLore global `/assets/` identity catalogue through the existing cached adapter. The full catalogue count is reported separately from the selected scan size.
2. Validates that `raw rows = unique valid identities + invalid rows + duplicate provider IDs`. If those counts do not reconcile, the route fails closed before calling the venue.
3. Deterministically selects up to 10,000 assets. Positive provider ranks sort first; valid secondary market-cap ranks are used when the primary rank is malformed; stable provider IDs break ties. Unranked identities follow in provider-ID order.
4. Obtains a cached Binance Spot `exchangeInfo` catalogue and bulk `ticker/24hr` snapshot, only when the existing private-mode gate and both provider flags are enabled.
5. Screens for a unique asset symbol mapped to an exchange-reported `TRADING` Spot pair, explicit `isSpotTradingAllowed=true`, a fresh service-receipt timestamp, positive price and quote volume, and configured liquidity / optional market-cap thresholds.
6. Ranks eligible pairs by venue-specific 24-hour quote volume, then market cap, then symbol.
7. Returns exact discovered, selected, screened, truncated, ranked and unranked counts plus the venue and catalogue provenance.

Important data semantics:
- CoinLore `/assets/` is an identity catalogue. Its receipt timestamp is not a price-event timestamp.
- Binance `ticker/24hr` is a collection-time bulk statistics response. It does not include a per-asset latest-trade event timestamp.
- Returned candidates remain `live_verified=false`, `data_status=aggregated_screen_only` and `technical_analysis_status=not_run`.
- The CoinLore catalogue does not provide robust cross-chain contract identity in the current adapter. Assets with ambiguous symbols are excluded rather than guessed.
- Market cap is optional; when present, the source label is copied only from explicit provenance fields. It is not automatically labeled as coming from the Top 10,000 snapshot.

## Technical ranking helper added in this branch

### `app/analysis/universe_technical.py`
- Validates one Binance Spot observation per 1h, 4h and 1d timeframe, including matching symbol, exchange-server-time completion metadata, receipt freshness, and at least 200 closed candles.
- Rejects missing/duplicate intervals, mixed venues, stale/future receipt times, unclosed candles, invalid OHLC bounds, inconsistent candle boundaries, gaps and stale final closes.
- Reuses the existing RSI/MACD/ATR/EMA20/EMA50/pivot analysis and calculates EMA200, volume expansion, ATR percentage, and trend/momentum/volatility metrics.
- Produces separate bullish/bearish weighted research scores with trend, momentum, volume, liquidity, volatility, multi-timeframe agreement and data-quality components.
- Always returns `signal=HOLD` and `signal_eligible=false`; a fresh event-time trade and the existing final signal engine remain separate prerequisites. Scores are not probabilities.
- The helper is currently standalone and is **not yet called by the 10k catalogue scan route or a background worker**.

## Hardening changes in this branch

### Universe sizing and accounting
- Added a strict maximum universe size of 10,000 with a validated request parameter.
- Added provider-rank ordering and deterministic provider-ID tie-breaking.
- Kept the full provider-discovered count distinct from the count selected for screening.
- Reconciles raw/unique/invalid/duplicate catalogue totals before any Binance call.
- Exposes selected, screened, truncated, ranked-selected and unranked-selected counts.

### Market eligibility and provenance
- Requires `isSpotTradingAllowed=true`; a missing or false permission flag is not accepted.
- Keeps identity-symbol ambiguity fail-closed.
- Removes the hard-coded “CoinLore Top 10,000” market-cap source label.
- Reuses the same rank-validation logic for selected-asset accounting.

### Regression tests authored
- 10,001 test identities are ranked and capped to 10,000 deterministically.
- Rank ties, unranked ordering, secondary-rank fallback and invalid caps are covered.
- Missing Spot permission and absent market-cap provenance are covered.
- CoinLore fresh and cached raw/invalid/duplicate counts are checked, including the directory endpoint populating the shared catalogue cache.
- The route-level synthetic 15,000-asset catalogue fixture expects exactly 10,000 selected and screened, and separately reports the other 5,000 as truncated.

All fixtures are mocked. They prove neither actual provider coverage nor live endpoint health.

## Coverage / acceptance accounting

| Required live measure | Result |
|---|---|
| Actual CoinLore identities discovered | **Not measured — no live scan** |
| Actual unique assets selected | **Not measured — no live scan** |
| Actual venue markets / ticker rows retrieved | **Not measured — provider gate remains off** |
| Actual assets screened | **Not measured — no live scan** |
| Actual fully validated OHLCV assets | **0 verified** |
| Actual technical-analysis assets | **0 verified** |
| Actual deeply analysed assets | **0 verified** |
| Actual final independently verified candidates | **0 verified** |
| Actual BUY / SELL / HOLD signals from this scanner | **0** |

The 15,000-asset fixture is synthetic input to a test. It is not a live discovery result and must not be reported as the number of CoinLore assets returned.

## Provider permission and free-source constraints

### CoinLore
- API FAQ: https://dev.coinlore.com/cryptocurrency-data-api
- Website Terms of Use: https://www.coinlore.com/terms-of-use
- API reference: https://api.coinlore.com/api/v2/docs/

The API FAQ states that API use is free and describes personal and commercial use with visible attribution. The website Terms contain broader restrictions on commercial use of CoinLore content without written consent. These published statements are not obviously aligned. The project should keep visible attribution and obtain written clarification for the exact hosted use, display, caching and redistribution of raw or derived data before broadening access. Public availability and a free endpoint do not, by themselves, settle these questions.

### Binance
- Official API Market Data Terms (version 1.0, last updated December 4, 2026): https://bin.bnbstatic.com/static/cms/cg08ou2ak0tn7mcplvfg/file/357e770240217327e18cb0709bffb5012253c00efaa7b52eb96add4d2fdb99c9.pdf
- Official Binance Public Data FAQ: https://github.com/binance/binance-public-data/blob/master/FAQ.md

The current terms describe specified non-commercial research and personal own-funds uses but do not give a blanket right to offer a customer-facing data product, host or redistribute derivative feeds, or distribute datasets and research outputs to third parties. Whether this owner-operated, hosted application and any future signal presentation fit permitted use must be confirmed directly with Binance. Until there is written clearance for the intended usage, both `BINANCE_DATA_ACCESS_ENABLED` and `UNIVERSE_SCAN_BINANCE_ENABLED` must remain false. Do not bypass 403/418/429/451 restrictions.

## Work still required before the master mission can be accepted

1. **Durable asynchronous jobs:** persistent scan IDs, progress, retry state, resumable stages, cross-process duplicate-job exclusion and a bounded worker queue. Existing process-local locks and caches are not durable or multi-instance coordination.
2. **Observation storage:** persist provider, asset identity, market identity, source event time, receipt time, age, validation outcome, missing fields, error information and exact observation IDs.
3. **Exchange-grade verification:** fetch fresh same-venue trades and completed candles. A bulk ticker timestamp is not sufficient. Validate OHLCV shape, closure, continuity, timestamps, symbol mapping and stale observations.
4. **Technical pipeline integration:** The new pure helper supplies a validated 1h/4h/1d ranking layer with EMA20/50/200, RSI, MACD, ATR, support/resistance, volume expansion, trend, momentum, volatility and transparent directional score components. It is not yet wired to retrieve candles for the top 10–20 scan candidates or invoked from the scan route.
5. **Multi-timeframe confirmation:** separate 1h, 4h and daily validation and agreement. Missing or incomplete timeframes must block a confirmed signal.
6. **Transparent ranking:** trend, momentum, volume, liquidity, volatility, multi-timeframe agreement and data-quality score. Current ranking is primarily volume-based and must not be described as the requested quantitative model.
7. **Deep and independent verification:** deep-analysis limit of 10–20 candidates and final fresh independent checks of 3–5 candidates.
8. **Signal engine:** reproducible evidence-linked BUY/SELL/HOLD records, calibrated confidence, only-when-justified entry/risk/targets, invalidation and expiry. HOLD with exact reasons when evidence fails.
9. **Persistent website dashboard:** live progress, provider health, all stage counts, failed requests, freshness, ranking, filters, individual analysis and signal history. This branch has not built the scanner dashboard.
10. **Provider and operational acceptance:** written provider-use clearance, live read-only coverage measurement, permitted-rate review, load/concurrency testing, security review and independently executed automated tests.

## Runtime and durable-storage feasibility

A read-only inventory of the connected Render workspace found the Crypto Live Data Network API web service, but **no configured Postgres instance, Key Value instance or Render Workflow**. The repository README describes the API as a Render Free web service and says there is no database or paid add-on configured.

The current free runtime cannot safely store authoritative scan history on its local filesystem:
- Render documents Free web-service filesystems as ephemeral; local SQLite changes are lost when the service restarts, redeploys or spins down.
- Persistent disks are not available to Free web services.
- Render Free Postgres is limited to 1 GB and expires after 30 days, so it is not a durable long-term history store.
- Render's free-service documentation only lists Free web services, Postgres, Key Value and static sites; other service types do not support Free instances. An always-on Render background worker is therefore outside the existing no-cost setup.

Official platform references:
- Render Free limitations: https://render.com/docs/free
- Render persistent disks: https://render.com/docs/disks
- Render pricing: https://render.com/pricing

A potential no-cost persistent database option is Neon Free, which currently documents 1 GB Postgres storage per project, 100 compute-unit-hours per project per month, 5 GB egress per project per month, and mandatory scale-to-zero after five minutes of inactivity. This can support a small persisted job/observation store, subject to quotas and cold starts, but it is not an always-on worker:
- Neon plan limits: https://neon.com/docs/introduction/plans

**Owner provisioning required:** create/authorize a free Neon project and configure its connection string as a Render secret named `DATABASE_URL`. No credential was provided to this task, no database was created, and no service environment was changed. A local SQLite fallback is intentionally not used because it would falsely imply durability.

A resumable job design can use Postgres as the queue and checkpoint store while an in-process worker on the existing Free web service is awake, but execution would be best-effort and would pause when Render spins down the service. To meet strict always-on/background processing guarantees without a paid worker, a usable free compute runner or owner-approved alternative is still required.

## Test and release status

- Latest exact-head GitHub Actions run: **51874600810**, commit `4176a2a475d727d47374e813e971563650d167f6`, conclusion **success**.
- Backend pytest: **330 passed, 1 warning** (Starlette's existing httpx/TestClient deprecation warning).
- Frontend market-data regressions: **28 passed, 0 failed**.
- Frontend JavaScript syntax check (`node --check app/web/app.js`): **passed**.
- The CI run exposed a pre-existing homepage gap: market-leader row markup was built but not assigned to `#home-market-leaders`. The feature branch now renders the top ten returned assets and updates the regression assertion to verify the safer finite-value mover sort; the regression suite passes.
- New regression tests are in `tests/test_universe_scanner.py`, `tests/test_coinlore_adapter.py`, `tests/test_app_features.py` and `tests/test_universe_technical.py`. They use synthetic fixtures; they do not validate actual provider coverage.
- No live provider scan was performed. Binance scanner flags remain disabled; no live discovery or 10k scan count is available.
- PR #134 remains **open and draft**, base `feat/market-universe-screening`, head `feat/market-universe-hardening-v2`. GitHub reports the branch clean/mergeable relative to its parent. PR #133 is superseded and remains open/draft; its description directs reviewers to #134.
- No merge, production deployment, database provisioning, Render environment change, payment, secret handling, exchange account, order endpoint or automated trading action was performed.

## Release decision

Keep PR #132 and the stacked hardening PR #134 as drafts. Do not merge or deploy this slice until CI can actually execute, provider permissions are clarified, and subsequent stages are implemented and verified. The full 10,000-coin intelligent scanner mission remains open.


## 2026-12-26 follow-up — pipeline, jobs and measured coverage

- Draft PR #143 now connects the global identity/venue liquidity screen to bounded 1h/4h/1d technical analysis and an independent final same-venue candle/trade verification step. The earlier audit statement that the technical helper was not connected is superseded for this feature branch.
- The branch adds a private SQLite-backed scanner job API with idempotency, bounded worker, heartbeat, checkpoint and restart-recovery logic. It is single-process/single-instance. On Render Free, the default filesystem is ephemeral; this is not durable across instance replacement/redeploy without an authorized persistent volume. No paid disk/database was created.
- The nine-stage measured coverage contract is now emitted: stages 1–5 by first-pass scan, stages 1–9 by full analyze/job reports. Unknown stages are null, counts are monotonic, and aggregate signal denominator is explicit.
- The latest code/test head before this documentation update passed 361 backend tests (5 warnings), 28 frontend tests and app.js syntax validation. New follow-up tests after the first-pass timestamp fix are pending.
- No live provider scan has been performed; Binance flags remain disabled and provider licensing/redistribution clearance remains a release blocker.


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
