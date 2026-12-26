# Known Limitations — 26 December 2026

- Feature branch implementation is not production deployment evidence.
- Binance USD-M provider availability remains unverified until a real scan succeeds.
- **Data-licensing blocker:** Binance API Market Data Terms v1.0 (last updated 4 December 2026) state that data and derivatives are governed by CC BY-NC-SA 4.0; clause 4.3 restricts hosting datasets or derivative real-time/historical feeds, clause 4.5 requires attribution and identical licensing for redistributed derivative work, and clause 7.2 prohibits scripts designed to circumvent rate restrictions. The public hosted API is not assumed to have permission to redistribute/host these outputs. Obtain written Binance clearance before enabling public hosting. Official terms: https://bin.bnbstatic.com/static/cms/cg08ou2ak0tn7mcplvfg/file/357e770240217327e18cb0709bffb5012253c00efaa7b52eb96add4d2fdb99c9.pdf
- The scanner API is disabled by default using separate `BINANCE_FUTURES_DATA_ACCESS_ENABLED=false` and `BINANCE_FUTURES_SCANNER_ENABLED=false` flags. Enabling requires `BINANCE_FUTURES_SCANNER_ENABLED=true`, a strong `APP_ACCESS_PASSWORD` (minimum 16 characters), and owner Basic authentication. These controls reduce exposure but do not replace written data-hosting permission.
- HTTP 403/418/429/451 restrictions are respected; no provider rotation is used to evade them.
- Cache and cooldown are process-local and reset after Render Free sleep/restart.
- Synchronous scan; no durable background queue.
- First pass uses 15m/1h/4h candles only; funding, OI, taker-flow and BTC-relative-strength enrichment are not yet included.
- No conditional entry, invalidation or target levels are generated.
- Scores are heuristic evidence rankings, not probabilities of profit.
- Production deployment remains pending explicit authorization and live verification.

- The displayed last-successful-scan timestamp is process-local and resets when the Render Free process sleeps or restarts; it is not durable historical state.

- Scanner cards open the official Binance USD-M Futures market page for chart navigation. The existing internal `/coin/{symbol}` detail route is Spot-oriented and is deliberately not used; an internal Futures candlestick detail view remains future work.
