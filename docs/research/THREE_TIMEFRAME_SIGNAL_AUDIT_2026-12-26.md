# Three-Timeframe Signal Contract Audit — 2026-12-26


## 2026-12-26 — Trading signal timeframes aligned to 1h / 4h / 6h

- The user's established trading-analysis timeframe contract is 1h, 4h and 6h only. The public conditional signal had been using 1h/4h/1d; this mismatch is corrected in the feature branch.
- `app/analysis/market_signal.py` now requires TIMEFRAMES=(1h,4h,6h), validates 6h source-age tolerance using 21,600,000 ms, and uses 4h+6h structure votes. 4h remains the ATR/pivot and completed-candle activation reference; the report is still conditional research (not an execution instruction).
- `app/main.py` now requests 1h,4h,6h in `/api/v1/analysis/multi-timeframe/{symbol}` with the corresponding interval length map. The single-timeframe summary API still supports arbitrary fixed-duration intervals separately; the private five-timeframe analyst report remains a distinct broader research artifact and should not be used to make trading decisions against the user's 1h/4h/6h-only preference.
- Binance official Spot Kline documentation lists 6h as a supported interval: https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md. Bybit V5 Kline docs list interval 360 (six hours): https://bybit-exchange.github.io/docs/v5/market/kline. The existing Bybit adapter already maps 6h to 360 / 21,600 seconds.
- Tests updated: `tests/test_market_signal.py`, `tests/test_market_signal_api.py`; API fixtures now use 21,600,000 ms / 21,600 seconds, and a new regression confirms a daily candle cannot substitute for missing 6h evidence.
- Latest PR #121 head at this checkpoint: `dc01e4a0a5b8ff18b1459d39055be6cae56d6bd0`. Push run `51839798193` / job `160267687396` and PR run `51839801255` / job `160267696688` both failed before job steps with `steps=null` and no logs. No automated tests ran; exact-head verification remains BLOCKED / NOT VERIFIED.
- The Binance provider policy gate remains default-off, Bybit/Coinbase are not cleared, no exchange endpoint was called, and production remains unchanged. 6h interval support documentation establishes API capability only, not current source availability, permission or live data freshness.
