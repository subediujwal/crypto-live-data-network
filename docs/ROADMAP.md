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
- [x] Add 15m, 1h, 4h, 6h and 1d multi-timeframe analysis with independent provenance and partial failure reporting.
- [ ] Add tested support/resistance, volatility regimes, breakout and market-structure analysis.
- [ ] Add multi-timeframe and cross-venue comparison with explicit alignment rules.

## Phase 5 — Frontend
- [x] Responsive dashboard with network status, price requests, data quality labels and indicator workspace.
- [x] Mobile and desktop CSS layouts.
- [x] Add interactive, timeframe-selectable Binance candlestick chart.
- [x] Add venue-pair search input for the chart and analysis workspace.
- [x] Add shareable pair detail routes with validated Binance symbols.
- [x] Add searchable, paginated global asset catalogue with aggregated market price, 24h change, market cap, volume, provider logos and image fallbacks.
- [ ] Add dedicated global asset detail pages, filters and sorting.
- [x] Add chart volume bars, OHLCV crosshair, wheel zoom, drag-to-pan and Older/Latest historical navigation.
- [ ] Add accessible chart tables, explicit date/time range picker and deeper exchange comparison views.

## Phase 6 — AI integration
- [ ] Expose four-hour research-signal generation, archive and performance APIs using the deterministic signal helpers; preserve no-opportunity states and no execution capability.
- [ ] Establish a genuinely free, durable signal-history store and reliable four-hour scheduler; document persistence, retention, sleep and quota limitations before relying on either.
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

- [ ] Configure the read-only Render archive token and verify private archive branch access.
- [ ] Review GitHub Actions included compute usage/billing controls before enabling the guarded four-hour schedule.
