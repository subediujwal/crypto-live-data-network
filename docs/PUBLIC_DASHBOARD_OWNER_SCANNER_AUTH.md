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

## Current implementation and release status — 2026-12-26

The owner-session implementation is now wired into the application on PR #245 (`feat/scanner-owner-auth-route-integration`):

- `app/scanner_auth.py` creates and verifies signed HMAC-SHA256 session tokens with strict expiry (30-minute browser session; helper supports a bounded maximum of 8 hours), constant-time signature/password comparisons, and fail-closed secret validation.
- `app/security.py` centrally classifies scanner routes and privileged operations. In public mode, ordinary dashboard routes remain public while owner-only routes require a valid signed session. Legacy `APP_ACCESS_MODE=private` Basic authentication remains available for backward compatibility.
- `app/main.py` exposes login, logout, and session-status endpoints. Login issues a `Secure; HttpOnly; SameSite=Strict; Path=/api/v1/` cookie. Missing or weak owner secrets now cause the session-status endpoint to return a clear HTTP 503 configuration error.
- `app/web/app.js` checks session status before prompting, reuses a valid cookie for subsequent scanner reads/polling, and provides sign-out. If the server reports that owner authentication is not configured, the UI shows that setup error instead of prompting for a password that cannot work. Passwords and tokens are not stored in browser storage.
- State-changing owner routes require same-origin request protections. Provider-use flags remain separate from login and default-deny.

### Verification

- GitHub Actions backend suite, frontend market-data regressions, JavaScript syntax, and coin-comparison regressions passed on latest verified commit `9d7cbc3879ab2393b2f574e99808cc097f20b10d` (run `51983543546`).
- PostgreSQL scan-job migrations, outage/concurrency tests, schema constraints, and idempotent rerun passed on the same commit (run `51983543498`).
- Regression coverage now includes missing/weak owner-secret configuration, same-origin login enforcement, bounded failed-password throttling, and owner-session lifecycle. Protected POST actions also re-authenticate after session expiry.
- No Render environment variables, secrets, provider flags, or production settings have been changed. No production deployment has been made.

### Remaining release blockers

- The Render service needs owner-approved `SCANNER_OWNER_PASSWORD` and `SCANNER_SESSION_SECRET` values, and `APP_ACCESS_MODE=public`, before the public-dashboard/owner-scanner split can be enabled in production. Until then, the existing live website configuration is unchanged.
- The login failure throttle is process-local and resets on restart; it is bounded but not distributed across multiple instances.
- Logout removes the browser cookie. Because the signed token is stateless, a separately copied token remains valid until its 30-minute expiry or session-secret rotation.
- Browser-level expiry/re-login and mobile acceptance testing remain outstanding.
- Render Free local storage is ephemeral; durable scan-job behavior across restarts must be checked against the actual configured storage/database before relying on saved scan history.
- Provider-use flags remain false until provider-specific hosted/AI-relay data-use clearance is documented and separately approved. Owner login does not enable provider calls or trading.

Do not merge or deploy until the remaining CI workflow completes, the route/security review is accepted, and the owner explicitly approves Render configuration and deployment.
