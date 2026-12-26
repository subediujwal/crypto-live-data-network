# Scanner Test Report

Date: 26 December 2026.

## Automated coverage added
- Futures contract metadata filters for USDT PERPETUAL TRADING markets.
- Duplicate market/ticker rejection and quote-volume ranking.
- Malformed metadata and ticker freshness rejection.
- Scan limit validation (1–100).
- Completed candle validation, duplicate/malformed candle rejection and timestamp alignment.
- Three-timeframe BUY alignment, conflicting timeframe WAIT, low relative-volume WAIT.
- Provider restriction produces UNAVAILABLE and stops further upstream requests.
- Full mocked scan flow verifies only metadata, 24h ticker and three timeframe klines are requested; no per-symbol funding/OI enrichment.
- Cache is scoped to the requested scan limit.
- API response contract and hard-limit validation.

## CI evidence
- Commit `bac9234c179502bc96db79432c274820ccf6f318`: GitHub Actions run `51908374789` passed; backend suite reported 365 passed and frontend market-data regressions passed.
- Commit `71ed9c73c9023f7a360d865d606f58d2ed25cf5a`: GitHub Actions run `51908503558` passed; frontend syntax and regression checks passed. The next checkpoint adds stricter malformed-duplicate metadata tests and is awaiting exact-head CI.

Mocked tests do not establish Binance availability or production freshness. A real provider-backed scan remains a separate release gate.

- Added tests for open-candle exclusion, missing intervals, timeframe boundary mismatch, stale candles, and all four Binance restriction codes (403/418/429/451). Exact-head CI for this added set is pending.

- Added frontend assertions that the Futures panel is manual-trigger only, displays eligible/scanned/coverage/failure counts, has no invented progress percentage, and links to the existing candlestick page. Exact-head CI pending.

- Signal gate hardened to require an aggregate evidence score of at least 90, all three timeframes aligned, per-timeframe relative volume >=0.8, and no opposing breakout/EMA conflict. Regression tests cover this gate.

- Added a bearish SELL setup test and frontend assertions for component score breakdown, per-timeframe trend/momentum, conflicts and chart navigation.

- The directional score threshold was raised to 90 with a breakout-conflict veto; a SELL symmetry test and expanded UI evidence assertions were added. Exact-head CI pending.
