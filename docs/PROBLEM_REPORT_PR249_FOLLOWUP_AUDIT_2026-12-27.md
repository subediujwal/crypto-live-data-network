# PR #249 follow-up audit and corrective work

Date: 2026-12-27  
Repository: `subediujwal/crypto-live-data-network`  
Branch: `feat/integrated-owner-auth-provider-candle-20261226`  
Pull request: #249 (open, draft; not merged)

## Scope

This follow-up evaluates the additional findings supplied from the Claude audit record. The external artifact itself was not used as a source of code; each finding below was checked against the PR branch.

## Findings and changes

### 1. Spot scan result retrieval incorrectly required Futures clearance

**Confirmed.** The provider response middleware required both `binance` and `binance_futures` for `GET /api/v1/scanner/latest` and `GET /api/v1/scanner/scans/{scan_id}/result`. This meant a Spot job could be created under Spot clearance and then fail when the result was fetched.

**Changed.** Removed the combined provider requirement from these two generic result routes. The handler now inspects the saved job's `scanner_type` and checks only its corresponding clearance: Spot uses `binance`; USD-M Futures uses `binance_futures`. Unknown scanner types fail closed with HTTP 503. Missing venue clearance returns HTTP 451 and states that no upstream request was made.

**Tests added.** A TestClient integration test covers latest-job and result retrieval with Spot clearance enabled and Futures clearance disabled. A focused helper test verifies Futures remains independently blocked.

### 2. Scan request budgets were disabled in public dashboard mode

**Confirmed.** `GlobalRequestBudgetMiddleware._rule_for` skipped every rule marked `private_only` whenever `APP_ACCESS_MODE=public`. The durable Spot and Futures scanner POST budgets, as well as the market-universe scan/analyze POST budgets, had that flag. This created a gap exactly in the intended public-dashboard + owner-session configuration.

**Changed.** Removed `private_only` from those four POST budget rules. The owner-session middleware still authenticates protected requests; the budget now applies independently of the dashboard access mode. Current limits remain Spot durable scan 5/300 seconds, Futures durable scan 2/300 seconds, universe scan 10/60 seconds, and universe analyze 2/300 seconds. The budgets are process-local and shared across visitors on one instance.

**Tests updated.** Assertions now require these budgets to match in both public and private modes, including separate Spot and Futures buckets.

### 3. Automatic scan loop retried after provider policy denial

**Confirmed.** The scanner start handler stopped its loop for 401/403/404/503, but not HTTP 451. A provider data-use denial could therefore lead to another automatic attempt after the generic one-minute delay.

**Changed.** HTTP 451 now stops the automatic loop. The start handler also uses the shared scanner error presenter instead of mapping every 404 to “PRIVATE MODE REQUIRED”; it displays the corresponding explanatory message and makes no scan-coverage claim.

**Tests added.** Frontend regression test verifies the actual start handler uses the shared presenter, no longer hardcodes the old private-mode label, and stops on 451.

### 4. Concurrent owner-login guesses could pass the rate-limit check

**Confirmed.** The old implementation checked the failed-attempt bucket under a lock but recorded a failed password only after verification. Concurrent requests could all pass the check before any failure was recorded.

**Changed.** Login attempts are now reserved atomically inside the rate-limit lock before password verification. This closes the same-process concurrent-check race. The bucket is named for attempts rather than failures and successful login no longer clears concurrent reservations.

**Test added.** A 24-thread regression test verifies exactly five attempts can reserve a slot in the 60-second window and all additional simultaneous attempts are throttled.

**Remaining limitation.** This limiter is still in-memory and process-local. It resets on process restart and is not shared across multiple app instances. The request identity currently uses the ASGI client address; its behavior behind Render's proxy still needs deployment-level verification. This change is not a distributed brute-force defense.

## Verification status

