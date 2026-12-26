# PR #249 exact-head CI verification addendum

Date: 2026-12-27 (UTC)
Repository: `subediujwal/crypto-live-data-network`
PR: #249 — Integrate owner scanner auth, candle integrity, and provider clearance
Branch: `feat/integrated-owner-auth-provider-candle-20261226`

## Exact revision inspected

- PR head: `34b805472611693aae7e6ece6dbed4589e5c0ca4`
- PR state: open, draft, unmerged; GitHub reports mergeable.
- Base branch: `main`
- Outstanding review threads: none.

## Exact-head CI

Both workflows completed successfully on the exact head above:

1. Tests — run [52022856938](https://github.com/subediujwal/crypto-live-data-network/actions/runs/52022856938), job `test` (`160851011636`).
   - Frontend JavaScript syntax: passed.
   - Coin-comparison regressions: passed.
   - Backend test suite: passed.
   - Frontend market-data regressions: passed.

2. PostgreSQL scan-job migrations — run [52022856876](https://github.com/subediujwal/crypto-live-data-network/actions/runs/52022856876), job `migrate` (`160851011270`).
   - PostgreSQL migration dependency installation and migrations: passed.
   - SQLite/PostgreSQL outage and concurrency tests: passed.
   - Schema/constraint verification and idempotent migration rerun: passed.

These results establish that the configured CI jobs passed on this exact repository revision. They do not establish live Render behavior, provider permission, current market-data availability, or production scanner freshness.

## Read-only Render audit — 2026-12-27

- Service `crypto-live-data-network-api` remains on the Free plan, Singapore region, deploy branch `main`, with auto-deploy disabled.
- Latest live deployment is `dep-dcnv77sipgvc73dqhkqg`, commit `e7a615ebee5a96481fd45292fd3000b4cf2aff2d`. PR #249 is not deployed.
- Direct service environment-key listing returned `APP_ACCESS_MODE`, `APP_ACCESS_PASSWORD`, `APP_ACCESS_USERNAME`, `BINANCE_DATA_ACCESS_ENABLED`, and `UNIVERSE_SCAN_BINANCE_ENABLED`. Render's listing omits linked environment-group values; therefore this does not prove whether `SCANNER_OWNER_PASSWORD` and `SCANNER_SESSION_SECRET` are configured. The owner must verify key presence and strength in the service and linked groups without sharing secret values.
- No Render settings, environment variables, secrets, provider flags, deployment, or merge state were changed.

## Remaining production gates

- Owner verification of `SCANNER_OWNER_PASSWORD` (minimum 16 characters) and `SCANNER_SESSION_SECRET` (minimum 32 characters), including linked environment groups.
- Written provider-specific data-use clearance for the intended hosted and ChatGPT-facing use before enabling any provider. Keep provider gates default-deny until then.
- Read-only authenticated production acceptance after separately authorized rollout: owner login/session, anonymous denial, policy-gate response, candle coverage and finality, same-venue trade reference, freshness, and session re-authentication.
- Render Free's default filesystem is ephemeral; SQLite-backed Binance cooldown state is not guaranteed across restart, spin-down, or redeploy.
- Login and legacy Basic-auth failed-attempt throttles are currently process-local in-memory controls. They reset on process restart and are not shared across multiple instances; do not describe them as durable or distributed protection.

## Actions taken

This addendum records exact-head CI and a read-only Render configuration/deployment check. No application code, Render configuration, secrets, provider flags, deployment, merge, or trading action was changed. PR #249 remains draft and unmerged.

## Release decision

**CI green on exact PR head; production readiness not established. Do not merge or deploy solely on the basis of these CI results.**
