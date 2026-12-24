# Request-Budget Metrics and Forced-Refresh Access Audit

**Date:** 2026-12-25  
**Repository:** `subediujwal/crypto-live-data-network`  
**Branch:** `feat/request-budget-metrics-force-guard`  
**Base:** `b75d9d4c8d36321d011273c531512c91ac20f62e`  
**Audited code head:** `de6f266b01ac4cfc69980b06fd5166c089a26c81`  
**Status:** Exact-head CI passed; PR/merge pending. Not deployed.

## 1. Executive result

This follow-up extends the already-merged shared sliding-window request-budget foundation. It does not introduce a second limiter.

It adds aggregate per-route-group metrics to the existing sliding-window state, exposes those metrics only through an authenticated private-mode endpoint, and prevents unauthenticated public visitors from invoking forced hourly report regeneration. Normal latest/history reads and the dashboard's ordinary refresh flow remain unchanged.

## 2. Findings and root causes

The continuation audit found two remaining gaps after PR #61:

1. **No operational counters:** the middleware enforced shared route budgets and returned 429/RateLimit headers, but did not expose admitted/rejected counts, current window usage or remaining capacity.
2. **Public forced refresh:** `GET /api/v1/research/hourly/latest?force=true` could bypass the report cache and trigger provider work while access mode defaulted to public. A five-minute process-local cooldown reduced frequency but did not authenticate the expensive operation.

The frontend was inspected before changing the route. Its refresh button calls the normal latest endpoint with a cache-busting timestamp and does not send `force=true`. The private gate therefore preserves the normal dashboard workflow.

## 3. Changes

### Aggregate metrics

- Added `GlobalRequestBudgetState` as the shared state object used by the existing `GlobalRequestBudgetMiddleware`.
- Added per-group aggregate counters: admitted requests since process start, rejected requests since process start, requests currently in the sliding window, remaining requests and retry-after when exhausted.
- State remains bounded by the existing fixed route-group names. No symbol, query string, client IP, forwarded header or credential is stored in metrics.
- Added `GET /api/v1/operations/request-budget`.
- Public mode returns 404. Private mode uses the existing outermost HTTP Basic access middleware; unauthenticated requests are rejected before the handler.
- Metrics are process-local and reset when the process restarts or sleeps.

### Forced hourly refresh

- `force=true` now returns HTTP 403 unless `APP_ACCESS_MODE=private`.
- In private mode the existing Basic-auth middleware authenticates the request.
- The existing five-minute process-local cooldown remains unchanged.
- The force guard applies to the latest report operation; the history endpoint remains a read-only history response.

## 4. Regression tests

Added/updated tests cover:

- Aggregate admitted/rejected counters and sliding-window usage.
- Metrics endpoint hidden in public mode.
- Private-mode metrics request rejected without credentials and accepted with valid Basic auth.
- Metrics schema contains aggregate group data without identity-bearing keys.
- Public forced hourly refresh denied before provider generation.
- Forced refresh continues to work in private mode with valid authentication.
- Existing five-minute cooldown remains enforced.
- Existing public latest/history behavior and dashboard refresh flow remain intact.

## 5. Verification evidence

The first run found one overly broad test assertion, not an application failure:

- Run `51676799899`: 207 passed, 1 failed, 1 warning.
- The test searched the entire metrics snapshot for the word `symbol`, but the limitations text explicitly explains that symbol values are not retained. The implementation did not include a symbol field; the test was corrected to inspect metric keys rather than explanatory text.

After correction, exact audited head `de6f266b01ac4cfc69980b06fd5166c089a26c81` passed:

| Check | Run | Result |
|---|---:|---|
| GitHub Actions exact-head push CI | `51676890800` | Passed |
| Backend pytest | Same run | 208 passed, 1 warning |
| Frontend JavaScript syntax | Same run | Passed |
| Frontend market-data regressions | Same run | 22 passed, 0 failed |

The remaining warning is the existing Starlette/httpx TestClient deprecation warning. Node also emits a non-blocking punycode deprecation notice.

## 6. Limitations and remaining risks

1. Metrics are process-local, reset on restart/sleep and not shared across multiple instances.
2. Budgets remain shared by all visitors; one visitor can temporarily exhaust a route group for everyone.
3. Metrics are aggregate only; they do not provide latency distributions, provider-specific failure counts, durable history or per-client attribution.
4. Per-client limits remain deferred until the trusted Render proxy chain is verified.
5. The private metrics route is unavailable in public mode by design.
6. No provider licensing or production access-model decision is made by this code change.

## 7. Safety and deployment

- No Render service settings, environment variables, secrets, IP allowlists, schedules, paid services or subscriptions changed.
- No exchange credentials, wallet access, order placement or automated trading capability added.
- No production deployment performed. Render auto-deploy remains disabled and explicit owner approval remains required.

## 8. Audit conclusion

**PASS — exact-head CI passed; merge pending.**

The existing shared limiter now has private-only aggregate observability, and the force-refresh path is no longer anonymously callable in public mode. The code is not deployed or merged until the PR review and merge are completed.



## Final diff-audit refinements — pending CI

- Corrected a stale README statement that said Top 10,000 status GET starts a background refresh; it now correctly documents the read-only status behavior.
- Added `Cache-Control: no-store` to the private metrics response and a regression assertion.
- The earlier exact-head run `51676890800` passed before these refinements. A new exact-head CI run is required before merge; do not reuse the earlier run as evidence for the final head.
