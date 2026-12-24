# Frontend and analysis map

## Main dashboard and asset discovery

- Global Coin Search queries the CoinLore global asset catalogue on demand and returns a bounded set of matches (up to 20 per query). It does not depend on a preloaded Top 10,000 market-cap directory.
- Selecting a search result opens the individual `/asset/{coin_id}` research profile in a separate browser tab so the search/dashboard remains available.
- Individual profiles show provider sections independently, preserve missing/unavailable states, and include a daily aggregated OHLCV candlestick chart. The profile chart is not exchange-native trade data and is not live-verified.
- The Top 10,000 ranked browser directory and its dependent Top Gainers/Top Losers views have been removed. The server-side snapshot endpoint/cache remains optional but the browser no longer requests the 100-page list.
- The Top 100 market-cap table uses CoinPaprika aggregated rankings with a labelled CoinLore fallback, and shows source attribution plus provider/service timestamps. Aggregated rankings are not executable liquidity or exchange-specific trades. CoinPaprika Free customer-facing redistribution permission remains unresolved; do not deploy this path publicly until written permission is obtained or the primary source is migrated to a provider whose terms clearly permit the intended display.

## Market Research & Signals — Binance Spot

- The workspace is user-triggered for one selected Binance Spot pair; it is not an automatic 10,000-coin scanner and does not poll in the background.
- The public endpoint is bounded by a shared process-local limit of 6 requests per 60 seconds.
- Directional scenarios require completed 1h, 4h and 1d Binance Spot candles, a fresh event-time-verified trade for the same pair, 3/3 trend votes, at least 5/6 momentum votes, structural support and no opposing evidence.
- Candle finality requires Binance server time. If the exchange server-time endpoint is unavailable, the local receipt-time fallback is labelled and ineligible for BUY/SELL.
- The report returns conditional BUY, SELL or HOLD/no-opportunity. Missing, stale, mixed-venue, incompatible-quote or insufficient evidence produces HOLD rather than an invented direction.
- Reports include reference price, entry range, trigger, invalidation, ATR-based targets, risk/reward, evidence weight (not a probability), per-timeframe source/venue/timestamp and candle-age provenance.
- The API explicitly sets `is_trading_signal=false` and `execution_enabled=false`. It does not access accounts or place orders. See [signal eligibility and HOLD audit](research/MARKET_SIGNAL_ELIGIBILITY_AUDIT_2026-12-25.md) for the complete gate and rejection contract.

## Binance USD-M Futures Research — descriptive only

- A separate user-triggered workspace reads nine public USD-M Futures data sections: server time, mark/funding, funding history, open interest, open-interest history, taker flow, global long/short account ratio, order book and completed candles.
- It is not Binance Spot data, not latest-trade verification and not a BUY/SELL signal. Derived values are descriptive market-context measurements only.
- The endpoint has a shared process-local limit of 12 requests per 60 seconds and a 60-second keyed cache. Cache hits recompute section freshness so data can become stale while cached.
- Every section shows source URL, source timestamp, response receipt time, age, status and error. The panel also shows overall cache age and candle finality reference.
- Binance server time is preferred for candle finality; a fresh premiumIndex exchange timestamp is an explicitly labelled fallback. Stale fallback time is rejected; no local host clock is used to infer Futures candle completion.
- HTTP 451 is preserved and stops further adapter requests for the process lifetime. The application does not bypass regional/provider restrictions.
- The detailed endpoint/field/freshness audit is in [Binance Futures research provenance audit](research/BINANCE_FUTURES_RESEARCH_PROVENANCE_AUDIT_2026-12-25.md).

## Data providers, attribution and licensing

- CoinLore provides the global asset catalogue and a fallback for Top 100 aggregated rankings, with visible attribution. CoinPaprika remains the Top 100 primary source in this branch; its public redistribution scope is a P0 release gate.
- Binance Spot and USD-M Futures public data are attributed in the UI and linked to Binance API Market Data Terms and CC BY-NC-SA 4.0. The current project use is non-commercial research. Commercial/monetized use or compensated third-party signal distribution requires written provider licensing clarification/permission.
- The site is not affiliated with or endorsed by Binance. Attribution applies to the market data and derivative research, not automatically to website source code.
- Do not proxy, rotate, or otherwise bypass HTTP 451 or geographic/provider restrictions.

## Scheduled research status

The dashboard can display persisted hourly research reports, but the publisher workflow is manual `workflow_dispatch` only. It is not an active hourly schedule. Do not describe a feed as running hourly or publicly available until schedule and publication path are verified.

## Accessibility and remaining limitations

- Main exchange and coin-profile charts are canvas-based. A complete accessible OHLCV table alternative and keyboard chart exploration remain pending.
- Global search returns bounded matches per query; do not claim that every token on every exchange is indexed.
- No browser-side automated trading, order execution, wallet or private account access exists.
- Provider errors, stale responses, partial data and unavailable sections must remain visible. Never retain an old price while labelling it current or verified.
