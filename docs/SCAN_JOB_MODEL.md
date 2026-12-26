# Durable scan job model — owner decision required

Status: **design specification only; not implemented**.

The current `POST /api/v1/research/universe/scan` and `/analyze` handlers execute synchronously. Their API contract currently declares `persistent: false`. An in-flight request can be lost when the Render process restarts. This is a known reliability limitation, not a verified durable job system.

## Owner decision

Choose one:

- **Build for this release:** authorize the minimal SQLite-backed scan job described below. Implementation must be a separate PR with migration, concurrency tests, restart-recovery tests, and exact-head CI.
- **Defer for this release:** keep the synchronous API, document that an in-flight scan is lost on restart, and require the caller to start a new scan. Do not imply restart recovery.

No choice is assumed by this document.

## Minimal data model

Use the existing SQLite database and store. Do not add Redis, Celery, a paid service, or a general-purpose queue.

One row per scan in `scan_runs`:

| Field | Purpose |
|---|---|
| `scan_id` | UUID primary identifier |
| `state` | `queued`, `running`, `completed`, `failed`, or `cancelled` |
| `started_at` | UTC ISO-8601 start timestamp |
| `heartbeat_at` | UTC timestamp refreshed while work is active |
| `heartbeat_at_unix` | Numeric UTC epoch used for robust age comparisons |
| `checkpoint_json` | Validated, versioned progress and partial results |
| `resume_count` | Number of automatic restart resumes |
| `owner_request_id` | Client idempotency key, unique when supplied |
| `completed_at` | UTC completion timestamp, nullable |
| `error_code` | Stable machine-readable failure code, nullable |

The existing store schema and migration strategy must be inspected before implementation. Do not assume a `scan_runs` table already exists or alter unrelated historical tables blindly.

## State transitions

Allowed transitions:

- `queued -> running`
- `running -> completed`
- `running -> failed`
- `running -> queued` only during bounded restart recovery
- `queued -> cancelled`
- `running -> cancelled` only at a cooperative cancellation checkpoint

Terminal states (`completed`, `failed`, `cancelled`) are immutable.

## Checkpoint contract

Checkpoint JSON must be schema-versioned and validated before resume. It should contain only serializable, bounded data:

- `schema_version`
- `current_stage`
- `completed_stage_counts`
- `completed_candidate_ids`
- `next_candidate_offset`
- `partial_results` within a documented size cap
- `updated_at`

Never store credentials, request headers, raw secrets, or unbounded provider payloads. A malformed, unknown-version, oversized, or inconsistent checkpoint must fail closed rather than resume.

## Restart recovery

On startup, inspect rows in `running` state. If heartbeat age is at most 60 seconds, leave the row alone until a separate stale-worker policy is designed; do not start a duplicate worker. If heartbeat age exceeds 60 seconds:

1. If checkpoint JSON validates and `resume_count < 2`, atomically change state to `queued`, increment `resume_count`, and preserve the checkpoint.
2. Otherwise set state to `failed` with `error_code="interrupted_no_resume"`.

Recovery must use a transaction and a compare-and-set condition on the previous state/heartbeat to avoid racing a still-live worker. A single-process Render deployment is assumed only while the service remains single-instance; this design is not safe for multiple concurrent service instances without a cross-process lease/lock.

## Heartbeat and worker execution

- Refresh heartbeat at least every 10 seconds while actively processing.
- Persist checkpoints at stage boundaries and after bounded candidate batches, not after every candle.
- A worker must own one scan at a time in this MVP.
- Do not hold a SQLite write transaction during network I/O.
- On shutdown, attempt a final checkpoint and relinquish the running lease; correctness must not depend on graceful shutdown.

## Idempotency and duplicate protection

For a supplied `owner_request_id`:

1. Return the existing scan row for a repeated key; do not create duplicate work.
2. Enforce a unique constraint on the key.
3. If a different request arrives while an active scan exists, return HTTP 409 with the active scan ID.
4. Keep the existing route-level request budgets as an additional abuse-control layer; idempotency is not a replacement for rate limiting.

Requests without an idempotency key must still be protected by the one-active-scan rule.

## API surface

- `POST /api/v1/scanner/scan`: create or retrieve a scan job; return HTTP 202 and `scan_id`.
- `GET /api/v1/scanner/latest`: return the latest scan state, timestamps, stage, counts, and bounded progress summary.
- `GET /api/v1/scanner/scans/{scan_id}`: return the same progress for a specific scan.
- Do not expose full checkpoint internals publicly. Return a safe, documented progress projection.

These are proposed endpoints; they are not currently implemented by this spec.

## Required tests before acceptance

- Schema migration from an empty DB and from the current deployed DB snapshot.
- Unique idempotency key under repeated and concurrent requests.
- Two different requests cannot create two active scans.
- Legal and illegal state transitions.
- Heartbeat updates and stale heartbeat detection.
- Valid checkpoint resumes once; second interruption fails at resume limit.
- Invalid/oversized/unknown-version checkpoint fails closed.
- Recovery compare-and-set cannot requeue a scan whose heartbeat has advanced.
- Terminal states remain immutable.
- API returns state/progress without exposing secrets or full oversized checkpoint data.
- Restart integration test simulates process death between candidate batches.

## Explicit limitations

This is a single-process, single-instance SQLite design. It does not provide distributed locking, multi-instance coordination, historical replay/re-analysis, or a general queue. If Render is scaled to multiple instances, this design must be replaced or extended before relying on its single-writer assumptions.
