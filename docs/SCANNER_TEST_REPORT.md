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
- Commit `b024367db51e1fadbfcc92c4cd3cfa74424fd413`: GitHub Actions run `51908185103` passed; backend suite reported 362 passed and frontend market-data regressions passed.
- The next implementation checkpoint adds full scan-flow, cache-key and provider-restriction tests. Those new tests require a fresh exact-head CI run before this report can call the full test set verified.

Mocked tests do not establish Binance availability or production freshness. A real provider-backed scan remains a separate release gate.
