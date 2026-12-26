# Private USD-M Futures scan job API

## Status

Draft API/job integration only. The endpoint is disabled by default. No deployment or Render environment changes are included.

## Mandatory gates

The route requires all of:
- `APP_ACCESS_MODE=private` (the existing HTTP Basic owner-auth middleware protects requests).
- `BINANCE_USDM_FUTURES_SCAN_ENABLED=true`.
- `BINANCE_USDM_FUTURES_DATA_USE_CLEARED=true`.

Both Futures-specific flags default to false. The data-use flag is an explicit owner-controlled release gate and must not be enabled until written Binance clearance covers the intended private hosting, display and AI-processing use. Unit tests do not grant or imply provider permission.

## On-demand route

`POST /api/v1/scanner/futures/scan`

Query parameters:
- `max_pairs`: default 50, range 1–100.
- `candle_limit`: default 100, range 35–100. One extra candle is requested for finality checks.
- `request_weight_budget`: default 342, range 44–1000. The default covers 42 discovery weight plus 50 symbols × 3 intervals × 2 weight.
- `benchmark_symbol`: default `BTCUSDT`; must be a USDT perpetual symbol.

The request accepts an optional `Idempotency-Key`. It queues a job and returns HTTP 202 with a status URL. It does not perform the scan in the request thread.

Existing private job endpoints are reused. Futures job status and result access is also hidden when either Futures-specific gate is disabled or revoked:
- `GET /api/v1/scanner/scans/{scan_id}`
- `GET /api/v1/scanner/scans/{scan_id}/result`
- `GET /api/v1/scanner/latest`

The result includes the raw Futures candle scan and derived quality-gated signals. Job status summaries expose BUY, SELL, WAIT and unavailable counts.

## Operational controls

- The Futures job uses the existing single-process/single-instance SQLite worker and shares its one-active-job rule with Spot scanner jobs.
- Spot and Futures job-start endpoints share a process-local limit of two starts per five minutes.
- Responses are no-store. The route is hidden with 404 in public mode and returns 503 when either feature/data-use gate is off.
- No periodic scheduler, background refresh, alternate-provider fallback, Spot fallback, account endpoint, order placement or leverage is introduced.
- The worker rechecks environment gates before provider access. Scanner checkpoints preserve request weight and prevent automatic retries after a persisted provider block.
- The existing SQLite store is not a distributed queue. Render Free restarts and ephemeral storage remain operational limitations.

## Verification boundary

CI tests exercise routing, gates, payload bounds, job dispatch and offline scanner logic. They do not verify live Binance access, data-use permission, production behavior or profitability. Keep this route disabled until written clearance and explicit production approval.


## Result expiry and stale-data handling

- Signal construction validates every candle section against the current UTC time, not merely the candle section's stored receipt time.
- Each symbol result includes `valid_until_ms`, the earliest expiry across its required 15m, 1h and 4h candle windows (latest close plus two intervals).
- Completed Futures results are re-evaluated on every result/status/latest read. Expired rows are downgraded to `WAIT` / `unavailable`, eligibility is cleared, and expired raw candle sections are labelled `stale`.
- Legacy completed Futures results without an explicit expiry are fail-closed as unavailable rather than retaining old BUY/SELL labels.
- Resumed jobs may reuse checkpointed candles for computation, but the signal pipeline revalidates them against current time. A stale checkpoint cannot remain an eligible BUY/SELL result.
- Read-time expiry is computed on a copy; it does not rewrite historical database records. The returned response carries the freshness check time and expired-symbol list.


## Checkpoint storage and retention

- Futures candle sections are persisted as one SQLite row per scan, symbol and interval. Checkpoint JSON retains only scanner metadata and the small request-weight/progress state.
- Requeued jobs rehydrate their in-memory `results_by_symbol` map from those normalized rows before the scanner resumes.
- Completed Futures reports also store raw candle sections separately and reassemble them on result reads, keeping the JSON envelope below the checkpoint-size limit.
- Scanner callbacks send only the changed symbol/interval section; weight reservations update only small metadata. Identical candle sections are not re-serialized or rewritten on every checkpoint callback.
- At most 25 terminal scan-job records are retained; active jobs are never pruned.
- Schema v1 databases are migrated to v2 by adding the normalized candle-section table. Existing completed v1 reports remain readable in their original format.



## Failed-login rate limiting

Private-mode Basic authentication allows five failed attempts per client IP in a rolling 60-second window. Further failed attempts receive HTTP 429 with `Retry-After`; valid credentials remain usable and clear the failed-attempt bucket. The limiter is process-local and resets on service restart/redeploy, so it is a mitigation rather than a durable distributed rate limiter.


## Worker recovery behavior

The local worker now catches transient SQLite/store failures during stale-job recovery, job claiming and heartbeat updates. Recovery/claim errors use bounded exponential backoff and are logged; the worker thread remains alive and retries. Persistent database corruption still requires operator recovery and is tracked separately.


## Corrupt scan-job database recovery

At startup, a SQLite `DatabaseError` causes the scan-job database and any WAL/SHM sidecars to be moved to a timestamped `.corrupt-...` quarantine filename. A fresh empty database is created so the web application can boot, but scan-job operations and Binance research remain disabled with HTTP 503 until owner review. The quarantined file is preserved; no automatic attempt is made to repair or discard its contents.


## Request-weight budget

When omitted, the requested USD-M Futures scan budget is derived as 42 + 6 × max_pairs (bounded to the API maximum): 48 units for one pair, 342 for 50 pairs and 642 for 100 pairs. An explicit lower budget remains valid and may result in a partial scan; it is not silently raised.
