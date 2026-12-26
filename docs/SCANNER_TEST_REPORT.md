# Scanner Test Report

Date: 26 December 2026.

## Automated coverage
- USD-M contract metadata filters, duplicate market/ticker rejection, base/symbol identity, ticker freshness and quote-volume ranking.
- Scan limits, completed candle finality, duplicate timestamps, OHLCV integrity, missing intervals, timeframe misalignment, stale candles and insufficient history.
- BUY and SELL alignment, conflicting timeframe WAIT, weak aggregate volume WAIT, breakout conflict veto, provider UNAVAILABLE and INSUFFICIENT_DATA fallbacks.
- Full mocked scan flow, cache key scoping and no per-symbol funding/OI enrichment.
- HTTP 403/418/429/451 restrictions stop further provider requests without rotation.
- API disabled-by-default behavior, dedicated Futures provider flag, owner Basic authentication, scan schema and hard limit.
- Frontend manual-trigger behavior, coverage/failure metrics, score components, ticker freshness and source timestamps, indicator conflicts and candlestick navigation.

## Exact-head CI evidence
- Commit `05cd1733d6e9a584f76a92411711b3fb2b01ddef`, GitHub Actions run `51910905968`: **474 backend tests passed**, **53 coin-comparison regression tests passed**, frontend JavaScript syntax checks passed, and frontend market-data regressions passed.
- The immediately preceding run failed one owner-auth test because it still set the old global Spot data flag; the test now uses the dedicated Futures flag and verifies the flags are independent.

Mocked tests do not establish Binance availability or production freshness. Written data-hosting permission and a real provider-backed scan remain separate release gates.

- Added regression coverage for out-of-order candle rejection and process-local last-success timestamp; frontend now tests UNAVAILABLE counts/filter and last-success visibility.

- Frontend regression verifies Futures signal cards link to the official Binance USD-M Futures market page, never the existing Spot-oriented `/coin/{symbol}` route.
