# SQLite-backed scanner jobs

Status: **merged into main by PR #155. Direct Binance Spot pair discovery, 15m/1h/4h/1d candle analysis, BTC-relative strength, bounded 500-pair batches, per-candidate checkpoints, provider circuit breaker and scanner dashboard are implemented. Exact-head CI on PR #155 commit ba5ac30be8d15c0603297f5e04c3209f477918c8 passed: 441 backend tests, 28 frontend tests, coin-comparison regressions and JavaScript syntax check.**

The synchronous endpoints remain unchanged:
- `POST /api/v1/research/universe/scan`
- `POST /api/v1/research/universe/analyze`

The new private job API wraps the Binance-native scanner pipeline. It discovers pairs from Binance exchangeInfo + 24h tickers and does not call CoinLore in the scanner job path:
- `POST /api/v1/scanner/scan` — enqueue a job; returns HTTP 202.
- `GET /api/v1/scanner/latest` — latest safe progress projection.
- `GET /api/v1/scanner/scans/{scan_id}` — status for one UUID.
- `GET /api/v1/scanner/scans/{scan_id}/result` — full report after completion; returns HTTP 409 while queued/running.

All routes require `APP_ACCESS_MODE=private`. Job creation additionally requires both `BINANCE_DATA_ACCESS_ENABLED=true` and `UNIVERSE_SCAN_BINANCE_ENABLED=true`; both remain false by default. The worker does not bypass the existing provider permission gates. The scanner remains research-only and cannot place orders.

## Storage and deployment

The implementation uses Python's standard-library `sqlite3`; it adds no Redis, Celery, paid service, or third-party dependency. It creates a dedicated `scan_jobs` table and schema-version row in `SCAN_JOB_DB_PATH` (default `data/scan_jobs.sqlite3`). This is a new database file, not an existing project database.

**Render persistence gate:** the default Render filesystem is ephemeral. Before relying on job records across a deploy or instance replacement, the owner must configure `SCAN_JOB_DB_PATH` to a path on an already-authorized persistent disk and verify that path in the running service. No disk was created or attached by this change. Without persistent storage, SQLite records can be lost when the Render instance is replaced. Do not claim production durability until this is resolved.

The worker is deliberately in-process and intended for one Render instance. Do not scale this service to multiple instances with this design: SQLite does not provide a cross-instance lease or shared worker coordination. The SQLite file is not encrypted at rest by this application.

## Data model

Each `scan_jobs` row stores:
- UUID `scan_id`, state, timestamps and heartbeat epoch.
- Optional unique `Idempotency-Key` (1–128 safe ASCII characters).
- Bounded JSON request parameters.
- Versioned checkpoint JSON and a small progress projection.
- Resume count and bounded machine-readable failure details.

Terminal states are immutable because updates require `state='running'`. One active queued/running scan is allowed. A different request while one is active receives HTTP 409; a repeated idempotency key returns the original job.

## Recovery and honest limitation

The worker refreshes its heartbeat every 10 seconds. On startup and periodically while idle (every five seconds), jobs with a heartbeat older than 60 seconds are checked transactionally. A valid version-1 checkpoint can be requeued at most twice; malformed/unknown-version checkpoints and exhausted retries fail closed as `interrupted_no_resume`.

**Current bounded-scan behavior:** the scanner processes up to 1,000 eligible pairs per job in sequential batches of at most 500 pairs with two workers. Each completed candidate is checkpointed; after a restart, saved candidate results are reused and unfinished candidates are retried. In-flight candidates and final verification are repeated. A universe larger than 1,000 pairs is explicitly partial; multi-job aggregation is not implemented. The API progress projection reports coarse job-stage progress, while the completed report contains the measured nine-stage Binance-native coverage funnel.

No full scan result is exposed by the status API. Completed results are stored inside the bounded checkpoint; the public projection exposes only status, decision summary and candidate count. Checkpoints are capped at 16 MiB and request payloads at 32 KiB.

## Operational behavior

- The worker starts with the FastAPI application and attempts stale-job recovery.
- No network I/O occurs inside a SQLite write transaction.
- One scan executes at a time in the process.
- The old synchronous endpoints retain their existing behavior and are not silently redirected.
- Request idempotency supplements, and does not replace, route-level request budgets.
- A job that fails the existing private/provider gates is marked failed; job creation itself is gated before enqueue.

## Required acceptance gates

Before merge/deploy:
1. Exact-head GitHub Actions must pass the full backend and frontend suites.
2. Add/verify tests for migration, idempotency, one-active-job concurrency, state immutability, heartbeat, stale recovery, malformed checkpoint handling, worker execution, and API access control.
3. Configure and verify an authorized persistent SQLite path on Render; no production durability claim before this.
4. Confirm service remains single-instance; multi-instance deployment is unsupported.
5. Keep provider flags disabled until data-use permissions are approved.
6. Run a bounded read-only smoke test after explicit deployment authorization.

