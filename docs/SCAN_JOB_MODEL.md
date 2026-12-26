# SQLite-backed scanner jobs

Status: **implemented in draft PR #143; SQLite job API, worker, checkpoints, idempotency and no-store response middleware are present. Exact-head CI on 74e4fe252f7d6265074b6f79d98927f711c5a99d passed twice: 361 backend tests, 28 frontend tests and app.js syntax validation.**

The synchronous endpoints remain unchanged:
- `POST /api/v1/research/universe/scan`
- `POST /api/v1/research/universe/analyze`

The new private job API wraps the bounded deep-analysis endpoint:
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

The worker refreshes its heartbeat every 10 seconds. On startup and periodically while idle (every five seconds), jobs with a heartbeat older than 60 seconds are checked transactionally. Periodic checks matter when a process restarts before the last heartbeat has aged past the stale threshold. A valid version-1 checkpoint can be requeued at most twice; malformed/unknown-version checkpoints and exhausted retries fail closed as `interrupted_no_resume`.

**Important current limitation:** the existing scanner is a monolithic synchronous analysis function. The current worker checkpoints the analysis stage and final result, but it does not yet persist completed candidate batches or resume at a candidate offset. An interrupted scan resumes from saved deep-analysis candidate results; in-flight candidates and final verification are retried. This is bounded restart retry, not full partial-progress recovery. The API progress projection currently reports coarse stage status, not measured nine-stage funnel counts.

No full scan result is exposed by the status API. Completed results are stored inside the bounded checkpoint; the public projection exposes only status, decision summary and candidate count. Checkpoints are capped at 1 MiB and request payloads at 32 KiB.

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

- Latest documented scanner feature head: 74e4fe252f7d6265074b6f79d98927f711c5a99d.
- Actions runs 51896087946 and 51896083086 both passed: 361 backend tests passed, 5 non-blocking deprecation warnings; 28 frontend tests passed, 0 failed; app.js syntax check passed.
- The latest tested head includes the coverage contract, unique-asset deduplication, scan completion timestamps, fresh candle-refetch completeness, SQLite job-ID propagation, no-store middleware and the documentation updates.
- No real provider-backed 10,000-asset scan was run; provider flags remain disabled. SQLite durability still requires an authorized persistent volume. Private AI memory remains blocked until a separate private repo exists.
