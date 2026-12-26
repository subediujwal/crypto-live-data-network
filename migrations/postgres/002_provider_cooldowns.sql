-- Durable Binance USD-M Futures provider cooldown deadlines.
-- Keep this as a new migration: migration 001 is checksum-verified and immutable.

CREATE TABLE IF NOT EXISTS provider_cooldowns (
    provider TEXT PRIMARY KEY,
    cooldown_until_ms BIGINT NOT NULL CHECK (cooldown_until_ms > 0),
    status_code INTEGER,
    reason TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL
);
