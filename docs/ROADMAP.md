# Development Roadmap

## Phase 1 — Foundation
- [x] Establish repository documentation and initial API package.
- [x] Add health and data-readiness endpoints.
- [x] Add automated tests and CI workflow; first run passed.
- [ ] Review Render free-tier constraints before deployment.

## Phase 2 — Data infrastructure
- [x] Define initial exchange adapter package.
- [x] Implement Binance public Spot ticker adapter.
- [x] Preserve exchange, symbol, source, receipt time, and verification limitations.
- [x] Reject malformed symbols and invalid prices.
- [x] Surface upstream rate-limit errors and Retry-After without retry storms.
- [ ] Add source event timestamp via a timestamp-bearing market-data feed.
- [ ] Add OHLCV and order-book adapter methods.
- [ ] Add a second exchange adapter and compare venue-specific observations.

## Phase 3 — Backend
- [x] Add initial source-aware price endpoint.
- [x] Add API-level validation and upstream error mapping.
- [ ] Define full versioned market-data schemas.
- [ ] Add validated OHLCV and order-book endpoints.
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
- [ ] Confirm a genuinely free Render service option and limits.
- [ ] Configure health checks and environment variables.
- [ ] Deploy only after local tests pass.
- [ ] Verify deployed endpoints and logs.

## Phase 8 — Continuous improvement
- [ ] Monitor data quality and service reliability.
- [ ] Expand venue coverage based on verified adapter quality.
- [ ] Review retention, quotas, and operating constraints regularly.
