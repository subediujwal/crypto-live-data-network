# Known Limitations — 26 December 2026

- Feature branch implementation is not production deployment evidence.
- Binance USD-M provider availability remains unverified until a real scan succeeds.
- **Data-licensing blocker:** Binance API Market Data Terms v1.0 (last updated 4 December 2026) state that data and derivatives are governed by CC BY-NC-SA 4.0; clause 4.3 restricts hosting datasets or derivative real-time/historical feeds, clause 4.5 requires attribution and identical licensing for redistributed derivative work, and clause 7.2 prohibits scripts designed to circumvent rate restrictions. The public hosted API is not assumed to have permission to redistribute/host these outputs. Obtain written Binance clearance before enabling public hosting. Official terms: https://bin.bnbstatic.com/static/cms/cg08ou2ak0tn7mcplvfg/file/357e770240217327e18cb0709bffb5012253c00efaa7b52eb96add4d2fdb99c9.pdf
- The scanner API is disabled by default using separate `BINANCE_FUTURES_DATA_ACCESS_ENABLED=false` and `BINANCE_FUTURES_SCANNER_ENABLED=false` flags. Enabling requires `BINANCE_FUTURES_SCANNER_ENABLED=true`, a strong `APP_ACCESS_PASSWORD` (minimum 16 characters), and owner Basic authentication. These controls reduce exposure but do not replace written data-hosting permission.
- HTTP 403/418/429/451 restrictions are respected; no provider rotation is used to evade them.
- Cache and cooldown are process-local and reset after Render Free sleep/restart.
- Synchronous scan; no durable background queue.
- First pass uses 15m/1h/4h candles. BTC-relative strength is now calculated from the same completed candle windows when BTCUSDT is present; funding, OI and taker-flow enrichment remain deferred.
- No conditional entry, invalidation or target levels are generated.
- Scores are heuristic evidence rankings, not probabilities of profit.
- Production deployment remains pending explicit authorization and live verification.

- The displayed last-successful-scan timestamp is process-local and resets when the Render Free process sleeps or restarts; it is not durable historical state.

- A dedicated internal `/futures/{symbol}` detail page now exists with 15m/1h/4h completed-candle charts and OHLCV table. Its API remains disabled behind the same written data-hosting permission gate and owner authentication; no live chart data has been verified.


### REST API vs historical archive scope
Binance's official Vision FAQ distinguishes historical `data.binance.vision` archives from live public REST/WebSocket market data and states that public API data is governed by the separate API Market Data Terms. Do not assume the Vision archive FAQ's personal-trading or processor provisions automatically apply to REST API use. The current scanner is owner-authenticated and disabled by default, but whether this Render-hosted private endpoint qualifies as permitted personal processing under the API terms is not resolved here. Obtain written clarification before enabling it. FAQ: https://github.com/binance/binance-public-data/blob/master/FAQ.md
