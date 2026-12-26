# PR #249 exact-head CI verification

Date: 2026-12-27 (UTC)  
Repository: `subediujwal/crypto-live-data-network`  
PR: #249 — Integrate owner scanner auth, candle integrity, and provider clearance  
Branch: `feat/integrated-owner-auth-provider-candle-20261226`

## Exact revision verified

- PR head: `aaaf46f6589d2c8f5063c9e814ae529bb026b938`
- Base: `main`
- PR state at verification: open, draft, unmerged; GitHub reported mergeable.
- Tests: [run 52025064348](https://github.com/subediujwal/crypto-live-data-network/actions/runs/52025064348) — **success**.
- PostgreSQL migrations: [run 52025064391](https://github.com/subediujwal/crypto-live-data-network/actions/runs/52025064391) — **success**.

## Test results

Tests workflow:
- Frontend JavaScript syntax: passed.
- Coin-comparison regressions: passed.
- Backend: **722 passed, 6 skipped, 5 warnings**.
- Frontend market-data regressions: **55 passed, 0 failed**.

PostgreSQL migration workflow:
- PostgreSQL scan-job migrations 1 and 2 applied successfully.
- SQLite/PostgreSQL outage and concurrency suite: **48 passed, 5 warnings**.
- Schema/constraint checks passed.
- Idempotent migration rerun reported no migrations pending.

These results verify the configured CI jobs on the exact SHA above. They do not establish live Render behavior, provider permission, current market-data availability, or production scanner freshness.

## Follow-up handoff fixes covered by this CI

- Owner login records only failed password verifications, clears the bucket on success, and serializes verification to prevent concurrent requests from bypassing the five-failure window.
- Regression tests cover six correct-password logins and concurrent failed attempts.
- Untrusted `X-Forwarded-For` values are ignored; shared proxy-IP bucket limitation is documented and tested.
- Cooldown API reports `cooldown_durable`; SQLite is not durable by default, and the browser stops the automatic scan loop unless persistence is confirmed.
- Binance candles at or beyond exchange server time are excluded from analysis; exact-boundary tests pass.
- Session cookies remain Secure in production; only explicit local development over HTTP may omit Secure.

## Read-only Render / release boundary

The previously recorded read-only Render audit found the service remains on Free, deploy branch `main`, auto-deploy disabled, with production on commit `e7a615ebee5a96481fd45292fd3000b4cf2aff2d`. PR #249 is not deployed. Direct environment-key listings omit linked environment-group values, so the owner must verify `SCANNER_OWNER_PASSWORD` and `SCANNER_SESSION_SECRET` presence/strength in the Dashboard without sharing secret values.

Provider data-use clearance remains a separate legal/operational gate. Keep provider clearance and connectivity flags default-deny until written permission for the intended hosted ChatGPT-facing use is documented. Render Free's default filesystem is ephemeral; SQLite cooldown state is not guaranteed across restart, spin-down, or redeploy. Automatic rescanning is therefore disabled unless durable storage is explicitly confirmed.

## Release decision

**Exact-head CI green; production readiness is not established. Do not merge or deploy solely because CI passed.** Remaining gates are owner-secret verification, written provider clearance (or keeping providers disabled), deployment-level browser/mobile acceptance, and explicit owner approval followed by read-only production smoke testing.

No Render settings, secrets, provider flags, merge state, or deployment were changed during this verification.
