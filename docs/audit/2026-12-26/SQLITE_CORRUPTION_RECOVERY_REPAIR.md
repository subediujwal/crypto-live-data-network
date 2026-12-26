# SQLite scan-job corruption recovery — 2026-12-26

## Scope

Focused repair on `fix/sqlite-corruption-recovery-20261226`, based on the latest main commit `bebb6355be0e75ca32a111a3af92e9c910934be9`. The prior PR #226 branch was based on `57a9756...`, eight commits behind main; it was not reused as the release candidate.

## Changes

- Only SQLite corruption/not-a-database errors are eligible for quarantine. Detection checks SQLite base error codes `SQLITE_CORRUPT` and `SQLITE_NOTADB`, with narrow message fallbacks.
- Generic SQLite I/O errors are re-raised and the original database file remains in place.
- A confirmed corrupt database and existing WAL/SHM sidecars are moved to timestamped quarantine names. A fresh schema is created only to allow the application process to boot; storage-backed scanner/research requests remain unavailable with HTTP 503 pending owner review.
- Read-only storage operations require a healthy store, not a worker thread. New job submission requires both healthy storage and a running worker.
- Direct Binance Spot backtest, USD-M Futures research and scanner cooldown status require healthy storage before provider calls or cooldown claims.
- Both Spot and Futures adapters are configured with the store when they expose the cooldown-store hook.

## CI history

- Old PR #226 initial head: 8 failed, 640 passed, 6 skipped. Failures included worker/store coupling, missing direct research storage guard, and sidecar test assumptions.
- Follow-up old branch: 3 failed, 652 passed, 6 skipped. Remaining failures were optional adapter hook stubs and SQLite mutating sidecar bytes during corruption detection.
- Next old branch head: 1 failed, 655 passed, 6 skipped. The test incorrectly assumed SQLite would not recreate WAL/SHM filenames for the replacement database.
- The new branch starts from current main and includes the fixes plus a regression that generic disk I/O errors do not quarantine files.
- Final verified code/documentation head before the final documentation-only sync: `9a9bf32fa4a87382bf726b2c4e62f8fb9126e743`. Exact-head Actions Tests run `51962536654` passed: 657 backend tests passed, 6 skipped, 5 warnings; 53 coin-comparison regressions passed, 5 warnings; JavaScript syntax and frontend regression steps passed. PostgreSQL migration workflow run `51962438739` passed on code commit `663451952a2a28b10206512b78775afc71bf9a34`; later commits were documentation-only. Draft PR #235 is open and mergeable; stale PRs #197 and #226 were closed as superseded. No merge or deployment occurred.

## Release status

No merge, production deployment, environment change, provider enablement, live exchange request, paid resource, credential, or order execution was performed. Provider data-use clearance remains unresolved, and no live scanner run is verified. Private AI memory remains blocked until a separate private repository is created by the owner.


## PR and disposition

- Draft PR #235: https://github.com/subediujwal/crypto-live-data-network/pull/235
- Superseded stale PR #226 and older duplicate PR #197 were closed after PR #235 was opened.
- Status: code and automated verification complete for this scoped storage-recovery task; awaiting owner review/merge approval. Project-wide release remains blocked by provider-use clearance, private-memory repository prerequisite, live data verification, storage durability and browser/device checks.
