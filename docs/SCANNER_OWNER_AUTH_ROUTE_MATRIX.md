# Scanner owner-auth route integration matrix

Branch: `feat/scanner-owner-auth-route-integration`  
Base checkpoint: `design/public-dashboard-owner-scanner-auth` at `b0b7138f88b8690ead6965830f2e446ad241a269`.

This matrix is based on the current `app/main.py` at that base. It is a route audit, not a claim that session authentication is active.

## Required authorization classes

- **Public dashboard**: homepage, static assets, coin pages, ordinary public read-only market views and health.
- **Owner session**: scanner job creation, scanner state/results, privileged diagnostics and explicit force/refresh operations.
- **Provider clearance**: separate from login. A valid owner session must not enable provider access, bypass exchange cooldowns, or override data-use restrictions.
- **Internal helper**: not an HTTP route; it must only be reached from an already-authorized route or trusted worker.

## Direct private-mode checks found

| Current route / function | Current behavior | Intended class | Integration requirement |
|---|---|---|---|
| `GET /api/v1/research/hourly/{report_name}?force=true` | Rejects forced refresh unless `APP_ACCESS_MODE=private` | Owner session for `force=true`; normal cached read remains public | Add Request/session check only for forced refresh; retain 5-minute force cooldown. |
| `GET /api/v1/research/binance-futures/{symbol}` | Private-mode gate, then separate Futures feature/data-use flags | Owner session + provider clearance | Keep both Futures flags false by default; no outbound request before both checks pass. |
| `GET /api/v1/analysis/analyst/{symbol}` | Private-mode gate | Owner session | Confirm whether endpoint causes provider requests; preserve existing source/rate limits. |
| `GET /api/v1/ops/request-budgets` | Private-mode gate | Owner session | Keep operational counters private. |
| `POST /api/v1/research/universe/scan` | Private-mode gate and Binance access flags | Owner session + provider clearance | Preserve provider gates and bounded request budget. |
| `scan_binance_pair_universe(...)` | Internal helper contains a private-mode check | Internal helper | Remove transport/auth policy from helper only after all call paths are proven owner-authorized; do not expose helper directly. |
| `_analyze_market_universe_impl(..., job_checkpoint=...)` | Private-mode gate when checkpointing | Internal worker/checkpoint path | Ensure only trusted scan worker can checkpoint; do not accept browser-controlled authorization state. |
| `GET /api/v1/scanner/cooldown` | Private-mode gate | Owner session | No-store; fail closed if cooldown store cannot be read. |
| `POST /api/v1/scanner/scan` | Private-mode gate + Spot provider flags + persisted cooldown | Owner session + provider clearance | Preserve idempotency, single-active-job rule and cooldown rejection. |
| `POST /api/v1/scanner/futures/scan` | Private-mode gate + Futures scan/data-use flags + CSRF check | Owner session + provider clearance + CSRF | Preserve all existing controls. |
| `GET /api/v1/scanner/latest` | Private-mode gate | Owner session | No-store; hide Futures result if its separate gates are off. |
| `GET /api/v1/scanner/scans/{scan_id}` | Private-mode gate | Owner session | No-store; validate ID and scanner-type feature gates. |
| `GET /api/v1/scanner/backtest/{symbol}` | Private-mode gate + Spot provider flags | Owner session + provider clearance | No provider request unless clearance passes. |
| `GET /api/v1/scanner/scans/{scan_id}/result` | Private-mode gate | Owner session | No-store; preserve result-state and Futures gates. |
| `POST /api/v1/scanner/scans/{scan_id}/backtest/{symbol}` | Private-mode gate + Futures gates | Owner session + Futures clearance + CSRF | Preserve research-only/no-orders behavior and request bounds. |

## Implementation checklist

- [ ] Add `POST /api/v1/scanner/auth/login` with strict JSON validation, HTTPS-only deployment expectation, constant-time password comparison, and bounded per-client failed-login throttling.
- [ ] Add `POST /api/v1/scanner/auth/logout` that expires the cookie using the same path and flags.
- [ ] Add `GET /api/v1/scanner/auth/session` for a non-secret authenticated/unauthenticated state response.
- [ ] Use `SCANNER_OWNER_PASSWORD` and `SCANNER_SESSION_SECRET`; require both to be strong and fail closed. Never reuse `APP_ACCESS_PASSWORD`.
- [ ] Set an expiring signed cookie with `HttpOnly; Secure; SameSite=Strict; Path=/api/v1/`; do not use localStorage, URLs, or JavaScript-readable cookies.
- [ ] Validate the signed cookie on every owner-only request. Public mode must not mean public scanner access.
- [ ] Require same-origin protections on all state-changing owner actions: exact allowlisted Origin, custom non-simple header, and reject `Sec-Fetch-Site: cross-site`.
- [ ] Remove the old private-mode route gates only after the corresponding session gate is active and endpoint tests prove anonymous requests fail.
- [ ] Classify every new privileged route in one central policy; default unknown scanner subpaths to deny.
- [ ] Keep provider-use flags, 418/429/451 cooldown behavior, request budgets, idempotency, and no-trading rules independent.
- [ ] Add endpoint-level tests for each route above: anonymous denial, valid owner cookie, expired/tampered cookie, missing/weak configuration, CSRF, logout, and no provider transport when clearance is false.
- [ ] Add frontend login prompt/session state and test login-once, polling, expiry, and logout.
- [ ] Run the complete backend and frontend suites on a functioning CI runner. The current GitHub Actions billing/runner blocker means unexecuted tests must not be called passing.
- [ ] Add Render secrets only with explicit owner approval; do not change Render configuration or deploy during this implementation branch.

## Known implementation gap at this checkpoint

The existing `app/scanner_auth.py` and `tests/test_scanner_auth.py` on the design branch provide token primitives and unit tests only. They are not connected to FastAPI middleware/routes or the browser. The current `AccessControlMiddleware` still implements site-wide Basic auth in private mode and allows all routes in public mode; the direct `APP_ACCESS_MODE` checks listed above still make scanner routes unavailable in public mode.

This branch adds the route-by-route implementation contract before changing live authorization behavior. It does not alter production settings, secrets, provider flags, or deployment state.
