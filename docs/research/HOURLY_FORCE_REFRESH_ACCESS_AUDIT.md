# Forced Hourly Research Refresh Access Audit

**Date:** 2026-12-25  
**Repository:** `subediujwal/crypto-live-data-network`  
**Branch:** `feat/hourly-force-private-guard`  
**Base:** `2c6e327669f27d53cd5746bd91542058ae38e1d8`  
**Status:** PR #67 merged; exact-head CI passed. Not deployed.

## Finding

The continuation audit found that `GET /api/v1/research/hourly/latest?force=true` could bypass the report cache and trigger provider refresh while `APP_ACCESS_MODE` defaults to `public`. The existing five-minute process-local cooldown limited frequency but did not authenticate the expensive operation.

## Frontend impact check

Inspected `app/web/app.js`. The dashboard's refresh action calls the normal latest endpoint with a cache-busting timestamp. It does not send `force=true`. Therefore a private-mode gate on the force parameter does not change the ordinary dashboard refresh path.

## Change

- Added a guard for the forced latest-report operation: if `force=true` and `APP_ACCESS_MODE` is not `private`, return HTTP 403 before provider generation.
- In private mode, the existing outermost HTTP Basic access middleware authenticates the request.
- The existing five-minute process-local cooldown is unchanged.
- The history route remains read-only and is returned before the force guard.
- Normal latest/history reads are unchanged.
- Updated force-refresh tests to use valid private-mode Basic authentication and added a public-mode denial test that verifies the generator is not called.
- Corrected README documentation for the Top 10,000 status endpoint, which is read-only and never starts provider work.

## Safety and scope

- No Render access mode, username, password or environment variable was changed.
- No provider credentials, paid services, trading capability or production deployment changed.
- The private metrics endpoint from PR #64 remains the existing `/api/v1/ops/request-budgets`; this branch does not duplicate it.

## Verification

Exact-head push CI run `51677397278` passed before merge. Backend: 212 passed / 1 existing warning; frontend JavaScript syntax passed; frontend market-data regressions: 22 passed, 0 failed. PR #67 merged to main as `4f680236b7ba7463177fd88c4384b9f923444158`.

## Remaining risks

- Public users cannot invoke forced report regeneration; they can still read latest/history and use the ordinary dashboard refresh.
- The existing cooldown is process-local and resets on restart/sleep.
- The application still has no durable distributed quota or per-client rate limit; trusted proxy verification remains a prerequisite.

## Audit conclusion

**PASS — merged and exact-head CI verified.** No production deployment was performed.
