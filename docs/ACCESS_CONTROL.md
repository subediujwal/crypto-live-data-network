# Application access control

## Supported modes

The application now has a small, dependency-free ASGI access-control middleware in `app/security.py`.

- `APP_ACCESS_MODE=public`: public dashboard/API. This is the current default and preserves existing behaviour.
- `APP_ACCESS_MODE=private`: HTTP Basic authentication is required for the dashboard, static assets, documentation and all API routes.
- Any other mode fails closed with HTTP 503.
- `GET /api/v1/health` remains unauthenticated for the Render health check. It reports process health only and does not certify market-data freshness.

## Private-mode environment variables

Set these in the Render service's environment settings only after the owner chooses private access:

| Variable | Requirement |
|---|---|
| `APP_ACCESS_MODE` | Set to `private`. |
| `APP_ACCESS_USERNAME` | Optional; defaults to `owner`. |
| `APP_ACCESS_PASSWORD` | Required; at least 16 characters. Keep it secret. |

If private mode is selected but the password is absent or too short, the middleware returns HTTP 503 instead of silently allowing public access.

Do not place credentials in Git, source code, project documentation, browser URLs, issue comments or ChatGPT messages. The owner should create and manage the secret directly in Render. Rotate it there when needed.

## Browser and API behaviour

- The browser displays the standard HTTP Basic authentication prompt.
- API clients send an `Authorization: Basic` header.
- The middleware protects HTML, static JavaScript/CSS, OpenAPI/docs and API paths; only the process-health path is exempt.
- Failed authentication returns HTTP 401 with a Basic challenge and `Cache-Control: no-store`. Authentication attempts are limited to 8 failures per 60 seconds per ASGI peer; further failures receive HTTP 429 with `Retry-After`. A successful login clears that peer's failure window. The peer map is capped at 2,048 entries and resets with the process.
- Credentials must be used over HTTPS. Render's hosted URL uses HTTPS.
- Basic authentication is a shared-password access gate, not individual user accounts. Browsers may cache credentials; there is no custom logout page.

## Current production state

The middleware is code only. No Render environment variable or IP allowlist has been changed.

The inspected Render service currently has:
- IP allowlist `0.0.0.0/0`;
- no verified `APP_ACCESS_MODE=private` configuration;
- automatic deployment disabled.

Therefore the current hosted service remains publicly reachable. The GitHub project repository is currently public; in any case, repository visibility does not make the Render service private.

## Encrypted private AI memory

The owner-only memory workspace uses the same global HTTP Basic access gate; its API routes additionally return 404 unless APP_ACCESS_MODE=private. The encrypted snapshot is intended for a branch in a separate private GitHub repository. The current project repository is public, and the store correctly refuses to use it. Required server-side environment variables are AI_MEMORY_GITHUB_TOKEN, AI_MEMORY_ENCRYPTION_KEY, and optionally AI_MEMORY_GITHUB_REPOSITORY (must point to a separate private repository), AI_MEMORY_GITHUB_BRANCH, and AI_MEMORY_GITHUB_PATH. The fine-grained GitHub token should be restricted to that separate private repository with Metadata read and Contents read/write only; it does not need workflow or administration permissions. The Fernet key must be generated and backed up by the owner outside Git. No credentials or plaintext memories belong in the repository.

Private-memory responses handled by the application middleware use `Cache-Control: no-store` and `Pragma: no-cache`, including auth, request-budget, CORS preflight, validation and handled storage-error responses. Unhandled server-level 500 behavior has not been runtime-verified. Mutating requests require X-CLDN-Memory-Request: 1 to reduce cross-site form/CSRF exposure. Reads are limited to 30/minute and writes to 12/minute using process-local shared budgets. GitHub file SHA optimistic concurrency detects competing writes and returns HTTP 409 rather than silently overwriting a newer snapshot. The service has no plaintext in-memory fallback. If credentials or the encrypted snapshot are unavailable or invalid, operations fail closed.

