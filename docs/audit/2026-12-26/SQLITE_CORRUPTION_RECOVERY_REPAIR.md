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
- Final branch head when this report was written: `241c0c0146ffbb97f4aa8f5be5ece51597cffc42`. Exact-head Actions test run `51962442525` was queued/pending; the migration workflow must also be checked on the final head. Do not claim the latest suite passed until these complete.

## Release status

No merge, production deployment, environment change, provider enablement, live exchange request, paid resource, credential, or order execution was performed. Provider data-use clearance remains unresolved, and no live scanner run is verified. Private AI memory remains blocked until a separate private repository is created by the owner.
