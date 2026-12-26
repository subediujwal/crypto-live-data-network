# Scan-job persistence design

Date: 26 December 2026

Status: proposed engineering design; no database provider selected or connected.

## 1. Current state and failure mode

`app.scan_jobs.ScanJobStore` is currently a synchronous SQLite implementation. It opens one local file (default `data/scan_jobs.sqlite3`), enables WAL and foreign keys, uses SQLite placeholders and `BEGIN IMMEDIATE`, and stores job metadata/checkpoints plus normalized candle sections in two related tables. The store is documented as single-process/single-instance only.

This is acceptable for local development and deterministic unit tests. It is not a durable production contract on a Render Free web service: its local filesystem is ephemeral, and a restart, redeploy or spin-down can discard queued jobs, checkpoints, completed reports and normalized candle sections. A PostgreSQL URL cannot safely be substituted into the existing implementation because transaction, locking, row-factory, placeholder and connection-lifecycle semantics differ.

## 2. Goals

- Preserve the current `ScanJobStore` behavioral contract for create/idempotency, one-active-job admission, claim, heartbeat, checkpoint, finish/fail, stale recovery, result reads and bounded retention.
- Keep SQLite as the default local/test backend.
- Add PostgreSQL as an explicitly configured durable backend without silently falling back to SQLite.
- Preserve normalized candle-section storage and foreign-key cascade cleanup.
- Make concurrent web workers safe: no duplicate claim, no more than one active scan across instances, and atomic idempotency.
- Fail closed on storage connection, migration, schema-version or transaction errors. Never report a job as durably queued if its insert did not commit.
- Keep credentials out of source control, logs, API responses and audit artifacts.
- Require no live exchange calls or trading in storage tests.

## 3. Non-goals

- Choosing or provisioning a database vendor/account.
- Adding a paid service or changing Render plans.
- Automatically migrating production SQLite files (the current Render filesystem is not durable and there is no supported production dataset to migrate).
- Enabling Binance access, changing provider-use flags, merging feature PRs or deploying.
- Claiming exactly-once execution of an external scanner. A worker may repeat work after a crash; job state transitions and checkpoint writes must be safe and idempotent.

## 4. Proposed architecture

Introduce a small storage configuration/factory boundary while retaining the public store methods:

- `SCAN_JOB_STORAGE=sqlite` selects the local SQLite implementation. This remains the default only for development and tests.
- `SCAN_JOB_STORAGE=postgres` selects a PostgreSQL implementation.
- `DATABASE_URL` is required when PostgreSQL is selected. Parse and validate it without printing it. Require TLS for remote connections; allow local test URLs only in test configuration.
- Unknown storage modes, missing PostgreSQL credentials, unsupported schema versions and failed migrations are startup errors. There is no automatic fallback from PostgreSQL to SQLite.
- Keep the synchronous interface initially because the current FastAPI routes and worker are synchronous. Use a bounded connection pool or bounded connection-per-operation strategy; do not create an unbounded connection per request.
- Keep serialization limits, retention policy and freshness expiry behavior in shared application logic rather than duplicating them across engines.

The first implementation should use a PostgreSQL driver with dictionary-style rows and parameterized queries. A compatibility wrapper is acceptable only if it has explicit tests for transaction boundaries and SQL translation; prefer engine-specific repository methods where SQLite and PostgreSQL semantics differ.

## 5. PostgreSQL concurrency contract

SQLite's `BEGIN IMMEDIATE` currently serializes writers. PostgreSQL must implement equivalent business guarantees explicitly:

1. **One active job globally:** create a singleton admission/lock row (or a transaction-scoped advisory lock with a documented stable key). Acquire it before checking for an existing active job and inserting a new job. Keep the active-state check and insert in one transaction. Add a database-level invariant where practical so application bugs cannot create multiple active jobs.
2. **Idempotency:** retain a unique constraint on `request_key`. Handle a unique-key race by reading and returning the existing row after rollback/retry; never create a second job for the same key.
3. **Claiming:** claim a queued job in one transaction using `SELECT ... FOR UPDATE SKIP LOCKED`, ordered by creation time, then transition it to running before commit. Two worker processes must not claim the same job.
4. **Heartbeat/checkpoint/finish/fail:** use parameterized updates and state predicates. A terminal job cannot be revived by a late heartbeat or checkpoint.
5. **Candle sections:** preserve primary key `(scan_id, symbol, interval)`, foreign key cascade, and atomic checkpoint-plus-section writes.
6. **Retention:** delete old terminal jobs in a bounded transaction; rely on verified cascade behavior to remove candle rows. Never prune queued/running jobs.
7. **Isolation/retry:** document transaction isolation and bounded retry behavior for serialization/deadlock errors. Do not retry arbitrary application or validation failures.

