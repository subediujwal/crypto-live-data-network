# USD-M Futures scanner checkpoint and recovery contract

## Scope

`BinanceFuturesCandleScanner.scan` accepts an optional version-1 checkpoint and a callback compatible with `ScanJobWorker`. It remains a synchronous, sequential scanner; the callback makes its progress resumable when the surrounding single-process job worker is interrupted.

## Persisted state

The scanner checkpoints:
- Discovery metadata and the originally ranked eligible universe.
- Every reserved request-weight unit **before** the outbound HTTP request.
- Each completed symbol/timeframe result immediately after it is received.
- The shared request-weight total, progress stage and provider circuit-breaker state.
- The final report, so a completed job can be read after a worker restart without another provider request.

On resume, the scanner refreshes Binance server time before requesting more candles, reuses the original ranked universe, and rechecks selected ticker timestamps against the fresh server time. It also advances an in-process server-time estimate using a monotonic clock and rechecks ticker age before each symbol during a long sequential scan. If the ticker snapshot is stale, it preserves prior completed intervals but does not request new candles for that market. Completed checkpoints store one final-report copy rather than duplicating raw candles in both progress and result state.

## Provider and budget safety

- A 403, 418, 429, 451 or 5xx provider response is persisted as a terminal circuit-breaker state for that job. A recovered job does not probe Binance again.
- A persisted request-weight exhaustion is terminal for that job; restart does not spend another server-time request or reset the budget.
- Completed intervals are skipped on resume.
- Missing intervals are explicitly represented as provider-halted, budget-exhausted, ticker-unavailable or interrupted, never silently treated as scanned.
- The callback is invoked after reserving request weight but before network I/O. If checkpoint persistence fails, the outbound request is not sent.

## Limits

The existing SQLite job store is single-process/single-instance. Render Free storage and process restarts do not provide a cross-instance durable queue guarantee. Checkpoint size is bounded by the job store; the route integration must keep candle count and symbol caps within that storage limit. This work does not add a route, scheduler, dashboard or deployment.

## Release gates

The scanner is not live-verified by unit tests. Provider access remains disabled until explicit owner-only configuration and written Binance data-hosting/processing clearance are resolved. It never rotates providers or falls back to Spot.
