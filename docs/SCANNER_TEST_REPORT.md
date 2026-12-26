# Scanner Test Report

Date: 26 December 2026.

## Automated coverage
- USD-M contract metadata filters, duplicate market/ticker rejection, base/symbol identity, ticker freshness and quote-volume ranking.
- Scan limits, completed candle finality, duplicate timestamps, OHLCV integrity, missing intervals, timeframe misalignment, stale candles and insufficient history.
- BUY and SELL alignment, conflict and low-volume WAIT, provider UNAVAILABLE, and INSUFFICIENT_DATA fallbacks.
- Full mocked scan flow, cache key scoping and no per-symbol funding/OI enrichment.
- HTTP 403/418/429/451 restrictions stop further provider requests without rotation.
- API default-disabled behavior, owner Basic authentication, scan schema and hard limit.
- Frontend manual-trigger behavior, coverage/failure metrics, score components, ticker freshness, indicator conflicts and candlestick navigation.

## CI evidence
- Commit `3b2d660cd7d6d31ef154e81ac73c4c51efe1c619`: GitHub Actions run `51909400995` passed; backend suite reported 375 passed, frontend syntax check and market-data regression step passed.
- Later commits add owner-authenticated/default-disabled route behavior and additional frontend assertions; exact-head CI remains pending until the latest branch commit completes.

Mocked tests do not establish Binance availability or production freshness. A real provider-backed scan and written data-hosting permission remain separate release gates.
