# SQLite scan-job corruption recovery — exact-head repair record

Date: 2026-12-26

## Scope

This record covers PR #226 on `integration/quarantine-corrupt-scan-db-latest-main-20261226`. No production branch, deployment, provider setting, credential, or database was changed. The project repository is public; no private memory data belongs here.

## Initial exact-head CI evidence

- Initial PR head: `894b458996b60fd674cee81d13204f7ce72e96a3`.
- Actions run `51944580776`: 640 passed, 6 skipped, 8 failed.
- Failures exposed three classes of defect:
  1. Read-only scan-job retrieval and backtest routes required a running worker even when the store was healthy and the test supplied a valid store stub.
  2. The owner-only Binance USD-M Futures research route did not fail closed on corrupt scan-job storage before its upstream call.
  3. The sidecar test treated WAL/SHM files as separate database files.

## Repair commits

- `e32fefa9d3fec5cb8617783687b358ff04d4f1de`: distinguish storage availability from worker availability; only scan-job creation requires a worker; add a storage guard before the direct Futures research upstream call.
- `17fa5ab336016d4b2b95b292f7dce37bab1c7472`: filter WAL/SHM sidecars from the quarantined database-file count.
- The next exact-head run `51961888933` executed tests and reported 652 passed, 6 skipped, 3 failed. Remaining issues were:
  - test adapters lacked the optional cooldown-store configuration hook;
  - SQLite can mutate a sidecar while detecting database corruption, so tests must assert that the sidecar evidence was moved, not that its pre-open bytes are unchanged.

## Latest patch state

- `2cc730ddebc3458946b609b2585aec910f8cc1d0`: make cooldown-store hook invocation capability-checked.
- `49bb0bcefc715644caaa6d505b412a0d1b340a14`: assert quarantined WAL/SHM sidecars remain present and original sidecar paths are absent, without asserting their bytes are unchanged.

## Verification status

The latest patch has been committed to the feature branch. No exact-head Actions run has yet appeared for `49bb0bcefc715644caaa6d505b412a0d1b340a14` at the time of this record. Do not mark the repair passed until the full backend suite, frontend regressions, JavaScript syntax check, and PostgreSQL migration workflow complete on the exact head.

## Safety properties retained

- Only the explicitly selected SQLite backend is eligible for quarantine.
- PostgreSQL failures are not treated as SQLite corruption and do not trigger a local fallback.
- The corrupt database and WAL/SHM sidecars are preserved under timestamped quarantine names.
- A fresh schema is created only to keep the application bootable; scanner/research operations remain unavailable pending owner review.
- Scan-job creation requires both a healthy store and a running worker; read-only retrieval/backtesting requires a healthy store but not a worker thread.
- No live exchange request is performed by these tests.
