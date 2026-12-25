# PR #129 Test Repair and CI Trigger Audit — 2026-12-26

## Scope and branch state

- Repository: `subediujwal/crypto-live-data-network` (private; authoritative project repository).
- Repair branch: `fix/pr121-test-failures`.
- Draft PR #129: https://github.com/subediujwal/crypto-live-data-network/pull/129.
- Parent draft PR #121: https://github.com/subediujwal/crypto-live-data-network/pull/121.
- PR #129 remains targeted at the #121 feature branch, not `main`; neither PR was merged.
- Repair branch head after changes: `52c671fdf9576425ca34db29c17aa9d3e2f86a3f`.

## Source and test changes

1. `app/exchanges/binance.py`: when an HTTP 418/451 response omits Retry-After, the raised `ExchangeDataError` now reports the conservative cooldown duration already applied to the shared adapter gate. The server-provided Retry-After is retained when present. This does not make another request or bypass the restriction.
2. `scripts/publish_hourly_research.py`: append the repository root to `sys.path` before importing `app.analysis.candles`, fixing the direct workflow invocation `python scripts/publish_hourly_research.py` where Python otherwise places only the scripts directory on the initial import path.
3. `tests/test_binance_adapter.py`: added parameterized HTTPError regressions for 418 and 451 with no Retry-After header. They assert the default applied delay (259200 seconds and 300 seconds respectively) and that a second endpoint call is rejected by the shared cooldown without a second upstream HTTP call.
4. `tests/test_hourly_research_publisher.py`: added a subprocess test invoking the publisher by absolute script path from a temporary working directory using `--help`; this checks import/startup only and makes no market-data request.
5. `tests/test_hourly_research_publisher.py`: latest outage-history timestamp fixture now expects the newest completed archive report timestamp to remain the last complete/successful timestamp while `last-successful.json` itself remains unchanged.
6. `.github/workflows/tests.yml`: add `fix/**` to push branch filters and pull-request base filters. PR #129's `fix/**` branch and `fix/**` base were previously outside the workflow trigger coverage.

Commits in this continuation:
- `c1a5e420ac105a8cdc4ba1d7789c591adb393b46` — Binance default cooldown regression.
- `47ab20f8bf50751363596f5fee53fc39b52c6486` — publisher direct-script import regression.
- `52c671fdf9576425ca34db29c17aa9d3e2f86a3f` — CI trigger filters.

## Verification evidence

The push and pull-request workflows both triggered for exact head `52c671fdf9576425ca34db29c17aa9d3e2f86a3f`:

| Event | Run | Job | Observed result |
|---|---:|---:|---|
| push | 51837427735 | 160260101144 | failure before steps; `steps=null`; no logs |
| pull_request | 51837433152 | 160260117892 | failure before steps; `steps=null`; no logs |

No checkout, dependency installation, JavaScript syntax check, pytest or Node test command ran. These runs do not establish source test pass or test failure. The exact-head automated suite is **BLOCKED / NOT VERIFIED**.

The PR author's earlier local run used Python 3.13 without FastAPI: 233 passed / 1 failed, with 10 test modules not imported. The timestamp assertion was subsequently adjusted and not rerun. This is partial prior evidence only and not a complete run on the current head.

## Unresolved blockers and next steps

1. Restore a no-cost GitHub Actions runner allocation or arrange an owner-authorized local checkout/runtime; do not enable paid usage or upgrade.
2. Run the exact-head complete workflow on the current repair branch: `pip install -e ".[dev]"`, `node --check app/web/app.js`, `pytest -q`, and `node --test tests/frontend_market_data.test.cjs`.
3. Review #129 changes and reconcile them into #121 only after test evidence is available; then retest the resulting #121 head. Do not merge either branch into main as part of this task.
4. Independently verify allowed live market evidence for all five symbols and required timeframes from a permitted venue. Historical Binance 418 owner evidence is not a current probe; Bybit permission and fresh same-venue candle/trade coverage remain unverified.
5. Verify a real scheduled research publication on default branch after review/approval. Cron declared on a feature branch is not an active production schedule.
6. Keep Issue #120 open until end-to-end acceptance criteria pass.

## Production and safety

- Render live deployment recorded on 2026-12-25 remains commit `f36c456d9daba2ee373a981953fba6f6c0f85a5e`, deploy `dep-dcn6puks728c73dd8d2g`; auto-deploy remains disabled.
- No deployment, production setting change, PR merge, paid service, key, token, password, exchange credential or trade was created or used.
- The old `subediujwal/New-research` project was not inspected or modified.
