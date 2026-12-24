# Development Roadmap

## Phase 1 — Foundation
- [x] Establish repository documentation and initial API package.
- [x] Add health and data-readiness endpoints.
- [x] Add automated tests and CI workflow.
- [x] Deploy initial FastAPI service to Render Free and verify successful deployment event.

## Phase 2 — Data infrastructure
- [x] Implement Binance public Spot ticker adapter.
- [x] Preserve exchange, symbol, source, receipt time, and verification limitations.
- [x] Reject malformed symbols and invalid prices.
- [x] Surface upstream rate-limit errors and Retry-After without retry storms.
- [x] Add Binance OHLCV kline retrieval and normalized candle schema.
- [x] Validate intervals, limits, numeric fields, and chronological candle boundaries.
- [ ] Add an independent second exchange adapter.
- [ ] Add trade-level or stream event timestamps for stronger current-market freshness verification.
- [ ] Add order-book adapter methods and snapshot semantics.

## Phase 3 — Backend
- [x] Add source-aware price and candle endpoints.
- [x] Add API-level validation and upstream error mapping.
- [ ] Define full versioned market-data schemas.
- [ ] Add validated order-book endpoints.
- [ ] Evaluate persistence and retention needs.
- [ ] Expand data-quality reporting and API tests.

## Phase 4 — Analysis
- [ ] Implement deterministic indicator functions.
- [ ] Validate formulas against known test vectors.
- [ ] Add timeframe, input, and calculation metadata.

## Phase 5 — Frontend
- [ ] Build dashboard from verified API contracts.
- [ ] Add charts, search, venue comparison, and responsive layouts.
- [ ] Make freshness and degraded states prominent.

## Phase 6 — AI integration
- [ ] Publish machine-readable API documentation and examples.
- [ ] Add structured summaries with provenance and limitations.
- [ ] Test agent-friendly responses and error cases.

## Phase 7 — Deployment
- [x] Create Render Web Service on the Free plan.
- [x] Configure health check and verify successful deployment.
- [ ] Verify external endpoint access and monitor free-tier constraints.
- [ ] Configure environment variables only as needed.

## Phase 8 — Continuous improvement
- [ ] Monitor data quality and service reliability.
- [ ] Expand venue coverage based on verified adapter quality.
- [ ] Review retention, quotas, and operating constraints regularly.
