# Scanner Test Report

Date: 26 December 2026.

## Automated coverage
- USD-M contract metadata filters, duplicate market/ticker rejection, base/symbol identity, ticker freshness and quote-volume ranking.
- Scan limits, completed candle finality, duplicate and out-of-order timestamps, OHLCV integrity, missing intervals, timeframe misalignment, stale candles and insufficient history.
- BUY and SELL alignment, conflicting timeframe WAIT, weak aggregate volume WAIT, breakout conflict veto, provider UNAVAILABLE and INSUFFICIENT_DATA fallbacks.
- Full mocked scan flow, cache key scoping, last-success timestamp and no per-symbol funding/OI enrichment.
- HTTP 403/418/429/451 restrictions stop further provider requests without rotation.
- API disabled-by-default behavior, dedicated Futures provider flag, owner Basic authentication, scan schema and hard limit.
- Frontend manual-trigger behavior, coverage/failure/unavailable metrics, score components, ticker freshness and source timestamps, indicator conflicts and official Binance Futures chart navigation (not the Spot detail route).

## Exact-head CI evidence
- Commit `6e9af559bf1ce30dff34861f230a68ba442d4af4`: push run `51911696650` and PR run `51911690972` passed.
- **474 backend tests passed**, **53 coin-comparison regression tests passed**, frontend JavaScript syntax checks passed, and frontend market-data regressions passed.

Mocked tests do not establish Binance availability or production freshness. Written clarification for the hosted private REST-data processing arrangement and a real provider-backed scan remain separate release gates.
