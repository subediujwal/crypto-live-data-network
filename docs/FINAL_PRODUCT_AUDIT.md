# Final Product Audit — 26 December 2026

## Scope and evidence
Repository: `subediujwal/crypto-live-data-network`.
Audited base: `main` at `4bd07062b2f47351587eac12f6add259e9067eb0`.
Render latest deployment inspected: `f9eb57f43e5d62c8aa366a3bb8bc91fb812983d1`.
Production API reads were unavailable to the inspection connector; this is not proof the site is down.

## Confirmed defects and impact
- No whole-market USD-M Futures signal route existed on audited main; only one-symbol research existed. User impact: no ranked market-wide Futures signal feed. A feature-branch scanner route and homepage panel are now implemented.
- Existing homepage research was Spot-centric. The Futures panel is explicitly labelled USD-M Futures and does not substitute Spot data.
- The one-symbol Futures adapter fetches funding, OI, taker flow, long/short ratio, depth and candles. Calling it for every market would be unnecessarily expensive. The new scanner uses exchange metadata, 24h ticker and klines only.
- Render Free and process-local caches mean cache/cooldown state is lost on sleep/restart. No durable background job can be claimed.
- Render deployment commit `f9eb57f...` lagged audited main `802f50e...`; production is not proof of feature-branch behavior.
- GitHub API reports repository visibility `private=false`. No visibility change was made.
- **Confirmed data-hosting restriction:** Binance API Market Data Terms v1.0, updated 4 December 2026, apply to public datasets and derived indicators. Clause 4.3 restricts hosting datasets or derivative real-time/historical feeds; clause 4.5 requires attribution and CC BY-NC-SA 4.0 for redistributed derivative works; clause 7.2 forbids rate-limit circumvention. The current public hosted API cannot be enabled on an assumption of permission. Written Binance clearance is required before enabling hosted scanner output. Terms: https://bin.bnbstatic.com/static/cms/cg08ou2ak0tn7mcplvfg/file/357e770240217327e18cb0709bffb5012253c00efaa7b52eb96add4d2fdb99c9.pdf

## Current main-branch scanner distinction
The current main branch also contains a Binance Spot universe discovery, liquidity shortlist and durable scan-job workflow. Source inspection of `app/analysis/universe_scanner.py` confirms the universe is explicitly Spot; it does not satisfy the USD-M Futures requirement and is preserved unchanged. The Futures scanner is a separate, clearly labelled market type.

## Reusable work
- `app/exchanges/binance_futures_research.py`: public USD-M adapter, timestamp handling and provider cooldown.
- `app/analysis/indicators.py`: deterministic EMA, RSI, MACD, ATR, volume and structure calculations.
- `app/request_budget.py`: shared process-local request budget.
- Existing Futures adapter and indicator tests.

## Release controls
- `BINANCE_FUTURES_DATA_ACCESS_ENABLED` and `BINANCE_FUTURES_SCANNER_ENABLED` both default to false; the dedicated Futures provider gate does not enable Spot data access.
- If enabled, the route requires owner Basic authentication using a strong `APP_ACCESS_PASSWORD` (minimum 16 characters) and optional `APP_ACCESS_USERNAME`.
- These controls do not substitute for written Binance permission to host/redistribute derivative data.
- No environment variables or secrets were changed.

## Release decision
Not production-ready until exact-head CI passes, Binance written data-hosting permission is resolved, a real provider-backed scan succeeds, and deployment is explicitly authorized and verified.


### REST API vs historical archive scope
Binance's official Vision FAQ distinguishes historical `data.binance.vision` archives from live public REST/WebSocket market data and states that public API data is governed by the separate API Market Data Terms. Do not assume the Vision archive FAQ's personal-trading or processor provisions automatically apply to REST API use. The current scanner is owner-authenticated and disabled by default, but whether this Render-hosted private endpoint qualifies as permitted personal processing under the API terms is not resolved here. Obtain written clarification before enabling it. FAQ: https://github.com/binance/binance-public-data/blob/master/FAQ.md

- Futures card chart navigation points to Binance's official USD-M Futures market page; the existing internal `/coin/{symbol}` detail view is Spot-oriented. A native internal Futures candlestick view remains future work.
