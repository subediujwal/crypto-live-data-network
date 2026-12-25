# Research Summary Provider-Restriction Fallback Audit — 2026-12-26

## Finding
The single-timeframe AI research summary used Bybit Spot candles after a Binance `ExchangeDataError`. The handler already stopped fallback for 403, 429 and 451, but allowed HTTP 418 to proceed to Bybit as an alternate venue. That created a path that attempted another provider after Binance explicitly IP-banned the service.

## Change
- Restricted statuses are now `(403, 418, 429, 451)`.
- The handler returns the original source-specific HTTP status and details, forwards Retry-After when available, and sets `fallback_attempted: false`.
- No Bybit candle call is made for these statuses even when `BYBIT_DATA_ACCESS_ENABLED` is temporarily true. Other transient failures retain separately gated Bybit fallback and same-venue candle/trade provenance checks.
- Added parameterized test for all four statuses, using an adapter that records any Bybit call. It asserts exact status, Binance source, no fallback and retry header.

## Verification status
- Latest PR #121 head: `5bda01c2088e505dd4c22d264a8a408b6e50de3a`.
- Push run `51840832783`, job `160270967759`: completed failure before job steps; `steps=null`, no logs.
- PR run `51840835530`, job `160270977283`: completed failure before job steps; `steps=null`, no logs.
- Therefore no test command executed. The source and test changes are committed but NOT VERIFIED by runtime.

## Release
PR #121 remains draft. Binance and Bybit remain disabled by default pending written provider permission. Production main and Render are unchanged.
