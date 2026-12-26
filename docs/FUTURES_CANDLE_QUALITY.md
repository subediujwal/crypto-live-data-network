# Binance USD-M Futures candle quality contract

## Purpose
The pure candle-quality gate sits between raw scanner output and future indicator calculations. It performs no I/O and never sorts, repairs, interpolates, backfills, or synthesizes market observations.

## Acceptance requirements
- Scanner section status is available.
- Finality reference is exactly binance_server_time and freshness says fresh.
- Every row has finite numeric OHLCV; positive prices, non-negative volume, and valid high/low bounds.
- Open times align to UTC interval boundaries; close time equals open time + interval length - 1 ms.
- Input order is chronological and unique, with no missing interval.
- Last candle close matches the section source timestamp.
- Receipt-clock age is no more than two intervals and no more than five seconds into the future.
- Minimum sample count is met (default 30).

Supported intervals: 15m, 1h and 4h. A short otherwise-clean series is insufficient_data. Structural, provenance, freshness or OHLCV failures are invalid. Neither may feed directional signal calculations.

## Diagnostics
Returns bar and valid-bar counts, gap/duplicate/out-of-order/invalid-row counts, latest-candle age, and machine-readable reasons. Input is not mutated.

## Scope boundary
Validation only: no EMA, RSI, MACD, ATR, relative volume, BTC-relative strength, signal, API route, scheduled job, provider enablement, live test, merge or deployment.
