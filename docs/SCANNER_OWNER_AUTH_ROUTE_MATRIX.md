# Scanner owner-auth route integration matrix

Branch: `feat/integrated-owner-auth-provider-candle-20261226`  
Base checkpoint: current `main` at `109a3bee1a2bb65d5be63f56acc4e94d8b6a1c40`.

This matrix reflects the consolidated implementation in draft PR #249. It records route classification and remaining verification work; production activation is still pending owner-approved Render configuration.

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
| `POST /api/v1/research/universe/analyze` | Synchronous bounded universe pipeline | Owner session + provider clearance | Protect the expensive synchronous entry point; keep provider flags in the core pipeline. |
| `POST /api/v1/coins/top-market-cap-10000/refresh` | Starts/retries a 100-page provider refresh | Owner session | Cached/status reads stay public; explicit refresh is owner-only and retains provider cooldown. |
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

- [x] Add `POST /api/v1/scanner/auth/login` with strict bounded JSON validation, HTTPS-only cookie issuance, constant-time password comparison, and bounded per-client failed-login throttling.
- [x] Add `POST /api/v1/scanner/auth/logout` that expires the cookie using the same path and flags.
- [x] Add `GET /api/v1/scanner/auth/session` for a non-secret authenticated/unauthenticated state response.
- [x] Use `SCANNER_OWNER_PASSWORD` and `SCANNER_SESSION_SECRET`; require both to be strong and fail closed. Never reuse `APP_ACCESS_PASSWORD`.
- [x] Set a 30-minute expiring signed cookie with `HttpOnly; Secure; SameSite=Strict; Path=/api/v1/`; do not use localStorage, URLs, or JavaScript-readable cookies.
- [x] Validate the signed cookie in central middleware for every classified owner-only request. Public mode does not mean public scanner access.
- [x] Require exact same-host HTTPS Origin, custom non-simple header, and reject `Sec-Fetch-Site: cross-site` on state-changing owner routes.
- [x] Remove the old direct `APP_ACCESS_MODE=private` route gates after central session middleware was added. The middleware denies anonymous access before route execution.
- [x] Classify scanner paths, operations budgets, analyst, Futures research, universe scan, and forced hourly refresh in one central policy. Scanner path prefix is owner-only by default.
- [x] Keep provider-use flags, exchange cooldowns, request budgets, idempotency, and no-trading rules independent of owner login; existing provider-gate and scanner regressions remain in the test suite.
- [x] Add anonymous-denial middleware coverage for every listed privileged route pattern in `tests/test_scanner_owner_middleware.py`; separate tests cover valid/expired/tampered sessions, CSRF, login/logout, missing configuration, and provider-clearance separation. These are layered tests, not a full live-Render authorization test for every endpoint.
- [x] Add browser sign-in prompt, same-origin cookie requests, session reuse for polling, sign-out control, and a configuration-status check that avoids prompting when owner auth is not configured. Browser expiry/re-login behavior still needs an end-to-end test.
- [x] Replace the misleading generic `PRIVATE MODE REQUIRED` label for every HTTP 404 with distinct owner-auth (401), access/CSRF (403), missing-resource (404), provider-policy (451), and unavailable-configuration (503) messages. Add frontend regression coverage so a missing/hidden result is not misreported as a private-mode problem.
- [x] Backend, frontend market-data, JavaScript syntax, coin-comparison, PostgreSQL migration, outage/concurrency, schema, and idempotent-rerun workflows passed on the consolidated PR #249 code/test checkpoint `c014b1845c5dd26ce06c92e91671427c64ec8cd4` (Tests run `51988363912`; migration run `51988251164` on the immediately preceding migration-code commit). The new full route-matrix anonymous-denial regression is pending exact-head CI on commit `7fc490d0b7c194021a38fcbdc51e6a5dc9777f52`.
- [ ] Add Render secrets only with explicit owner approval; do not change Render configuration or deploy during this implementation branch.

## Current implementation checkpoint

This consolidated PR #249 branch connects the signed token primitives to AccessControlMiddleware and adds the three authentication endpoints. Owner-only classification covers all scanner API paths except the authentication endpoints, plus request-budget diagnostics, analyst reports, Binance Futures research, both universe-scan entry points, explicit Top 10,000 refresh, and forced hourly report regeneration. Direct route-level APP_ACCESS_MODE private checks were removed only after the central middleware gate was added. Internal worker helpers retain provider-use checks and are not exposed as HTTP routes.

The browser prompts once when the scanner section is opened, relies on the HttpOnly cookie for subsequent reads and polling, adds the required same-origin header for mutations, and offers sign-out. Protected reads and writes detect an expired session and prompt for re-authentication once; the password is not persisted in browser storage. If owner secrets are missing, the session-status endpoint returns HTTP 503 with a clear setup message and the browser does not prompt for a password. The session expires after 30 minutes.

The middleware test module exercises anonymous denial across every documented privileged route pattern, valid session access, expiry, CSRF rejection and acceptance, public dashboard access, forced hourly refresh protection, and missing-secret fail-closed behavior. These tests have not been locally executed, but GitHub Actions completed the full backend, frontend market-data, JavaScript syntax, and coin-comparison suites successfully on latest code/test commit 9d7cbc3879ab2393b2f574e99808cc097f20b10d (run 51983543546). The PostgreSQL migration, outage, concurrency, schema, and idempotent-rerun workflow also completed successfully on the same commit (run 51983543498).

## Remaining gaps before release

- Login/logout cookie lifecycle and one provider-clearance separation test now run in CI. Broader route-by-route endpoint authorization, provider-clearance coverage for every provider route, and frontend expiry/re-login end-to-end tests remain outstanding.
- The in-memory login throttle is per process and resets on restart; it is not a distributed rate limiter.
- The Render service still needs owner-approved SCANNER_OWNER_PASSWORD and SCANNER_SESSION_SECRET values before owner sessions can be used. No Render environment variables or production settings have been changed.
- Keep APP_ACCESS_MODE=public only when intentionally serving the dashboard publicly; if left private, legacy site-wide Basic auth will still protect the dashboard.
- Do not merge or deploy until CI passes and environment-variable setup has been explicitly approved.

No Render secrets, provider flags, deployment, or production settings have been changed by this branch.


## Read-only Render configuration audit (2026-12-27)

The Render service-level environment-key listing for `crypto-live-data-network-api`
contained `APP_ACCESS_MODE`, `APP_ACCESS_PASSWORD`, `APP_ACCESS_USERNAME`,
`BINANCE_DATA_ACCESS_ENABLED`, and `UNIVERSE_SCAN_BINANCE_ENABLED`, but did not list
`SCANNER_OWNER_PASSWORD` or `SCANNER_SESSION_SECRET`. The listing does not include
variables inherited from linked environment groups, so the owner must verify those in
the Render Dashboard before treating the keys as definitively absent.

Do not switch `APP_ACCESS_MODE=private` as a shortcut: it enables legacy site-wide Basic
authentication, not the dedicated scanner-owner session flow. For the public-dashboard /
private-scanner design, both dedicated owner-auth keys must be configured securely before
the PR is deployed. No values were read or changed during this audit.
