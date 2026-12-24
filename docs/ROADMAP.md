# Development Roadmap

## Phase 1 — Foundation
- [x] Repository documentation, FastAPI package, health endpoints, CI and Render Free deployment.
- [x] Responsive frontend package and documented local development workflow.

## Phase 2 — Market-data infrastructure
- [x] Binance Spot public ticker and OHLCV adapter.
- [x] Coinbase public OHLCV adapter with venue-native product IDs.
- [x] Preserve source, venue, timestamps, status and verification limitations.
- [x] Add latest public trade endpoints for Binance and Coinbase with event-time freshness thresholds.
- [x] Add Binance rolling 24-hour price movement and volume statistics with explicit unverified status.
- [x] Validate numeric payloads, symbol/product IDs, intervals, limits and candle chronology.
- [ ] Add trade-level or WebSocket event timestamps for stronger latest-market freshness verification.
- [ ] Add validated order-book snapshots and a third exchange adapter.

## Phase 3 — Backend
- [x] Versioned price, candle, analysis, health and data-quality endpoints.
- [x] API validation and upstream error mapping with Retry-After metadata.
- [x] OpenAPI and interactive documentation.
- [ ] Add durable historical persistence after free-tier retention and quota review.
- [ ] Add richer request-level observability and endpoint rate limiting.

## Phase 4 — Analysis
- [x] Implement SMA, EMA, RSI, MACD, Bollinger Bands, ATR and window VWAP.
- [x] Add tested deterministic analysis response with timeframe and methodology.
- [x] Add 1h, 4h and 1d multi-timeframe analysis with independent provenance and partial failure reporting.
- [ ] Add tested support/resistance, volatility regimes, breakout and market-structure analysis.
- [ ] Add multi-timeframe and cross-venue comparison with explicit alignment rules.

## Phase 5 — Frontend
- [x] Responsive dashboard with network status, price requests, data quality labels and indicator workspace.
- [x] Mobile and desktop CSS layouts.
- [x] Add interactive, timeframe-selectable Binance candlestick chart.
- [x] Add venue-pair search input for the chart and analysis workspace.
- [x] Add shareable pair detail routes with validated Binance symbols.
- [x] Add searchable global asset catalogue and top-ten market-cap dashboard using CoinGecko aggregated data with explicit provenance and verification limits.
- [ ] Add deeper coin detail pages and accessible chart tables.
- [ ] Add accessible chart tables and deeper exchange comparison views.

## Phase 6 — AI integration
- [x] Versioned JSON APIs and OpenAPI schema with source provenance and freshness limitations.
- [x] Add versioned, on-demand AI research summary with reproducible candle-window metadata and separate trade/candle verification states.
- [ ] Add structured research summaries and reproducible analysis snapshots.
- [ ] Add explicit API usage examples for ChatGPT and Claude integrations.

## Phase 7 — Deployment
- [x] Existing Render Free web service and successful deployment of prior backend.
- [ ] Deploy and externally verify this expanded frontend and API commit.
- [ ] Verify public dashboard, API routes, static assets and OpenAPI schema after deploy.

## Phase 8 — Continuous improvement
- [ ] Monitor source quality, rate limits and service reliability.
- [ ] Evaluate persistence and retention against genuinely free options.
- [ ] Add coverage only after adapter tests and source semantics are verified.


## Top 10 market-cap display
- [x] Add keyless CoinPaprika free-tier adapter for aggregated USD market-cap rankings.
- [x] Normalize provider and receipt timestamps; label aggregated data as not exchange-specific and not live-verified.
- [x] Cache and poll on the free provider's average five-minute refresh cadence.
- [x] Add required CoinPaprika attribution and disclose free-tier usage/personal-use limits.
- [x] Improve Top 10 table fit on mobile.
- [ ] Verify the deployed endpoint returns ten rows and confirm the table visually on desktop and mobile.


## Top 100 market-cap rankings
- [x] Expand keyless CoinPaprika market-cap response from 10 to 100 assets.
- [x] Add client-side pagination (20 assets per page) while retaining rank, USD price, market cap, 24h change and provider/receipt timestamps.
- [x] Keep five-minute provider/cache cadence and aggregated/not-live-verified labelling.
- [ ] Verify 100 valid records and five rendered pages in production; confirm mobile usability.
