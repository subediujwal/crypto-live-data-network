# Scanner Test Report

Date: 26 December 2026.

## Automated coverage
- USD-M contract metadata filters, duplicate market/ticker rejection, base/symbol identity, ticker freshness and quote-volume ranking.
- Scan limits, completed candle finality, duplicate timestamps, OHLCV integrity, missing intervals, timeframe misalignment, stale candles and insufficient history.
- BUY and SELL alignment, conflicting timeframe WAIT, weak aggregate volume WAIT, breakout conflict veto, provider UNAVAILABLE and INSUFFICIENT_DATA fallbacks.
- Full mocked scan flow, cache key scoping and no per-symbol funding/OI enrichment.
- HTTP 403/418/429/451 restrictions stop further provider requests without rotation.
- API default-disabled behavior, owner Basic authentication, scan schema and hard limit.
- Frontend manual-trigger behavior, coverage/failure metrics, score components, ticker freshness, indicator conflicts and candlestick navigation.

## CI evidence
Previous pre-rebase commit `77480f4e10d4c919b9c5b3c13cd28a65ee8253b9` passed GitHub Actions run `51909909882` with 377 backend tests and frontend regression checks. This branch has now been reconciled with the newer main branch at `4bd07062b2f47351587eac12f6add259e9067eb0`; exact-head CI on the rebased implementation is required before release readiness can be claimed.

Mocked tests do not establish Binance availability or production freshness. Written data-hosting permission and a real provider-backed scan remain separate release gates.
