# Development Roadmap

## Phase 1 — Foundation
- [x] Establish repository documentation and initial API package.
- [x] Add health and data-readiness endpoints.
- [ ] Run automated tests in a clean environment.
- [ ] Review Render free-tier constraints before deployment.

## Phase 2 — Data infrastructure
- [ ] Define exchange adapter interface.
- [ ] Implement one public exchange feed first.
- [ ] Add provenance, freshness, retry, and rate-limit controls.
- [ ] Add adapter contract tests.

## Phase 3 — Backend
- [ ] Define versioned market-data response schemas.
- [ ] Add validated prices and OHLCV endpoints.
- [ ] Evaluate persistence and retention needs.
- [ ] Add data-quality reporting and API tests.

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
