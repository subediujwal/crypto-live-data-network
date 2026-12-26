# Problem report: owner-session integration compatibility

Date: 2026-12-26  
Branch: `feat/scanner-owner-auth-route-integration`

## Problem

The first integrated owner-session middleware revision applied the new signed-cookie requirement before checking the existing `APP_ACCESS_MODE=private` Basic-auth mode. Existing production and regression-test paths using private Basic auth were therefore rejected with HTTP 503 when the new scanner secrets were not configured.

A second route audit found two additional provider-triggering POST routes that were not included in the original direct-private-mode guard list: the synchronous universe-analysis endpoint and the explicit Top 10,000 catalogue refresh.

## Impact

- Existing private-mode scanner, analyst, Futures and diagnostics requests failed before reaching their existing provider-clearance checks.
- Existing tests could not exercise provider gates, request budgets, cooldowns, or job lifecycle behavior.
- In public mode, privileged endpoints must remain closed when owner-session secrets are absent.
- Publicly callable provider-triggering refresh and synchronous analysis routes could initiate expensive work without the new owner session if omitted from the central policy.

## Root cause

The new authentication layer was initially treated as an additional mandatory factor for every mode, instead of as the replacement for site-wide Basic auth only when the dashboard is intentionally public. The initial route matrix also covered legacy private-mode checks but did not enumerate every expensive POST operation.

## Fix

- Preserve legacy site-wide Basic auth when `APP_ACCESS_MODE=private`; a valid Basic-authenticated request is treated as owner-authenticated for that request.
- When `APP_ACCESS_MODE=public`, require a signed, expiring owner cookie on scanner and explicitly privileged routes.
- Keep provider-use flags and cooldowns independent from both authentication modes.
- Add a request-scoped context marker so direct route guards can reject unauthenticated direct invocation while accepting requests that passed middleware.
- Protect `POST /api/v1/research/universe/analyze` and `POST /api/v1/coins/top-market-cap-10000/refresh`; cached/status reads remain public.
- Keep public dashboard and ordinary public market reads outside the owner-only policy.
- Update legacy regression fixtures to authenticate the explicit Top 10,000 refresh with a signed owner cookie.

## Evidence and verification

- GitHub Actions run `51982572916` for commit `bd73fa778fcc6e4cb6bc4b5bd00db0199c86fb9b`: JavaScript syntax, coin-comparison regressions, backend tests, and frontend market-data regressions all completed successfully.
- The later commit adds explicit login-cookie/logout lifecycle and provider-clearance separation tests. GitHub Actions completed the full backend, frontend market-data, JavaScript syntax, and coin-comparison suites successfully on latest code/test commit 9d7cbc3879ab2393b2f574e99808cc097f20b10d (run 51983543546). The PostgreSQL migration, outage, concurrency, schema, and idempotent-rerun workflow also completed successfully on the same commit (run 51983543498).
- No Render secrets, environment variables, provider flags, production settings, or deployments were changed.

## Follow-up

- Continue expanding route-by-route authorization and frontend expiry/re-login coverage.
- Complete route-by-route endpoint authorization and frontend expiry/re-login tests.
- Review cookie behavior and public dashboard mode in a staging-like environment before any production configuration change.
- Obtain explicit approval before setting owner secrets in Render or deploying.
