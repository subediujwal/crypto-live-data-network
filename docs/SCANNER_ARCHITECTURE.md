# Binance USD-M Futures Scanner Architecture

1. Read Binance USD-M server time and validate clock skew.
2. Read `/fapi/v1/exchangeInfo`; retain only TRADING/PERPETUAL/USDT markets.
3. Read `/fapi/v1/ticker/24hr`; rank valid markets by 24h quote volume.
4. Select at most 100 symbols (default 50).
5. Fetch 200 completed klines for 15m, 1h and 4h with bounded concurrency.
6. Validate timestamp alignment, finality, OHLCV integrity, duplicate/gap detection, minimum history and freshness.
7. Reuse repository indicator functions for EMA, RSI, MACD, ATR, breakout/structure and relative volume.
8. BUY/SELL requires all three timeframes to agree, evidence score >=90 and relative volume >=0.8 on each interval, with no opposing breakout/EMA conflict. Otherwise WAIT or INSUFFICIENT_DATA.

## Controls
- Three concurrent kline requests maximum.
- 90-second scan work budget.
- Shared API budget: two scan requests per five-minute window.
- 60-second process-local cache.
- Existing Futures adapter timeout and cooldown; no provider rotation.
- No per-symbol funding/OI enrichment in the first pass.
- Synchronous process-local execution only; no durable queue or persistent cache is claimed.

Scores are heuristic evidence rankings, not win probabilities. No entries, stops or targets are produced in this first pass.
