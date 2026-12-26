# Scanner Test Report

Date: 26 December 2026.

Added tests cover Futures contract filters, duplicate market/ticker rejection, quote-volume ranking, malformed metadata, 1–100 limits, completed candle validation, duplicate and malformed candles, multi-timeframe BUY alignment, missing-timeframe rejection, WAIT fallback, and API schema/limit behavior.

Exact-head CI has not yet been observed. Mocked tests do not establish Binance availability or production freshness. A real provider-backed scan remains a separate release gate.
