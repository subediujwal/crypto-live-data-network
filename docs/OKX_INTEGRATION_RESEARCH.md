# OKX Public Market-Data Integration Research

Date: 2026-12-24
Status: researched; implementation pending



## 2026-12-24 — OKX as an additional public market-data source (research / not yet implemented)

Owner requested that OKX also be considered as a market-data source. Official OKX API v5 documentation was checked:

- Public market-data endpoints do not require authentication.
- REST ticker: `GET https://www.okx.com/api/v5/market/ticker?instId=BTC-USDT`; response uses top-level `code`, `msg`, and `data`. Validate `code == "0"` and non-empty `data`, not HTTP status alone.
- REST tickers: `GET /api/v5/market/tickers?instType=SPOT` for spot snapshots.
- REST candles: `GET /api/v5/market/candles?instId=BTC-USDT&bar=1H&limit=100`; rows are `[ts,o,h,l,c,vol,volCcy,volCcyQuote,confirm]`, timestamps are milliseconds, and `confirm="0"` means the candle is incomplete while `confirm="1"` means complete.
- Candle REST response order and timestamp uniqueness must be normalized/validated by the adapter before the existing analysis/chart contract consumes it; do not assume ordering without testing.
- Official docs list 1m/3m/5m/15m/30m/1H/2H/4H and UTC+8 / UTC+0 variants including 6H and 6Hutc. The project must explicitly choose UTC candle boundaries for consistent comparisons; prefer UTC-aligned bars (e.g. `6Hutc`) rather than silently mixing UTC+8 bars with UTC-based venues.
- Candles endpoint returns up to 300 rows per request; latest-candles endpoint covers up to 1,440 recent entries. Historical-candles endpoint is separate for older history.
- Official documented IP rate limit for candles: 40 requests / 2 seconds; ticker endpoint: 20 requests / 2 seconds. Project polling/cache policy should remain substantially more conservative.
- OKX spot instrument identifiers use venue-native forms such as `BTC-USDT`, not Binance's `BTCUSDT`. Keep the native identifier and normalized base/quote fields distinct.

Potential integration scope:
1. Add an isolated `OKXAdapter` using public REST only and the existing project HTTP/error conventions.
2. Add separate OKX ticker and candle routes or a venue-discriminated route only if it preserves the existing response contract and source identity.
3. Parse API-level `code`, candle confirmation flag, timestamp milliseconds, numeric OHLCV values, and native instrument IDs; preserve source timestamp, retrieval timestamp, venue and quality state.
4. Exclude incomplete candles from deterministic indicator calculations, or flag them explicitly and keep them out of closed-candle signals.
5. Add mocked contract tests for success, non-zero API code despite HTTP 200, empty/malformed data, timestamp ordering/deduplication, incomplete candle handling, timeout, HTTP errors and rate limits.
6. Add OKX to `/api/v1/data-quality`, OpenAPI/README and dashboard venue selection only after adapter tests pass. Keep OKX data separate from Binance/Coinbase/Bybit/Kraken; never silently substitute venues.

Status: RESEARCHED AGAINST OFFICIAL DOCS; NOT IMPLEMENTED; NOT CONNECTIVITY-TESTED FROM RENDER; NOT LIVE-VERIFIED. No production, Render, credential, or paid-service changes made. OKX public market data requires no API key. Official reference: https://www.okx.com/docs-v5/en/ (Market Data: Tickers, Ticker, Candlesticks, and History Candlesticks).
