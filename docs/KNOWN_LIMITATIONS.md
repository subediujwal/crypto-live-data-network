# Known Limitations — 26 December 2026

- Feature branch implementation is not production deployment evidence.
- Binance USD-M provider availability remains unverified until a real scan succeeds.
- HTTP 403/418/429/451 restrictions are respected; no provider rotation is used to evade them.
- Cache and cooldown are process-local and reset after Render Free sleep/restart.
- Synchronous scan; no durable background queue.
- First pass uses 15m/1h/4h candles only; funding, OI, taker-flow and BTC-relative strength enrichment are not yet included.
- No conditional entry, invalidation or target levels are generated.
- Scores are heuristic evidence rankings, not probabilities of profit.
- Production deployment remains pending explicit authorization and live verification.
