# PR #249 exact-head and production-boundary audit

Date: 2026-12-27 (UTC)
Repository: `subediujwal/crypto-live-data-network`
PR: #249 — Integrate owner scanner auth, candle integrity, and provider clearance
Branch: `feat/integrated-owner-auth-provider-candle-20261226`

## Exact GitHub state inspected

- PR state: open, draft, unmerged; GitHub reports mergeable.
- Head at audit start: `31457e9b5c2b8e2c55c376b361979a0463028a3b`.
- Base branch: `main`.
- Exact-head check runs: both `test` workflows and the `migrate` workflow completed successfully (run IDs `52019638991`, `52019644814`, and `52019644817` respectively).
- Commit status endpoint returned `pending` with no status contexts; the three completed Actions check-runs above are the substantive checks observed.
- The recorded PR review submissions are comments, not approvals or change requests. The one provider-gate concern was explicitly withdrawn by its reviewer after confirming the shared cache intentionally requires clearance for every possible contributing venue.

## What the CI result establishes

The successful checks establish that the configured repository test and migration workflows passed on the inspected PR head. The PR includes the owner-session middleware and route matrix, provider data-use default-deny gates, candle-integrity validation, Spot/Futures result separation, public-mode request-budget coverage, and the scanner UI handling for HTTP 451. The PR description records 711 backend tests passed (6 skipped, 5 warnings) and 53 frontend market-data tests passed on its earlier full code/test checkpoint; later exact-head Actions runs are green.

CI does not establish live Render behavior, provider permission, market-data availability, or production scan freshness.

## Read-only Render state

The configured Render service is `crypto-live-data-network-api` (`srv-dcme15bl550s738dak50`).

- Plan: Free; region: Singapore.
- Repository: this authoritative repository; configured branch: `main`.
- Auto-deploy: disabled.
- Service is not suspended.
- Latest listed live deployment: `e7a615ebee5a96481fd45292fd3000b4cf2aff2d` (2026-12-26).
- Therefore PR #249 is not deployed. Its successful CI does not change production.
- Service metadata exposes only environment-variable names in its direct listing, not secret values; inherited environment-group values are not included. The owner must verify `SCANNER_OWNER_PASSWORD` and `SCANNER_SESSION_SECRET` in the Render Dashboard. No secret values were read or changed.

## Release blockers / owner actions

1. Configure and verify strong `SCANNER_OWNER_PASSWORD` and `SCANNER_SESSION_SECRET` using Render's secret manager before enabling the owner-session workflow.
2. Keep every provider data-use clearance flag disabled until written permission explicitly covers the hosted, ChatGPT-facing use. Technical API availability and non-commercial intent are not permission.
3. Keep Binance and Bybit connectivity separate from clearance; do not turn on a provider merely to make scans pass.
4. The service runs on Render Free with ephemeral filesystem behavior; SQLite-backed cooldown persistence must not be represented as guaranteed across restart, spin-down, or redeploy.
5. Browser/mobile expiry, logout, and re-login acceptance remains a deployment-level test gap.
6. After the owner completes the prerequisites and explicitly approves a rollout, perform a read-only authenticated production acceptance test: owner login/session, anonymous denial, provider policy response, candle count/completeness/finality, same-venue recent-trade reference, timestamp freshness, and re-authentication. Do not claim scanner readiness until the actual responses pass.

## Current release decision

**Not production-ready / do not merge or deploy as part of this audit.** The repository's exact-head CI is green, but the outstanding owner-secret, written provider-clearance, and authenticated production acceptance requirements are external prerequisites. No Render setting, secret, provider flag, deployment, merge, or trading action was changed. The production service remains on its existing `main` deployment.

## Evidence links

- PR #249: https://github.com/subediujwal/crypto-live-data-network/pull/249
- Tests run: https://github.com/subediujwal/crypto-live-data-network/actions/runs/52019644814
- Additional Tests run: https://github.com/subediujwal/crypto-live-data-network/actions/runs/52019638991
- PostgreSQL migration run: https://github.com/subediujwal/crypto-live-data-network/actions/runs/52019644817
- Render service: https://dashboard.render.com/web/srv-dcme15bl550s738dak50


## Follow-up handoff verification — exact head aaaf46f (2026-12-27)

A read-only exact-head review followed the additional technical handoff findings. PR #249 head `aaaf46f6589d2c8f5063c9e814ae529bb026b938` remains open, draft, unmerged, and mergeable.

- Tests workflow [52025064348](https://github.com/subediujwal/crypto-live-data-network/actions/runs/52025064348): success — 722 backend tests passed, 6 skipped, 5 warnings; 55 frontend market-data tests passed; JavaScript syntax and coin-comparison regressions passed.
- PostgreSQL migration workflow [52025064391](https://github.com/subediujwal/crypto-live-data-network/actions/runs/52025064391): success — migrations 1 and 2 applied; 48 storage/migration/outage/concurrency tests passed; schema, constraints and idempotent rerun passed.

The follow-up fixes include failed-login-only accounting with atomic concurrency control, explicit shared-proxy rate-limit limitation, a durable-cooldown signal that stops the browser auto-loop on Render Free's unconfirmed ephemeral SQLite storage, strict exchange-time candle finality regressions, and a local-development-only HTTP cookie exception while production cookies remain Secure.

The release boundary is unchanged: PR #249 is not deployed. Render Free's ephemeral filesystem does not provide guaranteed SQLite cooldown persistence; provider clearance flags must remain false until written permission is documented; owner-session secret presence/strength must be verified in Render (including linked environment groups) without sharing values; browser/mobile production acceptance and an explicit owner-approved rollout remain outstanding. No Render setting, secret, provider flag, merge, or deployment was changed.


## 2026-12-27 — Superseding deployment result

The earlier “not production-ready / do not merge or deploy” decision above was written before the owner explicitly authorized merge and deployment. It is superseded by the following verified release record:

- PR #249 was marked ready and squash-merged. Merge commit: `d9e4979a7b241d9bd3fe170da0da7630ca129727`.
- Render deploy `dep-dco4u3rtqb8s73enbdvg` for that exact commit reached **live**; build succeeded.
- Production logs confirm app startup complete, listener on `0.0.0.0:10000`, `GET /api/v1/health` returned 200, and `GET /` returned 200. No error-level Render logs were returned for the deployment window.
- Render auto-deploy remains disabled. No secrets, provider flags, service plan, or connectivity settings were changed.
- Direct environment key listing does not show `SCANNER_OWNER_PASSWORD` or `SCANNER_SESSION_SECRET`; linked environment-group values are omitted from this listing. Their presence/strength is therefore **unverified**, not proven absent. The owner must check the service and linked groups in Render Dashboard without sharing values.
- Provider data-use clearance remains default-deny, and Binance/Bybit must not be enabled without written permission for the hosted ChatGPT-facing use.
- Render Free's ephemeral filesystem does not guarantee SQLite cooldown durability. The scanner auto-loop remains disabled unless durable storage is explicitly confirmed.
- This is a successful application deployment and basic health smoke test, **not** proof of authenticated scanner readiness, provider permission, or live market-data quality. Full owner login, browser/mobile expiry/re-login, anonymous-denial, and live-provider acceptance remain open.

Dashboard: https://dashboard.render.com/web/srv-dcme15bl550s738dak50  
Service: https://crypto-live-data-network-api.onrender.com  
Deploy: `dep-dco4u3rtqb8s73enbdvg`