- Exact-head GitHub Actions run for commit `726733b7145618698bc5dcba6ae8b8343cb6e4a2` passed: Tests run `52015623802` (workflow #6390) and PostgreSQL migration run `52015623818` (workflow #303). The test workflow passed JavaScript syntax, coin-comparison regressions, backend tests, and frontend market-data regressions. The migration workflow passed migration application, SQLite/PostgreSQL outage and concurrency tests, schema/constraint verification, and idempotent rerun.
- One earlier frontend workflow attempt failed because the newly added test used an incorrect end-of-handler boundary. That was a test-fixture defect, corrected in commit `726733b7145618698bc5dcba6ae8b8343cb6e4a2`; the exact-head frontend suite then passed.
- The separate Claude cut-down run reported 122 tests failing, with FastAPI unavailable and only 52 frontend tests executed. That run is not a full repository test result and does not establish 122 product defects; the repository's full CI backend and frontend suites passed at the exact code head above.
- No local test run is claimed in this report.
- No production API smoke test was performed as part of this follow-up.
- The PR remains draft and unmerged.

## Release blockers that remain

1. Do not merge until exact-head backend/frontend and PostgreSQL migration workflows pass and the route/auth/provider policy receives final review.
2. Owner must configure strong `SCANNER_OWNER_PASSWORD` and `SCANNER_SESSION_SECRET` in Render through the approved secret-management path. No secrets were created or changed here.
3. Provider data-use clearance and provider enablement remain independent and default-deny. No provider flags were enabled.
4. Perform an owner-authenticated, read-only Spot scanner smoke test only after the owner secrets and written provider permission are in place.
5. Verify Render Free storage behavior; local SQLite state and cooldowns may be lost on restart/spin-down.
6. Browser/mobile expiry, logout, and owner re-login acceptance testing remains outstanding.

No merge, production deployment, Render configuration change, secret change, provider permission change, or live provider scan was performed.

## Verification addendum — 2026-12-27

The follow-up frontend authentication retry regression test was corrected and committed at `023f8e2af357f25ec8106c360450cf3128b1849e`. It exercises expired owner-session recovery for both protected GET and POST requests, including same-origin credentials and exactly one retry after a successful owner login.

Both workflows completed successfully on this exact PR head:
- Tests run `52017357506`: JavaScript syntax, coin-comparison regressions, backend tests, and frontend market-data regressions all passed.
- PostgreSQL scan-job migrations run `52017357380`: migration application, SQLite/PostgreSQL outage and concurrency tests, schema/constraint verification, and idempotent rerun all passed.

This supersedes the earlier exact-head CI references above for the current PR head. It does not resolve the release blockers: no production API smoke test, owner-secret configuration verification, provider-use clearance, browser/mobile acceptance test, merge, or deployment has occurred. PR #249 remains draft and unmerged.

## Render deployment comparison — 2026-12-27

Read-only inspection of the configured Render web service `crypto-live-data-network-api` found:
- Service plan is Free; configured deployment branch is `main`; auto-deploy is disabled.
- Latest listed live deployment is commit `e7a615ebee5a96481fd45292fd3000b4cf2aff2d`, deployed successfully at `2026-12-26T17:05:10Z`.
- The current PR #249 head (at the time of this check, `7abb55cf0e46d5a6b965f711d71c4e5c59f97d07`) is not the deployed commit and is not configured as the Render service's deployment branch.
- The service's directly listed environment-variable names were `APP_ACCESS_MODE`, `APP_ACCESS_PASSWORD`, `APP_ACCESS_USERNAME`, `BINANCE_DATA_ACCESS_ENABLED`, and `UNIVERSE_SCAN_BINANCE_ENABLED`. The Render listing explicitly excludes variables inherited from linked environment groups; therefore this output does not prove whether the owner secrets exist in a linked group. `SCANNER_OWNER_PASSWORD` and `SCANNER_SESSION_SECRET` were not visible in the direct list and require owner confirmation in the Dashboard.
- Historical app logs contained successful `GET /api/v1/health` responses on 2026-12-26 around 22:23–22:25 UTC. This is historical liveness evidence only, not a current smoke test and not evidence that any scanner/provider route works.
- A subsequent filtered log query failed because Render's log retrieval service returned HTTP 503; no scanner route result was inferred from that failed query.

### Release consequence

Do not treat PR #249 CI success as production rollout. The production service still runs `main`, and no deployment or environment change was made. Before a controlled rollout, the owner must confirm the owner-session secrets (including any linked environment group), verify provider permission and enablement independently, and approve the rollout explicitly. After an approved rollout, run authenticated read-only acceptance checks and verify source freshness/candle coverage before declaring scanner readiness.

## Exact-head verification after Render audit documentation

The Render deployment comparison above was committed at `f07612f10cac95f12ecf529ca16fc0a4183eb9ad`. The exact-head Tests workflow `52018492190` completed successfully, including JavaScript syntax, coin-comparison regressions, the full backend test step, and frontend market-data regressions. No application code or migration files changed in that documentation-only commit. The previously passing PostgreSQL migration workflow `52017357380` remains the latest migration verification for the unchanged migration set.

The PR remains open and draft. No merge or deployment was initiated.

## Pull-request review disposition — 2026-12-27

A fresh review-state inspection of PR #249 found no inline review threads (resolved or unresolved) and no pending review threads. The two recorded review submissions are comments rather than approval or change requests. One raised a possible over-broad provider-clearance gate for shared research-summary routes; the same reviewer then explicitly withdrew that concern after confirming that the shared cache is intentionally guarded for every venue that could contribute. Retain the conservative Binance-and-Bybit clearance requirement for that shared cache unless the cache is separated by venue and tests prove that cross-venue entries cannot be served.

PR #249 remains open and draft. GitHub reports the current head as mergeable with a clean merge state. These repository metadata checks do not constitute an independent security approval or owner authorization to merge.

## Current verification boundary

The exact PR head `5a696ae31851c72ca286e11f609998e27202c77d` has successful Tests and PostgreSQL scan-job migration workflows. The Render service remains configured to deploy `main`, with auto-deploy disabled; the latest listed live deployment is still `e7a615ebee5a96481fd45292fd3000b4cf2aff2d`. No authenticated production scanner result has been collected for this PR head. In particular, CI success must not be presented as proof that Binance HTTP 418 recovery, provider clearance, candle completeness, or source freshness is fixed in production.

No code, secret, provider flag, Render setting, deployment, merge, or PR draft state was changed during this review-state check.


## Follow-up review of technical handoff (2026-12-27)

- **P1/P7 — fixed in this branch:** owner login throttling now checks without reserving an attempt, records only incorrect passwords, and clears the bucket after successful authentication. Regression coverage requires six correct-password logins in one window to succeed and serializes concurrent failed attempts. Exact-head CI passed on `aaaf46f6589d2c8f5063c9e814ae529bb026b938` (Tests `52025064348`; PostgreSQL migrations `52025064391`).
- **P2 — documented limitation, not silently “fixed”:** both login and legacy Basic-auth throttles use the ASGI client address. Behind Render's reverse proxy this may be a shared proxy address. Arbitrary forwarded headers remain untrusted; do not claim per-visitor rate limiting. A trusted proxy chain and distributed limiter remain follow-up work.
- **P3 — auto-loop safety improved:** the cooldown API reports whether persistence is confirmed durable. SQLite is not treated as durable by default; PostgreSQL is, or an owner may explicitly confirm that the SQLite path is on persistent storage. The browser stops automatic rescanning when durability is not confirmed. This does not make the Render Free filesystem durable.
- **P4 — current research-summary call site enforces exchange-time finality:** after continuity validation, it compares every candle's `is_closed` value with the source server-time boundary (Binance close must be strictly before server time; Bybit's exclusive boundary may equal server time), then checks latest completed-candle age. Added parameterized regressions proving Binance candles with close time equal to, or 1 ms after, server time are excluded from the 1h analysis window. The only `continuity_error` call in the audited main API path is this validator; no Futures call site uses this helper. The separate technical scanner also requires exchange completion metadata. A broader repo-wide static search remains a final audit item.
- **P5 — fixed in this branch:** the owner-session cookie remains Secure in production, including behind TLS-terminating proxies; only explicit `APP_ENV=development` on an HTTP local origin may omit Secure. Added a localhost HTTP regression test. HTTPS tests continue to assert Secure.
- **P6 — documented/deferred low priority:** cookie path remains `/api/v1/` because privileged routes span multiple API families; this is broader than scanner-only paths but HttpOnly and SameSite=Strict remain enabled.

No production settings, secrets, provider flags, merge state, or deployment were changed.


## Exact-head CI confirmation — 2026-12-27

- PR head `aaaf46f6589d2c8f5063c9e814ae529bb026b938`.
- Tests run `52025064348`: success — 722 passed, 6 skipped, 5 warnings; frontend market-data suite 55 passed, 0 failed; JavaScript syntax and coin-comparison regressions passed.
- PostgreSQL migration run `52025064391`: success — migrations applied, 48 storage/migration/concurrency tests passed, schema/constraints and idempotent rerun passed.
- This verifies code and migration tests only. No live-provider or production scanner verification is claimed.
- PR #249 remains draft and unmerged. No production settings, secrets, provider flags, or deployment were changed.
