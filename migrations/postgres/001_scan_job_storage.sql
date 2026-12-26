-- PostgreSQL baseline schema for durable scanner jobs.
-- Applied by the versioned migration runner; do not execute manually in production.
-- JSON payloads remain TEXT initially to preserve the existing serialization contract.

CREATE TABLE IF NOT EXISTS scan_job_migrations (
    version INTEGER PRIMARY KEY,
    checksum TEXT NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS scan_jobs (
    scan_id TEXT PRIMARY KEY,
    state TEXT NOT NULL CHECK (state IN ('queued', 'running', 'completed', 'failed', 'cancelled')),
    request_key TEXT UNIQUE,
    payload_json TEXT NOT NULL,
    checkpoint_json TEXT NOT NULL,
    progress_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    heartbeat_at_unix DOUBLE PRECISION,
    started_at TEXT,
    completed_at TEXT,
    resume_count INTEGER NOT NULL DEFAULT 0 CHECK (resume_count >= 0),
    error_code TEXT,
    error_message TEXT
);

CREATE INDEX IF NOT EXISTS idx_scan_jobs_state_created
    ON scan_jobs (state, created_at);
CREATE INDEX IF NOT EXISTS idx_scan_jobs_created
    ON scan_jobs (created_at);

-- Defense in depth: even a future admission-path bug cannot commit two active jobs.
CREATE UNIQUE INDEX IF NOT EXISTS idx_scan_jobs_single_active
    ON scan_jobs ((true))
    WHERE state IN ('queued', 'running');

CREATE TABLE IF NOT EXISTS scan_job_candle_sections (
    scan_id TEXT NOT NULL REFERENCES scan_jobs(scan_id) ON DELETE CASCADE,
    symbol TEXT NOT NULL,
    interval TEXT NOT NULL,
    market_json TEXT NOT NULL,
    section_json TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (scan_id, symbol, interval)
);

-- A single durable row serializes admission across independent API instances.
-- The application must lock this row (SELECT ... FOR UPDATE) before checking
-- active jobs and inserting a new job. The row is seeded idempotently.
CREATE TABLE IF NOT EXISTS scan_job_admission_lock (
    lock_name TEXT PRIMARY KEY CHECK (lock_name = 'global'),
    touched_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

INSERT INTO scan_job_admission_lock (lock_name)
VALUES ('global')
ON CONFLICT (lock_name) DO NOTHING;
