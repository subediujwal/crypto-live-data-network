# Public dashboard with owner-authorized scanner

## Decision

Keep `APP_ACCESS_MODE=public` for the ordinary dashboard. Do not require HTTP Basic authentication for the homepage, navigation, static assets, charts, or public read-only views. Scanner operations remain owner-only through a separate application-level session.

This is an access-control separation, not a request to make the GitHub repository private. Repository visibility is independent of runtime authorization.

## Required user experience

1. The owner can open the website without a site-wide password prompt.
2. Opening a protected scanner action prompts for a scanner-owner password only when no valid scanner session exists.
3. A successful login establishes a short-lived, same-origin browser session. Normal scanner polling and status refreshes must not repeatedly prompt.
4. The owner can explicitly log out; the session also expires automatically.
5. The public dashboard remains usable if the owner has not authenticated to the scanner.

## Security design requirements

- Add dedicated secrets `SCANNER_OWNER_PASSWORD` and `SCANNER_SESSION_SECRET`; never reuse or expose `APP_ACCESS_PASSWORD`.
- Fail closed for scanner actions when either secret is absent or weak. Do not silently fall back to public scanner access.
- Exchange the password only over HTTPS using a same-origin POST. Compare secrets in constant time and rate-limit failed logins by client.
- Issue a signed, expiring session cookie with `HttpOnly`, `Secure`, `SameSite=Strict`, a narrow path covering scanner endpoints, and no persistent browser storage.
- Validate the signature and expiry on every protected request. Reject malformed, expired, or tampered cookies.
- Require same-origin request protections for state-changing scanner actions (Origin allowlist, non-simple custom request header, and reject cross-site Fetch Metadata).
- Protect Spot and USD-M Futures scan creation, scanner status/cooldown/latest/result/backtest endpoints, and the synchronous whole-market analysis endpoint. Include any future scanner route by default.
- Keep the existing provider data-use gates and exchange cooldown/circuit-breaker protections unchanged. Authentication must never enable a provider or bypass 418/429/451.
- Do not return secrets, password hashes, cookie values, or session signatures in API responses or logs.
- Public health checks and ordinary read-only dashboard routes remain public. Provider-backed read-only endpoints remain subject to provider data-use clearance independently of scanner login.

## Frontend requirements

- Replace the misleading whole-page `PRIVATE MODE REQUIRED` message with a clear scanner-owner authorization state.
- Prompt only when the owner starts or opens a protected scanner workflow; preserve the public dashboard.
- Send the login request and subsequent scanner requests with same-origin credentials. Do not put the password or session token in localStorage, URLs, analytics, or console logs.
- Keep the scanner start button disabled with a clear explanation when provider clearance is not enabled, even after owner login.
- Distinguish three independent states in the UI: scanner login required, provider use not cleared, and provider temporarily rate-limited/unavailable.

## Required automated tests before merge

- Public homepage, static assets, charts and non-scanner routes still work with `APP_ACCESS_MODE=public` and no scanner secrets.
- Every protected scanner endpoint rejects anonymous, expired, malformed and tampered sessions.
- Valid scanner session can access protected read/status routes without repeated prompts.
- Login rejects missing/weak configuration, wrong passwords, malformed requests and rate-limit overflow.
- Cookie flags, expiry, logout and signature validation are tested.
- Cross-origin scanner POSTs are rejected.
- Provider clearance false still prevents outbound transport and scan creation even for an authenticated owner; tests prove no provider request was made.
- Existing scanner cooldown, idempotency, job recovery, and 418/429/451 tests remain green.

## Rollout and release gates

1. Implement on a feature branch; do not change Render secrets or deploy during development.
2. Run full backend, frontend, JavaScript syntax, migration, and security regression suites.
3. Review all scanner route coverage and confirm public read-only routes are not accidentally protected.
4. Only after code review and tests, add the two scanner secrets in Render with explicit owner approval. Keep provider-use flags false.
5. Deploy only with explicit approval, then verify from the owner's mobile browser: public homepage without password, scanner login once, stable authenticated polling, logout, expiry, and fail-closed provider-disabled message.
6. Do not enable live provider calls until provider-specific hosted/AI-relay data-use clearance is documented and separately approved.

## Current known blockers

- Existing scanner routes are gated directly on `APP_ACCESS_MODE=private`, so public mode currently makes them return 404.
- Existing site-wide HTTP Basic middleware protects all routes in private mode, causing the repeated sign-in experience on mobile browsers.
- Provider data-use flags intentionally default to false. Scanner login must not change that policy.
- Render Free uses ephemeral local storage; scanner job durability across restarts remains a separate release concern.


## Implementation checkpoint — 2026-12-26

A first isolated implementation slice has been added on this branch:

- `app/scanner_auth.py` implements URL-safe HMAC-SHA256 session token creation/verification, strict expiry (default 30 minutes, maximum 8 hours), constant-time signature/password comparisons, and fail-closed secret validation.
- `tests/test_scanner_auth.py` adds unit tests for valid sessions, expiry, tampering, wrong/weak secrets, malformed tokens, future issue times, TTL bounds, and owner password comparison.

This is **not yet active authentication**. The helpers are not wired into FastAPI routes or browser cookies. The scanner endpoints still use their existing APP_ACCESS_MODE=private checks, so the live public dashboard will continue to show PRIVATE MODE REQUIRED until route and frontend integration is complete. No Render secrets were added, no provider flags were enabled, and no deployment was made.

### Exact route inventory requiring authorization refactor

Current `app/main.py` contains direct private-mode checks in:
- forced hourly research refresh;
- Binance Futures research endpoint;
- five-timeframe analyst endpoint;
- request-budget metrics;
- market-cap/universe refresh and Binance Spot universe discovery;
- checkpoint persistence path;
- Spot and USD-M Futures scanner cooldown, scan creation, latest job, job status, result, and backtest routes.

Each route must be classified individually: owner-only mutation/diagnostics versus public read-only research. Do not blindly replace every private-mode check with a scanner cookie. The public read-only dashboard must remain public while provider data-use gates continue to guard outbound exchange calls.

### Verification status

The new tests have been committed but are not yet executed by CI. The latest push commit did not produce a workflow run in the GitHub Actions API check. Do not describe these tests as passing until a runner executes them. Endpoint integration, browser cookie behavior, CSRF/origin checks, login rate limiting, logout, and full route-coverage tests remain outstanding.
