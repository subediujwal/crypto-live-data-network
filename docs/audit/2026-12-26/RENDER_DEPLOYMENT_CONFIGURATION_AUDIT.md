# Render deployment configuration audit — 2026-12-26

## Backend service

- Service name: `crypto-live-data-network-api`.
- Repository: authoritative `subediujwal/crypto-live-data-network`.
- Branch: `main`.
- Plan: Free.
- Auto-deploy: off.
- Status: live.
- Latest live deploy: commit `bebb6355be0e75ca32a111a3af92e9c910934be9`, PR #234 (one-tap continuous Binance Spot scanner with persisted Spot cooldown + 60-second buffer).
- No deployment of PR #235 or PR #236.

Direct service-level environment variable names returned by the safe key-name listing:
- `APP_ACCESS_MODE`
- `APP_ACCESS_USERNAME`
- `APP_ACCESS_PASSWORD`
- `BINANCE_DATA_ACCESS_ENABLED`
- `UNIVERSE_SCAN_BINANCE_ENABLED`

No values were read. The listing excludes linked environment-group variables, so the presence/values of `SCAN_JOB_STORAGE`, Futures flags and `AI_MEMORY_*` in any group remain unverified.

The code defaults scan-job storage to SQLite if no alternate storage backend is selected. Render Free local filesystem is ephemeral; restart/spin-down can lose scan-job and provider cooldown state. Durable persistence is not verified.

## Frontend service

- Service name: `new-research-market-dashboard`.
- Type: static site.
- Repository configured in Render: `subediujwal/New-research`.
- Branch: `website`.
- Auto-deploy: on.
- The source code of this excluded repository was not inspected or modified.

This is a deployment-source mismatch: the static dashboard service is not built from the authoritative repository. Correcting it requires an owner-approved migration and deployment; no changes were made.

## Safety

No environment values were read or changed. No deployment was triggered. No provider flags were enabled. No live exchange request or trading action was performed.


## Free-tier durability verification — 2026-12-26

Official Render documentation: https://render.com/docs/free
- Free web services have ephemeral filesystems; local SQLite changes are lost on restart, redeploy or spin-down. Free web services spin down after 15 minutes without inbound traffic and may restart at any time.
- Free web services cannot attach persistent disks.
- Free Render Postgres is 1 GB and expires 30 days after creation; it has no backups. It is therefore not a permanent zero-cost database for this project.
- Free Key Value is in-memory only and loses state on restart.

Conclusion: the existing Render Free service cannot provide a durable local SQLite store, persistent disk, permanent free Postgres, or restart-safe free Key Value. Do not call scan jobs/cooldowns durable. The continuous browser loop also cannot survive service restarts if its job/cooldown store is local. Any alternative must be assessed for provider data licensing, privacy, rate limits and free-tier expiration before adoption.
