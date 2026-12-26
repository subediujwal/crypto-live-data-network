# Private USD-M Futures scan job API

## Status

The private USD-M Futures scan-job API and dashboard panel are integrated on `main`. The endpoint remains disabled by default. A one-click continuous repeat loop is implemented on feature branch `feat/usdm-futures-continuous-scan-20261226`, stacked on the SQLite recovery PR #235 branch; it is not merged or deployed. No production provider flags or Render settings were changed.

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

## Research-only historical backtest route

`POST /api/v1/scanner/scans/{scan_id}/backtest/{symbol}`

This route is available only in private owner mode while both Futures scan/data-use gates remain enabled. It accepts only a completed `binance_usdm_futures` scan and uses the selected symbol's stored candles plus the benchmark symbol's stored candles from that same report. It does not fetch additional market data.

Bounded query assumptions:
- `initial_equity`: default 10,000; greater than zero and at most 1,000,000,000.
- `fee_bps_per_side`: default 6; range 0–1,000.
- `slippage_bps_per_side`: default 5; range 0–1,000.
- `risk_per_trade`: default 0.01; greater than zero and at most 0.05.
- `max_leverage`: default 1; range 1–2.
- `folds`: default 3; range 2–5.

The API returns the canonical point-in-time multi-timeframe backtest report. The dashboard exposes a manual backtest control on eligible candidate cards and displays out-of-sample trade count, net return, win rate, profit factor and maximum drawdown. No backtest runs automatically.

Important interpretation limits:
- The route currently supplies no funding events; funding costs are not included and completeness is not verified.
- Liquidation/maintenance-margin behavior and market impact are not fully modelled.
- The result is research-only, `live_verified=false`, `trading_enabled=false`, and `orders_created=false`. The engine does not permit performance claims.
- CI verifies offline routing and calculations only. It does not grant Binance data-use rights or establish live production readiness.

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


## Browser request security and CORS contract

- The Futures scan POST requires `X-Requested-With: XMLHttpRequest`; a simple cross-site HTML form cannot supply this non-simple header.
- If an `Origin` header is present, it must match the explicit dashboard/localhost CORS allowlist. Requests carrying `Sec-Fetch-Site: cross-site` are rejected.
- CORS allows POST only for the configured origins, includes `X-Requested-With` in preflight headers, and keeps `allow_credentials=False`. Authorization is an explicitly allowed request header, not cookie credential mode.
- The dashboard's POST helper supplies the required owner-action header. External callers must do the same and must originate from an allowed browser origin when sending `Origin`.


## Failed-login rate limiting

Private-mode Basic authentication allows five failed attempts per client IP in a rolling 60-second window. Further failed attempts receive HTTP 429 with `Retry-After`; valid credentials remain usable and clear the failed-attempt bucket. The limiter is process-local and resets on service restart/redeploy, so it is a mitigation rather than a durable distributed rate limiter.


## Persisted provider cooldown

The Binance USD-M Futures adapter persists HTTP 403/418/429/451 and 5xx cooldown deadlines in the scan-job SQLite database. A new adapter instance reloads the active deadline before any outbound request; if the cooldown store cannot be read or written, provider access fails closed. Cooldown timestamps are absolute UTC epoch milliseconds, not process-local monotonic timestamps.

**Render Free limitation:** this state is only as durable as the local SQLite file. On a free service with ephemeral storage, a spin-down/redeploy or filesystem reset can still remove the database and its cooldown record. This change does not claim cross-redeploy durability and does not add paid storage.


## Worker recovery behavior

The local worker now catches transient SQLite/store failures during stale-job recovery, job claiming and heartbeat updates. Recovery/claim errors use bounded exponential backoff and are logged; the worker thread remains alive and retries. Persistent database corruption still requires operator recovery and is tracked separately.


## Request-weight budget defaults

When the request omits `request_weight_budget`, the API derives a bounded budget as `42 + 6 × max_pairs`. This yields 48 units for one pair, 342 for 50 pairs and 642 for 100 pairs. An explicitly supplied lower budget is preserved and may produce a partial scan; the API does not silently raise it.

## Production storage warning

The scanner stores durable job metadata and checkpoints in the configured storage backend. Render Free local filesystem storage is ephemeral and may be lost on restart, spin-down or redeploy. For production job history and restart recovery, configure and validate a durable PostgreSQL backend. A passing application test suite does not prove production database configuration or recovery.


## Continuous scan loop — feature branch only

The Futures dashboard's Start button enables a browser-session loop. The loop is never started on page load. It reads `GET /api/v1/scanner/futures/cooldown` before queueing and after each completed job. The endpoint reads the persisted `binance_futures` cooldown record only; it performs no exchange request and is available only in private mode with both Futures flags enabled. When a cooldown is active, the UI waits its remaining duration plus 60 seconds. When no cooldown is active after a completed scan, it waits 60 seconds before the next job. The Stop button prevents future jobs but does not cancel a job already running. The loop stops if the job fails, polling times out, storage/cooldown cannot be verified, or provider gates are disabled.

The feature branch also fixes the same-origin Origin check for the existing scanner POST CSRF guard. It still requires `X-Requested-With: XMLHttpRequest`, rejects unlisted cross-origin origins and rejects `Sec-Fetch-Site: cross-site`.


## Browser-session and persistence limitations

The continuous repeat loop runs in the browser tab that the owner starts. Keep that tab open; reloading or closing it ends the loop. It is not a background scheduler and does not continue after the browser session ends. Render Free local SQLite is ephemeral: restart, spin-down or redeploy can lose scan history and saved provider cooldown state. The UI displays this limitation; a durable free storage option must be verified before relying on cooldown persistence across restarts.