## 6. Schema and migration plan

- Preserve logical schema versioning but move to explicit ordered migrations with a migration ledger (version, applied timestamp, checksum).
- Create the job table, indexes, candle-section table and foreign keys in a transaction where the PostgreSQL DDL permits.
- Use the singleton active-job admission row defined in migrations/postgres/001_scan_job_storage.sql; lock it with SELECT ... FOR UPDATE before active-job check and insert.
- Migration execution must be serialized (PostgreSQL advisory migration lock or equivalent).
- Startup verifies the latest migration version and fails on unknown newer versions.
- Do not silently reinterpret existing SQLite files as PostgreSQL. Local SQLite remains independently migratable.
- If an operator later needs to move a real dataset, provide an explicit offline export/import command with row counts, checksum verification, foreign-key validation and a rollback plan. This is not part of initial provider activation.

## 7. Test matrix and release gates

### Unit tests (run for every backend)

- Existing scan-job behavior suite passes unchanged or with only backend-neutral fixture changes.
- Idempotency under repeated requests and concurrent inserts.
- Only one active job under concurrent admission attempts.
- Two workers cannot claim one queued job twice.
- Checkpoint and normalized candle rows commit atomically; injected failure rolls both back.
- Restart recovery preserves checkpoints and rehydrates empty compact checkpoints.
- Finish/fail/heartbeat state predicates prevent terminal-state mutation.
- Retention deletes terminal jobs and cascades candle rows, never active jobs.
- Connection failure, migration failure and unsupported schema fail closed.
- No secret values appear in exception messages or logs.

### PostgreSQL integration tests

Run against a real ephemeral PostgreSQL service in CI (not SQLite emulation). Include at least two independent store instances and concurrent threads/processes to verify cross-instance locking and claim behavior. Test supported PostgreSQL major versions explicitly.

### Operational verification before production

- Confirm selected database plan, region, backups/PITR, connection limits, egress, maintenance and restore process.
- Configure secret `DATABASE_URL` through Render's environment settings; never commit it.
- Verify TLS, connection pooling limits, migration logs (without credentials), readiness behavior and backup restore.
- Restart/redeploy the API and prove queued/running/completed jobs and candle sections remain available.
- Prove database outage returns a bounded 503/error without silently creating a local SQLite database.
- Keep scanner provider flags disabled until separate written market-data hosting rights are resolved.

## 8. Rollout sequence

1. Implement the configuration/factory and backend-neutral store contract on a dedicated branch.
2. Add PostgreSQL schema/migrations and adapter while preserving SQLite tests.
3. Add PostgreSQL integration CI with real concurrent workers.
4. Review failure semantics, connection bounds, migration rollback and secret redaction.
5. Select a provider only after the owner approves its cost, region, retention and backup trade-offs.
6. Configure credentials manually in the hosting dashboard; verify persistence and restore.
7. Only then consider merging the scanner feature stack and enabling private scanner routes. Keep Binance provider flags off until data-use permission is independently cleared.

## 9. Current decision

No provider has been selected. No database, account, credential, paid plan, Render setting or production resource has been created or changed. Until PostgreSQL support is implemented and verified, the existing SQLite store must be treated as local/single-instance storage, not production-durable storage.

## 10. Source-level SQL compatibility audit

A source review of the current 679-line app/scan_jobs.py confirms that a generic placeholder-rewriting adapter alone is not sufficient. The implementation contains these concrete SQLite assumptions that must be removed or isolated before PostgreSQL can be enabled:

| Current construct | PostgreSQL-safe implementation requirement |
| --- | --- |
| sqlite3.connect(..., isolation_level=None) and sqlite3.Row | Explicit connection lifecycle, bounded connections, dictionary row factory, and tested transaction cleanup. |
| PRAGMA busy_timeout, PRAGMA foreign_keys, PRAGMA journal_mode=WAL | SQLite-only initialization; PostgreSQL must use database-native connection and durability settings. |
| BEGIN IMMEDIATE in admission, claim, checkpoint, finish and recovery | Replace with explicit PostgreSQL transactions plus admission locking and row-level claim locking; do not translate blindly to BEGIN. |
| ? positional placeholders | Use the selected PostgreSQL driver's parameter style; keep all values parameterized. |
| sqlite3.Row name indexing and db.in_transaction | Preserve equivalent row access and reliable rollback-state handling through a documented adapter contract or repository boundary. |
| heartbeat_at_unix IS ? in stale recovery | Use null-safe PostgreSQL comparison (IS NOT DISTINCT FROM) with a race-safe state predicate. |
| LIMIT -1 OFFSET ? in terminal retention | Use PostgreSQL-compatible bounded ordering/offset syntax. |
| scan_job_schema(version) single-row update | Replace with ordered migration records and a checksum ledger; serialize migration execution. |
| ON CONFLICT ... excluded candle upsert | Retain atomic upsert semantics and verify row counts/foreign-key cascade against PostgreSQL itself. |

