# Futures scanner PR stack consolidation — 2026-12-26

## Main-branch evidence

Current main already contains:
- `app/analysis/binance_futures_candle_scanner.py` (31,259 chars; byte-identical to PR #199 branch).
- `app/analysis/futures_scan_job.py` and `app/analysis/futures_scan_signal_pipeline.py` (both byte-identical to PR #199 branch).
- `app/analysis/futures_signal_eligibility.py` (byte-identical to PR #199 branch).
- Private asynchronous Futures job route `POST /api/v1/scanner/futures/scan`, bounded pair-count/request-weight budget, idempotency, status/result routes, and tests for 1/50/100 pair budgets.
- Dashboard panel `#futures-market-scanner`, top-50/top-100 controls, BUY/SELL/WAIT/unavailable result rendering, freshness/coverage display, and chart links that open a new tab with the selected symbol loaded in the Futures research workspace.
- Active research backtest `app/analysis/usdm_futures_backtest.py`, UI backtest control and tests for point-in-time signals, continuous OOS positions, fee/slippage-aware sizing, stop-gap fills and funding provenance.

## Superseded PR disposition

- #160 closed: its synchronous duplicate scanner and separate endpoint were superseded by the durable async Futures job pipeline; its candidate chart intent is covered by current new-tab Futures research deep links. Its branch was 244 commits behind current main.
- #170 closed: Futures dashboard panel is already in main, with more functionality than the old branch.
- #171 closed: older backtester copy superseded by active main engine.
- #172 closed: modifies legacy `futures_walk_forward_backtest.py`; current API/dashboard use `usdm_futures_backtest.py` and point-in-time indicator calculation. The legacy module is not active in the product path.
- #175 closed: older canonical backtester copy superseded by main's richer active engine.
- #199 closed: core scanner/eligibility/pipeline/backtester files are byte-identical to main; request-weight formula and tests are already present on main.

All six were closed with explanatory comments. No code from these stale branches was merged.

## Remaining product gap found

The Spot scanner already has one-click continuous repeat. The Futures panel on main previously queued only one scan per click. This does not match the owner's requested continuous Futures workflow.

## Feature branch implementation

Branch: `feat/usdm-futures-continuous-scan-20261226`, based on PR #235's SQLite-recovery branch. It is a stacked, unmerged feature.

- Adds private/data-use-gated `GET /api/v1/scanner/futures/cooldown` reading persisted provider key `binance_futures`; it makes no upstream call.
- Futures dashboard Start enables a browser-session repeat loop; Stop halts future jobs but does not cancel the active job.
- Before queueing and after each completed job, the UI reads persisted cooldown. It waits remaining cooldown + 60 seconds; with no active cooldown, it waits 60 seconds.
- A 429 honours Retry-After plus 60 seconds. Disabled gates, storage/cooldown errors, failed/cancelled jobs and polling timeouts stop the loop. No auto-start occurs on page load.
- Existing `X-Requested-With: XMLHttpRequest` header was already present in the browser POST helper. The server's CSRF check previously rejected exact same-origin Origin values unless they were also in the external CORS allowlist. It now accepts an exact same-origin match and continues rejecting unlisted cross-origin and cross-site requests.

## Verification

Exact latest code head before documentation-only sync: `80054471c01b1ba57505741be4113e77e557d396`.

- Actions Tests run `51964246803`: PASS — 663 backend passed, 6 skipped, 5 warnings; 53 coin-comparison passed, 5 warnings; 46 frontend tests passed; JS syntax passed.
- PostgreSQL migration run `51963895259`: PASS on code commit `4917f8717a26f2869d185ca904dbbc3ab4af2faf`; no schema changes were made in this feature.

## Safety and blockers

No merge/deploy, provider flag change, live Binance request, paid resource, secret or order execution. Futures flags remain disabled by default. Provider-use/hosting clearance remains unresolved. The branch is stacked on PR #235 and must not be merged before that prerequisite is approved. Current Render Free local filesystem remains ephemeral, so durable scan history is a separate release blocker.

The repository is intentionally public per owner instruction. The inspected `.env.example` contains only a placeholder; `.gitignore` excludes `.env` and SQLite runtime files. The GitHub secret-scanning alerts endpoint was not available through the connected GitHub tool, so platform secret-scanning status is unverified.


## Final loop constraints

- Stop-before-queue race is covered: if Stop is pressed while cooldown lookup is in flight, no new scan job is submitted.
- The loop is browser-session-only; closing/reloading the tab ends it. It is not a background scheduler.
- Render Free local SQLite is ephemeral and can lose persisted cooldown/job history on restart or spin-down. Durable storage remains a release blocker for restart-safe continuous operation.


## PR #236 disposition — 2026-12-26

- Draft PR #236 is open and confirmed mergeable against its base branch: https://github.com/subediujwal/crypto-live-data-network/pull/236.
- PR #236 is intentionally stacked on draft PR #235; it must not be retargeted/merged to main until #235 is owner-approved and merged. A dependency comment was added to PR #235.
- Neither PR is merged. No production deploy or provider enablement occurred.


## Final stacked PR verification — 2026-12-26

- PR #236 is open, draft and mergeable against the PR #235 feature branch: https://github.com/subediujwal/crypto-live-data-network/pull/236. It depends on PR #235 and must not be merged directly to main first.
- Exact branch head before this documentation-only sync: `641cbecc561eae5089eb913f15edfdd526aa9274`.
- Actions Tests run `51964547424`: PASS — 663 backend passed, 6 skipped, 5 warnings; 53 coin-comparison passed, 5 warnings; 46 frontend tests passed; JS syntax passed.
- Futures backtest/scanner API integration run `51964547391`: PASS — 54 focused tests passed and the complete 663-test backend suite passed.
- PostgreSQL scan-job migration run `51964547501`: PASS — migrations, SQLite/PostgreSQL outage/concurrency checks, schema constraints and idempotent rerun all passed.
- No code changes after `641cbecc...` are planned in this session; this sync is documentation-only. No merge/deploy/provider enablement/live exchange request occurred.