No production deployment, provider enablement, or automated trading is authorized by this implementation.


## Private response caching

All /api/v1/scanner/* responses are wrapped by a path-scoped middleware that overwrites Cache-Control and Pragma with no-store/no-cache. This includes successful status/result responses and handled authentication, hidden-route, validation, CORS and request-budget responses. Unhandled server-level 500 behavior is not claimed because the framework's outer server-error middleware can generate the response outside this path wrapper. The route-level tests verify no-store for successful job responses and auth/public-mode errors.


## Scan coverage contract

Completed job results now include the measured nine-stage funnel in `coverage_contract`. The job ID is propagated through checkpoints into the report. This is separate from durability: the local SQLite file remains ephemeral on Render Free unless an authorized persistent volume is configured.


## 2026-12-26 exact-head scanner verification

- PR #143 branch was reconciled with current main using merge commit 61d15659b5cbfae79ba71d07e4695287a994cf2e; current feature head before this documentation update is 94023d8c5ee5af7fd475594507468427b3957ecb.
- Both exact-head Actions runs 51895919891 and 51895914209 passed: 361 backend tests passed (5 deprecation warnings), 28 frontend regressions passed (0 failed), and app.js syntax validation passed.
- The scanner now emits measured nine-stage coverage, deduplicates candidates by asset identity, records complete final candle-refetch status, and applies no-store to all /api/v1/scanner responses.
- No live provider scan has been run; provider flags remain disabled. SQLite job state is not durable on Render Free's ephemeral filesystem without an owner-authorized persistent volume.
- The project repository is public; private memory storage remains blocked until a separate private repository is created by the owner. No secrets, paid resources, merge or deployment were created.


## Final exact-head CI checkpoint — 2026-12-26

- Latest pre-main-integration scanner feature head: 74e4fe252f7d6265074b6f79d98927f711c5a99d. The active main-integrated work is PR #155.
- Actions runs 51896087946 and 51896083086 both passed: 361 backend tests passed, 5 non-blocking deprecation warnings; 28 frontend tests passed, 0 failed; app.js syntax check passed.
- The latest tested head includes the coverage contract, unique-asset deduplication, scan completion timestamps, fresh candle-refetch completeness, SQLite job-ID propagation, no-store middleware and the documentation updates.
- No real provider-backed whole-market pair scan was run; provider flags remain disabled. A job is capped at 1,000 pairs and larger universes are reported partial. SQLite durability still requires an authorized persistent volume. Private AI memory remains blocked until a separate private repo exists.

## 2026-12-26 — current PR #155 scanner design

- The scanner job path uses `scan_binance_pair_universe`, which calls Binance Spot exchangeInfo + 24h tickers directly. It does not depend on CoinLore identity catalogues or market-cap snapshots.
- The pair denominator is measured from Binance metadata: raw rows, structurally valid rows, active Spot quote markets, unique eligible pairs, and pairs returned within the 10,000 discovery cap.
- A job analyzes up to 1,000 pairs in sequential 500-pair chunks. The 16 MiB checkpoint cap bounds serialized candidate results. Render Free's default filesystem remains ephemeral, so this is not restart-durable in production without an owner-authorized persistent path.
- Binance HTTP 403/418/429/451 opens a scan-local circuit breaker. The scanner makes no further upstream requests or final trade checks after the restriction response and reports incomplete candle coverage.
- The responsive scanner dashboard is integrated, but it requires private application mode and explicit provider flags. Both Binance flags remain disabled.
- PR [#155](https://github.com/subediujwal/crypto-live-data-network/pull/155) is merged as `bdacb0103db71be2f15f9b0dcfaf1eeb2bd9afd2`. PR #143 is closed as superseded.
- Historical walk-forward backtesting, multi-job aggregation beyond 1,000 pairs, live provider verification, and production deployment remain outstanding.

## Private walk-forward backtest endpoint

`GET /api/v1/scanner/backtest/{symbol}?interval=1h&limit=500` retrieves bounded Binance Spot candles for the requested USDT pair and BTCUSDT, aligns them by exact completed-candle close timestamps, and runs a deterministic long-only baseline.

- Maximum 500 candles per symbol; at least 250 completed and aligned candles are required.
- Signals use only information available through the signal candle; entry is no earlier than the next candle open.
- The strategy applies the seven-factor weights and hard gates, with a 1.5 ATR stop, 2R target, 24-bar time exit, 1% risk budget, 10 bps fee and 5 bps slippage per side by default.
- It uses a chronological in-sample period and three expanding-window out-of-sample folds. If stop and target are both touched in one candle, stop is assumed first.
- Metrics include trade count, net return, win rate, profit factor, average trade return, max drawdown, fees and estimated slippage.
- It is a fixed-rule long-only Spot baseline, not a profitability claim or a full historical universe backtest. Historical constituent snapshots, funding/borrow costs, taxes, partial fills and survivorship-bias control remain unavailable.
