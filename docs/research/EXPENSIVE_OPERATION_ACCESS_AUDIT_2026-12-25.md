# Expensive and Forced Operation Access Audit

**Date:** 2026-12-25  
**Repository:** `subediujwal/crypto-live-data-network`  
**Audited main:** `677b7be9cd8d0fc2e9e845dc7ad7ca098bea8653`  
**Main CI:** `51677612274` — passed  
**Status:** Audit complete; no code change required.

## 1. Executive result

Audited all FastAPI POST/PUT/PATCH/DELETE routes and explicit `force` parameters in `app/main.py`, then traced the user-facing refresh flow, CoinLore adapter state machine and existing regression tests.

Findings:
- The only POST endpoint is the Top 10,000 CoinLore refresh.
- The only explicit `force` query parameter is hourly latest research; PR #67 now requires private-mode authentication for it.
- The Top 10,000 POST is intentionally public because the website's explicit refresh action calls it. The adapter already enforces single-flight refresh, cache-ready short-circuiting, a five-minute failed-retry cooldown, longer provider Retry-After cooldowns and serialized provider calls.
- No additional middleware limiter or private-mode gate is needed for the Top 10,000 POST at this time; doing so could break the public refresh button without adding meaningful protection against duplicate provider work.

## 2. Route inventory

| Operation | Access and protection | Result |
|---|---|---|
| `GET /api/v1/research/hourly/latest?force=true` | Private mode + existing Basic auth; five-minute cooldown remains | Protected by PR #67 |
| `POST /api/v1/coins/top-market-cap-10000/refresh` | Public, explicit UI action; adapter single-flight and retry cooldown | Adequately bounded by existing adapter controls |
| `GET /api/v1/coins/top-market-cap-10000/status` | Read-only status; never starts provider work | Safe to poll |
| `GET /api/v1/coins/top-market-cap-10000` | Cache-only snapshot; returns 202 if no fresh complete cache | No provider work |
| Other selected expensive GET routes | Shared process-local sliding-window request budgets | Protected by PR #61 |

No other POST, PUT, PATCH or DELETE route exists in `app/main.py` at this audit.

## 3. Top 10,000 adapter state-machine evidence

`CoinLoreAdapter.start_background_refresh(force=True)`:

1. Returns the existing ready cache immediately when refresh status is ready.
2. If a background refresh thread is already alive, returns its current progress instead of creating another thread.
3. If the last refresh failed, calculates the remaining local five-minute cooldown and provider cooldown, then uses the longer remaining duration.
4. Returns `status=cooldown` and `retry_after_seconds` while either cooldown remains.
5. Starts one daemon background thread only when no refresh is active and retry is allowed.

CoinLore provider calls are serialized by the adapter request lock and paced at approximately one request per second. HTTP 429/503 Retry-After metadata extends the shared provider cooldown.

The API route translates a cooldown result to HTTP 429 with the matching `Retry-After` header.

## 4. Frontend flow

Inspected `app/web/app.js`:

- The Top 10,000 refresh action explicitly POSTs `/api/v1/coins/top-market-cap-10000/refresh`.
- This is the intended user-triggered refresh workflow.
- The status endpoint is read-only and can be polled while the background job progresses.
- The hourly dashboard refresh action uses the ordinary latest endpoint with a cache-busting timestamp; it does not use `force=true`.

Therefore the public Top 10,000 refresh action was not placed behind private mode. Its adapter controls are the correct protection for the public feature.

## 5. Existing regression coverage

- `test_top_10000_refresh_endpoint_allows_explicit_retry` verifies the explicit POST requests a retry.
- `test_top_10000_refresh_retry_cooldown_returns_429_and_retry_after` verifies the API returns HTTP 429 and Retry-After when the adapter reports cooldown.
- `test_background_refresh_reports_progress_and_completes` verifies a second refresh request while the worker is active returns the current state rather than creating duplicate work.
- `test_failed_top_10000_refresh_retry_observes_cooldown` verifies the local retry cooldown.
- `test_top_10000_force_retry_does_not_bypass_a_valid_ready_cache` verifies a ready cache is not unnecessarily refreshed.
- `test_failed_refresh_retry_respects_longer_provider_retry_after` verifies longer provider cooldowns are honoured.

## 6. CI evidence

Main commit `677b7be9cd8d0fc2e9e845dc7ad7ca098bea8653` passed GitHub Actions run `51677612274`:

- Backend: 212 passed, 1 existing Starlette/httpx deprecation warning.
- Frontend JavaScript syntax: passed.
- Frontend market-data regressions: 22 passed, 0 failed.

## 7. Residual risk and decision

A public visitor can intentionally request a new full Top 10,000 refresh after the local/provider cooldown expires. This is the intended public refresh feature. Duplicate concurrent requests do not create duplicate refresh threads, and repeated failures are cooldown-limited.

Per-client limiting remains deferred until the trusted Render proxy chain is verified. Durable provider quotas and multi-instance coordination remain separate work.

**Decision: PASS — no additional code change required.** Preserve the existing public POST and its adapter protections; do not add a second request-budget implementation or a private-mode gate that would disable the public refresh workflow.
