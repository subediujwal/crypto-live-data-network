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
- Failed authentication returns HTTP 401 with a Basic challenge and `Cache-Control: no-store`.
- Credentials must be used over HTTPS. Render's hosted URL uses HTTPS.
- Basic authentication is a shared-password access gate, not individual user accounts. Browsers may cache credentials; there is no custom logout page.

## Current production state

The middleware is code only. No Render environment variable or IP allowlist has been changed.

The inspected Render service currently has:
- IP allowlist `0.0.0.0/0`;
- no verified `APP_ACCESS_MODE=private` configuration;
- automatic deployment disabled.

Therefore the current hosted service remains publicly reachable. The GitHub repository being private does not make the Render service private.

## Remaining security work

- The owner must decide private versus public access before release.
- For private mode, configure the environment variables in Render and verify the live health check plus authenticated dashboard/API access before deployment.
- For public mode, retain the public setting only after provider licensing is resolved and add endpoint-level rate limiting/request budgets before exposing expensive research endpoints.
- The separate `app/request_budget.py` middleware enforces process-local shared token buckets on expensive route groups and exposes aggregate metrics only at `/api/v1/operations/request-budget` in private mode. Forced hourly report regeneration is private-mode-only. These budgets are shared by all visitors and reset on process restart/sleep; they are not per-client limits or brute-force protection. Per-client limits remain deferred until the trusted proxy chain is verified.
- Production deployment still requires explicit owner approval.
