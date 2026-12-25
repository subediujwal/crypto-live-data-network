# Frontend and analysis

## Dashboard and primary navigation

The responsive FastAPI-served dashboard uses browser-native HTML, CSS and JavaScript. The landing page offers Global Coin Search and Market Research & Signals as primary entry points. The dashboard remains idle until the user requests market data.

Current primary sections:
- Global Coin Search and individual asset research profiles.
- Top 100 market-cap overview (distinct from the retired Top 10,000 browser directory).
- Binance Spot Market Research & BUY/SELL scenarios.
- Binance USD-M Futures Research (descriptive only).
- Venue-specific charts, exchange comparisons, technical analysis and saved research views.

The redundant Top 10,000 ranked browser directory and Top Gainers/Top Losers navigation/UI are retired. The backend snapshot/cache may remain for optional future research, but the browser must not request the 100-page directory. The space is reserved for the on-demand research/signal workspace rather than a second coin list.

## Global Coin Search and asset profiles

- Global Coin Search queries the global asset catalogue on demand; it is not dependent on a preloaded Top 10,000 list.
- Search results are bounded and do not imply exhaustive coverage of every token or exchange.
- Selecting a result opens the individual `/asset/{coin_id}` profile in a separate browser tab so the search/dashboard remains available.
- Profiles load provider sections independently and preserve missing/unavailable states.
- The profile chart uses daily aggregated OHLCV data where available. It is not exchange-native trade data and must not be labelled live-verified.
- The Top 100 overview remains a separate aggregated market-cap snapshot. Current source attribution and licensing for CoinPaprika/CoinLore must be cleared before public redistribution.

## Market Research & BUY/SELL Scenarios — Binance Spot

- The research workspace is integrated in the dashboard and is user-triggered for one selected Binance Spot pair. It is not an automatic market-wide scanner and does not poll in the background.
- The API is bounded by a shared process-local limit of 6 requests per 60 seconds. Historical candle bundles use a 15-second cache; the separate recent trade is refreshed for each report.
- Directional scenarios require completed 1h, 4h and 1d Binance Spot candles, a fresh event-time-verified trade for the same symbol and venue, 3/3 trend alignment, at least 5/6 momentum checks, structural confirmation, no opposing evidence and valid risk levels.
- Binance server time is required to classify candle completion for directional scenarios. A local receipt-time fallback is labelled and ineligible for BUY/SELL.
- Missing/stale candles, stale or malformed trade observations, quote mismatch, mixed-venue fallback, insufficient sample, malformed indicators or restricted upstream access must produce HOLD/no opportunity.
- Binance HTTP 403/418/429/451 are treated as provider/access restrictions. The system fails closed and does not use Bybit to bypass them.
- Reports include reference price, entry range, trigger, invalidation, ATR-based targets, risk/reward, evidence reasons, source and freshness. Evidence scores are bounded weights, not probabilities or win rates.
- The API explicitly sets `is_trading_signal=false` and `execution_enabled=false`. It does not access accounts or place orders.

## Binance USD-M Futures Research — descriptive only

- A separate user-triggered workspace reads public Futures funding, open-interest, taker-flow, global long/short account ratio, order-book and completed-candle sections.
- This panel is not Spot data, not latest-trade verification and not a BUY/SELL signal. Derived values are descriptive market-context measurements only.
- The shared process-local request budget is 12 requests per 60 seconds. The keyed report cache is 60 seconds; cached section freshness must be recalculated at read time.
- Every section shows source URL, provider timestamp, response receipt time, age, status and error. The panel shows overall cache age and candle-finality reference.
- Binance server time is preferred for candle finality. A fresh premiumIndex exchange timestamp may be used as an explicit fallback; stale fallback timestamps are rejected. No local host clock is used to infer Futures candle completion.
- HTTP 451 and other provider restrictions must remain visible; never proxy, rotate or otherwise bypass them.
- See `docs/research/BINANCE_FUTURES_RESEARCH_PROVENANCE_AUDIT_2026-12-25.md` for endpoint and freshness detail.

## Providers, attribution and licensing

- Global asset search uses CoinLore. The Top 100 market-cap snapshot uses CoinPaprika Free with a labelled CoinLore fallback in the current implementation.
- CoinPaprika Free is personal-use only; customer-facing redistribution requires Enterprise. CoinLore API documentation advertises free access with attribution, but its Terms of Use prohibit copying/redistribution without express written consent. Neither source is marked license-cleared for the current public website use case.
- Binance Spot and USD-M Futures data are attributed and linked to Binance API Market Data Terms and CC BY-NC-SA 4.0. The current project use is non-commercial research, but public hosting/redistribution of derived feeds and signals still requires written licensing clarification before release.
- No paid plan is authorized. Obtain written permission for the exact use case or replace the provider with a source whose licence clearly permits public display. Do not claim legal clearance.
- The site is not affiliated with or endorsed by Binance. Attribution does not automatically license website source code.
- Never bypass HTTP 451 or geographic/provider restrictions.

## Scheduled research status

The dashboard includes an hourly-research presentation and reads saved JSON reports. The publisher workflow is manual `workflow_dispatch` only; it is not an active hourly schedule. The source repository is private, so anonymous raw-file delivery is not available. Do not describe the feed as running hourly or publicly available until schedule and publication path are verified.

## Accessibility and limitations

- Main exchange and coin-profile charts are canvas-based. A complete accessible OHLCV table alternative and keyboard chart exploration remain pending.
- No automatic 10,000-coin scanner is implemented; market research is one selected pair per user request.
- No browser-side automated trading, order execution, wallet or private account access exists.
- Provider errors, stale responses, partial data and unavailable sections must remain visible. Never retain an old price while labelling it current or verified.


## Homepage market dashboard — feature branch implementation

The owner-requested homepage redesign is under development on `feat/homepage-market-dashboard-20261225` (not merged/deployed). The homepage now uses a dark, mobile-first market-terminal layout. BTC and ETH cards reuse Coinbase venue-native latest-trade endpoints with a 30-second freshness limit and preserve LIVE-VERIFIED / STALE / NOT LIVE-VERIFIED / UNAVAILABLE status. Market leaders and 24-hour movers reuse the existing Top 100 aggregated market-cap response; movers are scoped to that response and known stablecoin tickers are excluded. The UI shows source and service-receipt timestamps and explicitly states that aggregated rankings are not exchange-verified trades. It does not infer total global market capitalization, hardcode prices, add polling or enable trading. Secondary resource views retain their existing styles.


## Homepage process-health and hourly-report semantics
- The homepage refreshes application process-health and configured-provider status every 30 seconds while visible, and immediately when the tab becomes visible again. These are local API checks, not exchange probes.
- The status card explicitly distinguishes process health from provider connectivity; configured_not_checked must remain visible as not checked.
- Hourly Research is on-demand and server-cache-backed. The optional archive workflow is manual dispatch only; no automatic hourly schedule is claimed. The UI shows server cache status/age and no next scheduled time.


## Indicator rendering and missing values
- The Technical Analysis view treats null, undefined, empty, boolean, non-finite, and absent nested indicator values as unavailable (`—`); it never coerces missing values to numeric zero.
- Valid numeric zero remains a real value. Missing trend, breakout, market-structure, Bollinger, momentum, support, or resistance fields do not crash the entire report.