Important retention limitation: GitHub stores each encrypted snapshot update as a commit. Deleting an entry removes it from the current snapshot but does not erase earlier encrypted snapshots from branch history. A party with the encryption key could decrypt historical commits; do not store information that requires guaranteed cryptographic erasure. Back up the encryption key securely; if it is lost, the data cannot be recovered. See docs/PRIVATE_AI_MEMORY.md.

## Shared global request budgets

The application applies bounded sliding-window budgets to selected expensive GET routes. These budgets are process-local and shared across all visitors; they do not use client IP or forwarded headers.

| Route family | Shared budget |
|---|---:|
| Coin research profile | 6 requests / 60 seconds |
| Binance Futures research | 12 / 60 seconds |
| Single-timeframe, multi-timeframe, research summary and assistant market analysis combined | 30 / 60 seconds |
| Coin directory search | 60 / 60 seconds |
| CoinPaprika Top 100 | 12 / 60 seconds |

When exhausted, the API returns HTTP 429 with `Retry-After` and rate-limit headers. In private mode, access control runs before budget accounting, so rejected unauthenticated requests do not consume the shared allowance.

Important limitations: one visitor can exhaust a route's shared budget for everyone; counters reset on process restart/sleep and are not shared across multiple workers or instances. These are coarse abuse/cost guards, not durable provider quotas or per-user fairness. The separate Basic-auth failure throttle is also process-local and peer-based, not distributed or identity-aware. Health, Top 10,000 status polling, cache-only snapshot reads and refresh endpoints with their own cooldowns are not included.

## Remaining security work

- The owner must decide private versus public access before release.
- For private mode, configure the environment variables in Render and verify the live health check plus authenticated dashboard/API access before deployment.
- For public mode, retain the public setting only after provider licensing is resolved. Selected expensive routes now have shared process-local request budgets; durable quotas and per-client limits remain future work.
- The Basic-auth middleware includes a coarse process-local failure throttle: 8 failed attempts per 60 seconds per ASGI peer, 2,048 peer-key cap, and HTTP 429 with Retry-After. It is not an account-wide or distributed lockout, MFA or identity provider; verify the hosting proxy's peer-address behavior before enabling private mode.
- Production deployment still requires explicit owner approval.

## Private request-budget diagnostics

When `APP_ACCESS_MODE=private`, the authenticated `GET /api/v1/ops/request-budgets` endpoint exposes process-local current-window request counts and cumulative allowed/rejected totals for each configured budget. In public mode the endpoint returns 404. Private-mode authentication runs before the endpoint; the response is `Cache-Control: no-store` and contains no client-IP or forwarded-header data. Counters reset on process restart/sleep and are not shared across multiple workers or instances.


## Forced hourly research access

The `force=true` query on `GET /api/v1/research/hourly/latest` requires `APP_ACCESS_MODE=private` and is authenticated by the existing HTTP Basic middleware. Public mode returns HTTP 403 before provider regeneration. The existing five-minute process-local cooldown remains as a second safeguard. Normal latest/history reads and the dashboard refresh action are unchanged; the frontend does not use `force=true`.


## Private five-timeframe analyst endpoint

`GET /api/v1/analysis/analyst/{symbol}` is restricted to `APP_ACCESS_MODE=private`. In public mode the handler returns HTTP 403 before starting upstream fetches. In private mode the existing HTTP Basic middleware authenticates the request. A dedicated `analyst-report` budget is active only in private mode and permits 3 requests per 60 seconds across all visitors on the process. The budget is process-local and resets on restart/sleep; it is not a per-user or distributed quota.

The route fetches five Binance Spot candle windows plus recent trades from Binance, Bybit Spot and Coinbase. The existing 15-second candle cache is reused, but recent trades are fetched for each report. Keep this route private until the public website access model, provider terms and shared API integration are explicitly resolved.


## Merge status

The private five-timeframe analyst endpoint is merged to main in PR #73 (646d1f40bf55ab0708b415e46ee076a74f4ae024). It remains private-mode-only and is not exposed through the public New Research website. Render auto-deploy is disabled; merging did not deploy the service.