The existing tests also reach into the private SQLite connection to mutate rows for recovery and inspect sqlite_master. Those are valuable SQLite migration tests but cannot be treated as backend-neutral contract tests. New PostgreSQL tests must use supported test helpers or direct PostgreSQL inspection, and the shared behavioral tests must avoid depending on SQLite internals.

### Implementation boundary chosen

Do not convert the existing class in-place by globally rewriting SQL. First separate the store's behavioral contract from engine-specific connection, transaction, schema and query operations. Keep the SQLite implementation behavior stable; implement PostgreSQL with its own transaction-safe operations. Only then switch construction through an explicit configuration factory. This prevents a partial PostgreSQL mode from accidentally starting with SQLite semantics or creating a local database after a connection failure.

## 11. Initial PostgreSQL schema artifact

A first baseline DDL artifact now exists at `migrations/postgres/001_scan_job_storage.sql`. It defines the job and normalized candle tables, state and resume-count constraints, lookup indexes, cascading candle cleanup, a version/checksum migration ledger, and the singleton admission-lock row. The admission-lock row is the selected serialization mechanism for create-or-get; the application must lock it inside the same transaction as the active-job check and insert.

This SQL has been reviewed against the current SQLite logical schema but has **not** yet been executed against PostgreSQL. It is not production-ready until a migration runner verifies checksums, serializes migration application, handles rollback, and real PostgreSQL CI validates schema creation, concurrency, and cascade behavior.


## 12. Migration runner and real-PostgreSQL CI

The branch now includes `scripts/migrate_scan_jobs.py`, an optional `psycopg` dependency extra (`.[postgres]`), and `.github/workflows/postgres-migrations.yml`. The runner applies ordered SQL files under a transaction-scoped PostgreSQL advisory lock, records SHA-256 checksums, refuses checksum drift, and emits sanitized failure messages rather than printing the DSN or raw driver error. The workflow starts a disposable PostgreSQL 16 service, applies the migration twice to check idempotency, and verifies the tables, singleton admission row, migration version and `ON DELETE CASCADE` foreign key. The workflow also listens to PRs targeting `fix/**`, which is required for this stacked branch's current base.

The workflow has been committed but its CI result is not yet available. This validates the schema/migration layer only; the PostgreSQL `ScanJobStore` implementation, concurrent admission/claim integration tests, and production connection/startup wiring remain outstanding.


## 13. PostgreSQL adapter implementation status

The branch now contains an initial `PostgresScanJobStore` in `app/postgres_scan_jobs.py` and an explicit `create_scan_job_store()` factory used by API startup. SQLite remains the default. Selecting `SCAN_JOB_STORAGE=postgres` requires a valid PostgreSQL `DATABASE_URL`; unsupported modes, missing schema/admission lock, missing driver, and failed migrations abort startup rather than falling back. Remote URLs must specify `sslmode=require` or stronger. Connections are bounded to five per application process.

The adapter implements:
- transaction-scoped singleton-row locking for create/idempotency/admission;
- idempotency lookup inside the admission transaction;
- queued-job claiming with `FOR UPDATE SKIP LOCKED`;
- the existing synchronous store operations through a narrow PostgreSQL connection facade, including SQLite-to-PostgreSQL null-safe comparison and retention syntax translations;
- shared candle normalization/rehydration logic and existing state predicates.

Real PostgreSQL integration tests now cover concurrent same-key submission, cross-instance single-active-job admission, competing claims, completed Futures candle rehydration, and checkpoint/candle recovery after a stale worker is requeued. CI also runs the existing SQLite scan-job regression suite against the same branch.

### Verification caveat

The first real-PostgreSQL CI attempts exposed issues in package discovery, psycopg's row-factory contract, command-only result sets, and ambiguous candle-upsert comparisons; these were corrected in subsequent commits. PostgreSQL 16 CI is now green on code commit `9e8a67978411fb7311fb32f459060883813c0c57`: **21 tests passed**, migrations applied, migration rerun was idempotent, and schema, foreign-key cascade, and single-active-job unique-index assertions passed. The latest PR-head change after that tested commit is documentation-only. This verifies the tested implementation on PostgreSQL 16, but does not make it production-ready or prove all operational failure modes. It has not been connected to Render or any external database.


The latest full verification including checkpoint recovery passed on PostgreSQL 16: **21 tests passed**. The CI workflow also confirmed migration idempotency, required schema tables, the global admission lock, the single-active-job unique index, and cascading candle-row deletion.
