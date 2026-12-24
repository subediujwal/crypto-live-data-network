# Frontend and analysis

## Dashboard

The responsive FastAPI-served dashboard uses browser-native HTML, CSS and JavaScript. The landing page is deliberately idle and offers Global Coin Search and Market Research & Signals as the primary entry points.

Current browser sections include:
- Global Coin Search backed by the CoinLore global asset catalogue/search API. Selecting a result opens its individual research profile in a separate tab.
- Top 100 market-cap overview, kept distinct from the retired Top 10,000 browser directory.
- On-demand Binance Spot Market Research & Signals with conditional BUY/SELL/HOLD scenarios. Directional scenarios require completed 1h/4h/1d Spot candles checked against Binance server time and a fresh same-pair trade. If the server-time reference or any required evidence is unavailable, the UI receives HOLD/no opportunity.
- A separate on-demand Binance USD-M Futures research workspace for descriptive derivatives metrics; it is not a Spot signal and does not use account or order endpoints.
- Venue-specific charts, exchange comparisons, technical-analysis and saved hourly research views.

The legacy Top 10,000 snapshot API/cache remains available in the backend for optional research use, but the browser no longer requests it. Top Gainers/Top Losers navigation and UI are retired. Do not reintroduce the heavy directory without a demonstrated need.

## Asset directory and coin research

- Global Coin Search is the primary asset-discovery workflow; provider search returns up to 20 ranked matches and does not imply exhaustive coverage.
- Search results preserve provider identity and open `/asset/{coin_id}` in a new browser tab.
- Individual profiles load CoinLore research sections on demand and display daily aggregated USD OHLCV candles where available. The chart is not an exchange-specific live feed.
- Missing provider fields remain unavailable rather than inferred; each section preserves its own source, receipt time and availability.
- The Top 100 overview is an aggregated market-cap snapshot and remains separate from venue-native exchange data.

## Analysis and research

- Binance Spot technical indicators and multi-timeframe candle analysis are descriptive; candle bucket boundaries are not latest-trade timestamps.
- The public signal route is bounded at 6 requests per 60 seconds and only emits a directional conditional scenario after same-symbol Binance Spot candle and fresh-trade checks. Binance server time is required to classify candle completion for this route.
- Binance Futures derivatives research is separate from Spot market research and is descriptive only. Funding, open interest, taker flow, ratios, order-book data and completed candles retain their own source/freshness states.
- Binance HTTP 403/418/429/451 restrictions are surfaced as unavailable/HOLD diagnostics; the frontend never substitutes another venue to work around a restriction.
- Public redistribution rights for CoinPaprika/CoinLore data are not cleared; obtain written permission or replace the provider with an explicitly licensed source before public release. No paid plan is authorized.
- No UI feature places orders or enables automated trading.

## Scheduled research status
The dashboard includes an hourly-research presentation and reads saved JSON report files. The publisher script can create a latest report and bounded 24-run history, but the current GitHub Actions workflow is manual `workflow_dispatch` only. It is not an active hourly schedule. The source repository is private, so anonymous raw-file delivery is not available. Do not describe the research feed as running hourly or publicly available until schedule and publication path are verified.

## Accessibility and limitations
- The main exchange chart and coin-profile chart are canvas-based. A complete accessible OHLCV table alternative and keyboard chart exploration remain pending.
- No analyst signal strip or recurring market scanner is integrated into current `main`; the old open PR #4 is based on a stale branch and requires a fresh port/review.
- No browser-side automated trading or order execution exists.
- Provider errors, stale responses, partial data and unavailable sections must remain visible. Never retain an old price while labelling it current or verified.
