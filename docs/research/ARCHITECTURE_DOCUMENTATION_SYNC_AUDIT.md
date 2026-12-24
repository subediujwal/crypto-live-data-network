# Architecture Documentation Consistency Audit

**Date:** 2026-12-25  
**Repository:** `subediujwal/crypto-live-data-network`  
**Base:** current main after PR #70  
**Status:** Documentation update only.

## Finding

`docs/ARCHITECTURE.md` still stated that endpoint-level request budgets and rate limits were pending. This contradicted merged code and tests from PR #61 (shared sliding-window request budgets) and PR #64 (private-only aggregate budget metrics).

## Correction

Updated the architecture record to describe:

- Shared process-local sliding-window budgets for coin research, Futures research, analysis/research routes, coin-directory search and CoinPaprika Top 100.
- HTTP 429 with `Retry-After` and `RateLimit-*` headers.
- Shared visitor capacity, process restart/sleep reset and no use of client-IP/forwarded headers.
- Private-only, Basic-auth-protected `GET /api/v1/ops/request-budgets` aggregate metrics.
- Private-mode-only forced hourly latest-report regeneration with the existing five-minute cooldown.
- Per-client limits and brute-force protection remain separate open concerns until trusted proxy identity is verified.

## Next known architecture gap

The architecture document continues to identify that `app/analysis/analyst.py` contains a pure five-timeframe deterministic research contract but is not yet wired into an API route. This remains the next implementation priority. Any route must preserve source attribution, quote-currency compatibility, event-time freshness, partial/insufficient-data states, and read-only/non-execution semantics.

## Verification

Main CI run `51677612274` after PR #70 passed: 212 backend tests / 1 existing warning, frontend syntax passed, and 22 frontend market-data regressions passed. This PR is documentation-only and adds no runtime changes.

## Conclusion

**PASS — stale architecture guidance corrected.** No production, Render, secrets, paid resources or trading behavior changed.
