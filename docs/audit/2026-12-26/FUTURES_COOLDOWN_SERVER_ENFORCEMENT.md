# USD-M Futures server-side cooldown enforcement audit

Date: 2026-12-26
Branch: feat/usdm-futures-continuous-scan-20261226
Verified head: 469f25523aea5bef18c3d515b534829cd5250607

## Finding

The one-click browser loop checked `GET /api/v1/scanner/futures/cooldown` before starting another job, but the server-side `POST /api/v1/scanner/futures/scan` endpoint did not independently inspect the persisted cooldown before calling `store.create_or_get`. A caller using the API directly could bypass the browser-side check and enqueue a job while the provider cooldown was active. The exchange adapter had its own cooldown gate, so this did not necessarily send an upstream request, but it could create an unnecessary failed job and was not a server-enforced invariant.

## Fix

- After obtaining the scan-job store/worker and before creating a job, read `store.get_provider_cooldown("binance_futures")`.
- If the cooldown timestamp is in the future, return HTTP 429 with `Retry-After`, `upstream_status`, and `live_scan_performed=false`. No job is created or worker notified.
- If the cooldown state cannot be read or is malformed, return HTTP 503 and fail closed. No job is created.
- Expired cooldown entries are treated as inactive.
- Browser-side cooldown checks remain useful UX, but the API is authoritative.

## Tests and evidence

- Active persisted 418 cooldown returns 429 and exact Retry-After; create_or_get and worker notify are not called.
- Storage read exception returns 503; no job queued.
- Malformed timestamp returns 503; no job queued.
- Existing route fixtures updated to model cooldown state.

Exact-head CI:
- Tests run 51968336906: 666 backend passed, 6 skipped, 5 warnings; 53 coin-comparison regressions passed; 47 frontend tests passed; JavaScript syntax passed.
- Futures integration run 51968336883: 57 focused tests passed plus complete backend suite.
- PostgreSQL scan-job migrations run 51968336904: passed.
- Duplicate push Tests run 51968332655: passed.

The first attempt failed because one existing CSRF test fixture did not implement the new cooldown-store method; the fixture was corrected and exact-head CI passed. This was a test-fixture omission, not a production runtime failure.

## Remaining limits

- No live Binance call was made.
- Provider-use clearance remains unresolved; both Futures environment gates must remain disabled.
- Render Free local SQLite is ephemeral, so restart-safe cooldown persistence is not verified.
- PR #236 remains draft and not deployed.
