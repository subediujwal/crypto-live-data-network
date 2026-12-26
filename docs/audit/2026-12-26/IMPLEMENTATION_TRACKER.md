# Independent audit implementation tracker

**Audit snapshot:** 26 December 2026  
**Tracking updated:** 26 December 2026  
**Repository:** `subediujwal/crypto-live-data-network`

This tracker records code changes made after the independent audit. CI status refers to GitHub Actions on the listed branch heads, not live production verification.

## Finding status

| Audit finding | Repair PR | Current status | Evidence / limitation |
|---|---:|---|---|
| C1 — research screens hidden | [#177](https://github.com/subediujwal/crypto-live-data-network/pull/177) | CI passed | Restores Futures Research and Whole-Market Scanner visibility selectors; regression test added. |
| C2 — sequential scans lose ticker-ranked markets | [#178](https://github.com/subediujwal/crypto-live-data-network/pull/178) | CI passed | Ticker freshness is snapshotted once at ranking; 100-second simulated scan regression test added. |
| H1 — candle boundary drops two bars | [#179](https://github.com/subediujwal/crypto-live-data-network/pull/179) | CI passed | Requests `candle_limit + 2`; deterministic boundary-crossing fixture retains the full requested closed history. |
| H2 — BTC compared with itself | [#180](https://github.com/subediujwal/crypto-live-data-network/pull/180), [#181](https://github.com/subediujwal/crypto-live-data-network/pull/181) | CI passed | Shared evaluator skips only the mathematically zero self-relative-strength filter; canonical backtest receives symbol identity. Ruleset v2. |
| H3 — stored Futures results never expire | [#182](https://github.com/subediujwal/crypto-live-data-network/pull/182) | CI passed | Current-time candle validation, per-symbol `valid_until_ms`, read-time expiry and legacy fail-closed behavior. |
| H4 — Futures deep links target a hidden section | [#183](https://github.com/subediujwal/crypto-live-data-network/pull/183) | CI passed | Activates the Futures Research view before scrolling/loading. |
| H5 — repeated full checkpoint serialization | [#185](https://github.com/subediujwal/crypto-live-data-network/pull/185) | CI passed | Normalized per-symbol/interval candle rows, interval deltas, restart rehydration, schema v3 migration and 25 terminal-job retention. |
| H6 — inconsistent backtest engines / stop gaps / funding | [#188](https://github.com/subediujwal/crypto-live-data-network/pull/188) | Exact-head CI passed | Canonical USD-M engine accepts optional funding events; legacy Futures engine is deprecated and gap-aware. Exact code-head workflow run 5527 on `c022103fc90493b1733b084b5af5d44fc4e84a4f`: 593 backend tests passed, 45 frontend regressions passed, 53 coin-comparison regressions passed; 5 Python warnings. A later docs-only tracker commit did not change code. Funding-event completeness remains unverified. |
| Spot stop-gap defect | [#187](https://github.com/subediujwal/crypto-live-data-network/pull/187) | CI passed | Spot long stop fills at the worse opening price on a gap through the stop. |
| S1 — repository public visibility | Owner decision | Intentional | Owner confirmed the repository was made public intentionally; no privacy rollback requested. Continue checking for exposed secrets. |
| S2 — unguarded Futures research GET | [#189](https://github.com/subediujwal/crypto-live-data-network/pull/189) | CI passed | Requires private mode and both Futures scan/data-use clearance flags; no-store response. |
| S3 — CSRF on Futures scan POST | [#193](https://github.com/subediujwal/crypto-live-data-network/pull/193) | CI passed | Requires custom X-Requested-With header and allowlisted Origin; CORS allows the required preflight header. |
| S4 — failed logins not rate-limited | [#194](https://github.com/subediujwal/crypto-live-data-network/pull/194) | Fresh exact-head CI passed (run 51942443100) | Five failed Basic-auth attempts per IP per 60 seconds, then 429/Retry-After; successful auth clears the bucket. |
| S5 — CORS documentation mismatch | [#193](https://github.com/subediujwal/crypto-live-data-network/pull/193) | CI passed | Documents allowlisted POST origins, X-Requested-With preflight and credentials disabled. |
| M3 — provider cooldown lost on process restart | [#195](https://github.com/subediujwal/crypto-live-data-network/pull/195) | Fresh exact-head CI passed (PR #222; runs 51943207922 and 51943317905) | Cooldown deadlines persist in the selected SQLite/PostgreSQL scan-job backend and are reloaded before requests; production durability still requires an approved persistent DB. |
| M2 — worker thread can die on SQLite errors | [#196](https://github.com/subediujwal/crypto-live-data-network/pull/196) | Fresh exact-head CI passed (PR #223; runs 51943639045 and 51943639046) | Recovery/claim/heartbeat store errors are logged and retried with bounded backoff; persistent DB corruption is separate. |
| M1 — corrupt scan DB can prevent app startup | [#197](https://github.com/subediujwal/crypto-live-data-network/pull/197) | CI pending | Quarantines corrupt SQLite/WAL/SHM files, creates a fresh DB so the app can boot, and leaves scanner/research routes disabled with 503 pending owner review. |

## Archive and branch housekeeping

- [#176](https://github.com/subediujwal/crypto-live-data-network/pull/176) contains the full independent audit, index and three reproduction scripts. It remains an unmerged documentation PR.
- [#184](https://github.com/subediujwal/crypto-live-data-network/pull/184) was closed as superseded by #185 after branch filters prevented its test workflow from running.
- The empty compact-checkpoint recovery fix from #186 and its regression test are now included directly in #188; #188 targets #185. Keep #186 open only until the consolidated #188 exact-head CI verifies both changes, then close #186 as superseded to avoid duplicate application.
- The repair PRs are intentionally stacked to keep fixes reviewable and avoid importing the full dashboard branch in one step.

## Verification boundaries

- The CI tests use deterministic fixtures and simulated exchange responses. A passing CI run does not establish live Binance provider reliability.
- No live Render website verification, real Binance scan, full historical-market backtest, or production deployment is claimed here.
- The repository's default `main` branch has not been changed by these unmerged PRs.
- No order execution or automatic trading has been introduced.
- Do not merge/deploy the stack until PR dependencies are reconciled against current `main`, all exact-head CI checks pass, and the required data-use clearance and live verification are complete.
