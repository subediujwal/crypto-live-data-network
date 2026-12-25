# Dynamic all-market scanner implementation audit — 2026-12-25

## Scope

First implementation slice on `feat/dynamic-all-market-signal-scanner-20261225`: discover eligible Binance Spot USDT markets from public exchange metadata.

## Changes

- `app/exchanges/binance.py`: `get_exchange_info()` fetches public `/api/v3/exchangeInfo` through the adapter's shared serialized request/cooldown gate. It returns source URL and receipt time; it does not claim live market freshness.
- `app/scanner/universe.py`: pure filter for `TRADING`, USDT-quoted, Spot-permitted markets. It rejects malformed records, duplicate symbols, invalid symbols, inactive markets, non-USDT pairs, Spot-restricted markets, missing base assets and known leveraged-token suffixes with reason codes.
- `app/main.py`: `GET /api/v1/scanner/binance-spot/universe` returns eligible/excluded symbols and counts, source provenance and 60-second process-local cache metadata. Provider errors are surfaced as Binance errors; there is no fallback to another venue.
- Tests added in `tests/test_binance_universe.py`, `tests/test_binance_adapter.py` and `tests/test_app_features.py`.
- README and design doc updated.

## Correctness and security review

- Uses unauthenticated public market metadata only; no credentials or account endpoints.
- Does not fetch prices, candles, trades, or create BUY/SELL/HOLD results.
- `live_verified=false` is explicit because listing metadata is not market-event freshness evidence.
- Uses Binance adapter's existing shared request lock and cooldown.
- Cache is process-local, 60 seconds, and not durable across process restarts or multiple instances.
- Leveraged-token suffix exclusion is heuristic and may need provider-supported classification review.
- Response size scales with the number of eligible and excluded markets; API request budget should be considered before exposing frequent client polling.

## Verification

- Tests authored; not executed in this environment.
- A shallow git clone attempt failed because DNS could not resolve `github.com`.
- Recent GitHub Actions runs for the migration branch failed before runner allocation (runner ID 0 and zero steps). Scanner-branch exact-head CI must be checked separately.
- No live production endpoint check, browser test, merge or deployment was performed.

## Remaining work

1. Verify imports, formatting, type/syntax and test execution on exact branch head.
2. Add a provider response fixture reflecting current Binance exchangeInfo shape and test all edge cases.
3. Add bounded 24-hour ticker retrieval/screening with per-symbol data quality and no false freshness claims.
4. Implement restart-safe batch checkpoints and coverage/status accounting before multi-timeframe signal work.
5. Integrate scanner output into UI only after API contracts and real provider behavior are verified.
6. Keep production deployment gated by explicit owner approval.


## Exact-head CI follow-up

Draft PR #103 was opened at head `cfd482766cd8303dac003f3e540331d7c472c15f`. Actions run `51775885864` concluded failure approximately eight seconds after start. Its run metadata was retrievable, but the job-detail endpoint returned 404, so runner allocation and step execution could not be independently confirmed. No test output was available. Test status remains NOT VERIFIED. The PR discussion comment `8064380082` records the blocker. Do not merge or deploy until the exact head is tested and reviewed.

Latest PR #103 head after documentation updates: `4ecc71865fd755d9147b16f24ce04f7ee95a3632`. The recorded CI run `51775885864` targeted the preceding code head `cfd482766cd8303dac003f3e540331d7c472c15f`; no exact-latest-head run was observed after docs-only commits. Latest-head verification remains NOT VERIFIED.


## All-market screening and resumable research implementation — 2026-12-25

### Added code
- `app/exchanges/binance.py`: `get_all_24h_stats()` fetches Binance's venue-wide public `/api/v3/ticker/24hr` response once, validates individual ticker fields, rejects malformed and duplicate rows, and preserves source/receipt metadata. These rolling 24-hour statistics are explicitly `live_verified=false`.
- `app/main.py`: `GET /api/v1/scanner/binance-spot/screen` dynamically discovers the eligible Spot/USDT universe, joins the ticker snapshot, records missing ticker rows, and ranks matched markets by 24-hour quote volume. The response exposes eligible, screened, unavailable, excluded, and pending-detail counts.
- `app/main.py`: `GET /api/v1/scanner/binance-spot/research-batch` runs the existing strict three-timeframe research on a bounded slice (1–3 symbols), returns a caller-managed offset cursor, and reports complete evidence separately from incomplete HOLD reports and provider-unavailable cases. A HOLD with complete candles and a fresh verified trade counts as complete research; a HOLD with missing evidence does not.
- Added adapter and API tests for ticker normalization, all-market coverage, quote-volume ranking, missing ticker rows, cursor progression, batch bounds and unavailable providers.
- Updated README and scanner design.

### Important limitations
- This is still an API implementation, not a completed user-facing scanner. Homepage/UI integration and automated iteration through every batch are not implemented yet.
- The offset cursor is stateless and must be stored by the caller. No durable server-side checkpoint or aggregate multi-request scan-run record exists.
- The screen cache is process-local for up to six hours to preserve one ranked snapshot across batches; it is not durable across restarts or multiple instances. Batch requests submit screen_generated_at and receive HTTP 409 on snapshot mismatch.
- Research advances only when the batch endpoint is called; no background worker or scheduler exists.
- Initial universe remains Binance Spot USDT only. Other exchanges and quote assets are not covered.
- Leveraged-token suffix filtering remains heuristic.
- The screen's ranking is activity/quote-volume ordering, not a directional signal.

### Verification status
- New tests are authored but have not been executed. The GitHub Actions workflow must run against the exact latest branch/PR head; prior scanner PR run could not provide test output. No claim of test pass is made.
- No live production API check, browser test, merge or deployment has been performed.
- PR #103 remains draft. Production service configuration and deployment remain unchanged.


## User-facing scanner workspace added — 2026-12-25

- app/web/index.html adds an All-market coin scanner workspace with controls, coverage cards, ranked ticker rows and per-symbol status/reasons.
- app/web/app.js adds user-triggered screen loading and bounded two-symbol research batch requests. It displays complete, incomplete/HOLD, unavailable and ticker-missing outcomes. The browser sessionStorage cursor is restored only when the screen snapshot generated_at matches; refresh of the universe resets stale progress.
- app/web/styles.css adds responsive coverage cards and a scrollable market table. tests/frontend_market_data.test.cjs adds static regression checks for the workspace and user-triggered behavior.
- The UI does not automatically iterate through every market or run background requests. The user explicitly requests each next batch. This keeps provider load bounded and makes progress visible.

## Latest CI evidence

- Latest branch head before this audit note: ae5b4a077a34a93acd13a58d81c3d522afcaf358 (the audit commit itself advances the head).
- GitHub Actions run 51776835369 for prior UI code head b85b32b38901076ddca1dfad926331caf1587bdb completed with failure. The workflow-job detail endpoint returned 404 on inspection; no test steps or logs were available. Another run 51776840923 was observed queued. Therefore CI is NOT VERIFIED; do not interpret a failed run without job steps as a code-test failure or pass.
- Exact final-head Actions must be checked again after this documentation commit. Browser validation and production endpoint verification remain outstanding.
- PR #103 remains draft. No merge, Render configuration change, production deployment or paid resource was used.


## Exact scanner UI head CI blocker

- PR #103 code/UI head `03a7eababee1e7fccc3647b9b2a4e11580a2f5a8` was checked by Actions run `51776924881`; conclusion was failure. Job `160067120451` returned `steps=null`, and log retrieval returned 404 / BlobNotFound. No test command output exists. Automated tests remain NOT VERIFIED; this does not prove a code failure or pass.
- PR comment `8064544857` records the evidence. Repeated duplicate workflow attempts have shown the same no-step failure pattern; avoid further duplicate retries until runner provisioning changes.
- PR #103 remains draft and mergeable at the inspected time. No merge, deployment, Render config change, or paid resource was used.


## Stable screen snapshot and cursor consistency hardening

- Screen cache TTL increased to six hours (still process-local) so a user can research a larger ranked list without the ranking changing every minute.
- Research-batch API now accepts screen_generated_at and returns HTTP 409 with cursor_snapshot_mismatch if the current screen snapshot differs. The UI sends the snapshot timestamp and tells the user to refresh/restart rather than silently continuing against a changed ranking.
- Bulk ticker rows now validate and retain 24-hour window_start/window_end; boolean counts/timestamps and invalid windows are rejected. Tests were extended for the window metadata and snapshot mismatch.

## Latest code-head CI blocker

- Stable-snapshot/UI code head `2bf6edd5d0555dc64246f1c433d1901ea9e978ed` was checked by Actions run `51777164624`; it concluded failure. Job `160067879734` returned `steps=null`; no test execution output is available. Automated tests remain NOT VERIFIED. PR comment `8064587757` records this exact evidence.
- Current branch has subsequent documentation-only commits; no code changed after the code head above. PR #103 remains draft. No production deployment, Render source/config change, or paid resource was used.


## Final adapter edge-case hardening

- Bulk 24-hour ticker parsing now converts window boundaries inside the per-row validation block; out-of-range timestamps are skipped instead of aborting the entire all-market snapshot.
- Market ranking uses Decimal quote-volume ordering instead of float conversion, avoiding overflow/precision loss on unusually large provider values.
- Adapter fixture includes an extreme timestamp row to verify that malformed rows are excluded while valid markets remain available.

## Exact latest code-head CI result

- Code head `e5a4758272cac370cae85b331c4273eafae51f88` was checked by Actions run `51777381320`; conclusion failure, job `160068570960`, steps=null. No test output/logs exist. Automated tests remain NOT VERIFIED. PR comment `8064615946` records this.
- PR #103 remains draft; no production merge or deployment was performed.


## 2026-12-25 — Frontend duplicate-definition defect found and corrected

- Review of the latest scanner branch discovered that two iterations of the scanner UI had both been left in `app/web/app.js`. This duplicated top-level `let scannerMarkets` declarations and function declarations, which would cause a JavaScript parse-time SyntaxError and prevent the entire dashboard script from running. The duplicate legacy block and duplicate resource-menu entry have now been removed; the active implementation has exactly one scanner state declaration, one coverage renderer, one screen loader and one menu entry.
- Scanner pair symbols are now keyboard-focusable buttons. Selecting a pair opens its `/coin/{symbol}` page in a separate tab. The pair page uses Binance Spot candles for USDT pairs, retaining Coinbase candles for USD-quoted pairs; source and candle timestamp semantics remain visible.
- Added frontend regression assertions for single scanner implementation, menu uniqueness, separate-tab pair navigation and Binance chart routing. CSS includes visible keyboard focus styling. Static asset query keys were advanced to invalidate stale browser cache.
- Local execution remains blocked: `git clone` from this environment failed with DNS resolution error for github.com. GitHub Actions had earlier failed before exposing runnable steps; a new workflow run is queued for the preceding exact head. Tests are still NOT VERIFIED until a run on the current final head provides actual test steps/output.
- Browser interaction, live API calls and production behavior remain unverified. Render auto-deploy remains disabled; no merge or deployment was performed.
- Current branch head at the time of this note will be recorded in the next handoff update after this commit sequence. Do not mark scanner complete or release-ready until exact-head CI, browser checks and live endpoint verification are successful.


## 2026-12-25 — Cursor-token contract and pair-chart routing

- Hardened GET /api/v1/scanner/binance-spot/research-batch: screen_generated_at is now required, and every batch compares it with the current cached screen. Missing tokens are HTTP 422; stale tokens are HTTP 409. Frontend always sends the screen timestamp.
- Updated API regression tests for the required token, missing-token rejection and stale-snapshot rejection. Updated README endpoint guidance.
- Scanner rows now open their Binance USDT pair chart in a separate tab; chart loader requests Binance Spot OHLCV for USDT pairs and retains Coinbase for USD pairs. Static JavaScript and frontend test sources passed JavaScript syntax parsing in the available V8 validation environment. This is syntax-only validation, not execution of the project test suite.
- Current PR #103 head at the time of this note: a853ff02eb3a673449194ab43e3abc1bfef8dcb1. Latest known Actions run 51777728867 was for an earlier head and concluded failure; its job 160069708598 returned steps=null, and log download returned 404 BlobNotFound. No test command output was available. CI remains NOT VERIFIED for the current head.
- Local repository clone is still blocked by DNS resolution for github.com. Browser testing and live API reachability remain outstanding. No merge or production deployment; Render auto-deploy remains disabled.


## 2026-12-25 — Shared scanner request budgets

- Added process-local, cross-visitor request budgets for the public scanner routes: market-screen endpoint 2 requests per 60 seconds; detailed research-batch endpoint 6 requests per 60 seconds. This limits repeated forced cache refreshes and bounds aggregate upstream candle/trade load on the single free Render instance.
- Added regression coverage for the two default budget rules and their limits. These quotas are instance-local and reset on process restart; they are a coarse protection, not distributed or per-user quotas.
- Frontend displays API errors and retains the current cursor when a batch is rate-limited or unavailable. Respect Retry-After; do not retry in a tight loop.


## 2026-12-25 — Scanner UI logic smoke test and current verification gate

- Executed the scanner UI logic in an isolated V8 harness using mocked screen/batch responses: verified screen rendering, incomplete HOLD evidence reason display, unavailable-symbol reason display, cursor/result persistence, restoration against the same screen timestamp, finished-state button disabling, and separate-tab /coin/BTCUSDT navigation. Result: PASS for this isolated logic harness.
- Re-ran JavaScript syntax parsing for app/web/app.js and tests/frontend_market_data.test.cjs: both PASS. Static checks confirm one scanner state declaration, one renderer, one loader and one menu item.
- This does not replace the repository's Node/Python test suites or browser/device verification. Local clone remains blocked by github.com DNS. Latest previous Actions run 51777917421 targeted head 2957c3bfcf5d83497c9207e448598d8a954895f2 and failed with job steps=null / no logs. No Actions run is currently returned for exact head 0b67e4d5e2a2b4c584ae0fc3dec3fe7ca4f34192; automated tests remain NOT VERIFIED.
- Production Render service remains on main commit fe0e4c9f3ac26c994134b22fe3b05c64f7eb9c11 with autoDeploy=no and autoDeployTrigger=off. The scanner branch is not deployed. Public health endpoint was inaccessible from available web/network clients. No deployment, merge or configuration changes were made.


### CI evidence correction

- Actions run 51778150241 did run for code head 0b67e4d5e2a2b4c584ae0fc3dec3fe7ca4f34192 and concluded failure. Job 160071075688 returned steps=null; job-log download returned 404 BlobNotFound. There is no evidence of a test command starting or source assertions failing/passing. Mark CI NOT VERIFIED. The current branch head after this note is 95ff72641846e6717340885b5dc00b0420624676; no exact-head run is available for that docs-only successor.


## 2026-12-25 — Venue-specific pair chart and latest CI check

- Updated chart page labels and help text: Binance Spot OHLCV is used for USDT pairs; Coinbase USD products remain used for USD pairs. Updated frontend regression expectations accordingly.
- JavaScript syntax parsing after the chart-label update: app/web/app.js PASS; tests/frontend_market_data.test.cjs PASS. The isolated scanner UI harness also passed earlier for snapshot-based persistence, incomplete/unavailable reason display, and separate-tab pair navigation.
- Latest code head checked by Actions: b59173906ec7a47603d168e23b78c77b341b06c3, run 51778314992, conclusion failure. Job 160071589825 returned steps=null and log retrieval returned 404 BlobNotFound. No test command output exists; this does not demonstrate test assertions failed or passed. CI remains NOT VERIFIED. Current branch head after the audit/handoff documentation commits must be checked separately.


## 2026-12-25 — Scanner frontend consolidation and profile routing

- Removed a second, conflicting scanner implementation from app/web/app.js. Static inspection confirms exactly one scanner state declaration, one coverage renderer, one screen loader and one resource-menu entry remain.
- Scanner state restoration remains bound to the screen generated_at token. The UI submits screen_generated_at with every batch, persists results and offset in sessionStorage, and reports complete, incomplete/HOLD, unavailable and pending counts.
- Coin-pair selection now resolves the exact ticker symbol through /api/v1/coins and opens the matching /asset/{CoinLore ID} research profile in a separate tab. The profile includes the existing research sections and available daily candlestick chart. If exact profile resolution fails, the new tab displays the failure rather than opening an unrelated coin.
- Added frontend regression assertions for single-instance scanner UI, snapshot-bound resume, profile routing, and navigation; added accessible focus styling for pair links. Updated static asset query versions and the corresponding cache-busting regression.
- Available V8 syntax validation: app/web/app.js and tests/frontend_market_data.test.cjs both parse successfully. Static inspection: one scanner state/render/load/menu entry, timestamp token included, exact-profile navigation present. This is not execution of Node/Python test suites or browser testing.
- GitHub Actions lookup for exact head 72538ed24c23d2cfb246095e7f07fba7e5ed212f returned no push run; combined commit status returned no checks. Therefore automated test suites remain NOT VERIFIED. No local clone/test runner is available in this environment.
- Browser desktop/mobile checks, API reachability against the development branch and live production endpoint checks remain outstanding. Production Render remains on main commit fe0e4c9f3ac26c994134b22fe3b05c64f7eb9c11 with auto-deploy disabled. PR #103 remains draft; no merge or deployment.


## 2026-12-25 — Pair-profile routing and fallback correction

- Found a mismatch in scanner row navigation: the handler searched CoinLore using the full Binance pair (for example BTCUSDT), while CoinLore indexes the base asset ticker (BTC). This prevented valid detailed profiles from resolving.
- Corrected lookup to strip the USDT quote and require an exact base-symbol match plus numeric CoinLore ID. On success, open `/asset/{id}` in a new tab. If no exact profile exists or lookup fails, open `/coin/{symbol}` instead so the Binance Spot pair candlestick chart remains available.
- Fixed the numeric-ID regex in the scanner handler; aligned the `/coin/{symbol}` route, chart input, and scanner symbol validation to support up to 30-character Binance symbols.
- Executed the actual scanner frontend regression test callback in an isolated V8 harness: PASS for cursor persistence, reason rendering, exact BTC base-asset profile resolution, and fallback to ETHUSDT pair chart. Scanner structural assertions also passed. app.js and frontend test syntax parsing pass.
- Latest exact-head Actions run `51778812969` targeted `565dd8ab1fb5fe63b32de9b6337ae9abf12f04c9` and failed; job `160073156664` returned steps=null, and log retrieval returned 404 BlobNotFound. No test command output exists; CI remains NOT VERIFIED.


## 2026-12-25 — Latest branch and CI rerun evidence

- Latest branch head checked: aef4c3258e47ecceccbc16936c6455187558b049. Frontend V8 syntax parsing passed for app/web/app.js and tests/frontend_market_data.test.cjs. Static inspection confirms exact-symbol resolution uses a numeric CoinLore profile ID, then opens /asset/{id}; the PR description now reflects this route and provider-dependent daily candle coverage.
- Actions run 51778807847 targeted the preceding exact code head and failed again after rerunning failed jobs. Latest job 160073257049 concluded failure; job steps were null (no runner step records). This provides no test command output. Full pytest and Node suites remain NOT VERIFIED.
- No exact-head Actions run is currently confirmed for aef4c3258e47ecceccbc16936c6455187558b049. Do not infer a test failure from the missing runner step records; treat the test gate as unresolved.
- PR #103 remains draft. No merge/deployment. Render autoDeploy remains disabled; production is unchanged.


## 2026-12-25 — Verified profile-first scanner navigation on latest code head

- Scanner pair click now strips the USDT quote before CoinLore lookup (BTCUSDT -> BTC), requires exact base-symbol match and a numeric provider ID, then opens the detailed asset profile in a new tab. If no exact profile is available, it falls back to `/coin/{symbol}` with Binance Spot candlestick data. This fixes the previous full-pair search mismatch.
- `/coin/{symbol}` validation, chart symbol validation and chart input length now support up to 30 characters, matching the scanner universe's symbol limit.
- On latest code head `c58acd4e19017786cb0c9884403c08a75a5cbf45`, JavaScript syntax checks passed and the actual scanner frontend regression test callbacks passed in the isolated V8 harness: structural uniqueness, session restore, incomplete HOLD reasons, unavailable reasons, coverage breakdown, CoinLore base-asset resolution and pair-chart fallback.
- This is not execution of the repository's complete Node/Python test suites or a real browser test. No Actions run is currently returned for the latest docs-successor head. Previous exact code-head run 51778812969 (head 565dd8ab1fb5fe63b32de9b6337ae9abf12f04c9) failed with steps=null and log 404 BlobNotFound. Full CI remains NOT VERIFIED.
- No merge or production deployment. Render remains on main commit fe0e4c9f3ac26c994134b22fe3b05c64f7eb9c11 with autoDeploy disabled.


## 2026-12-25 — Production release boundary rechecked

- Render service `srv-dcme15bl550s738dak50` is on branch `main`, with `autoDeploy=no` and `autoDeployTrigger=off`. Latest live deployment remains `fe0e4c9f3ac26c994134b22fe3b05c64f7eb9c11`; the all-market scanner feature branch is not deployed.
- This preserves the existing free single-instance service and avoids an unintended production release. No service configuration, plan, or deployment was changed.
- Current feature branch head when recorded: 0f5f14e6d05e7c02faa02dcef1bbb03e7512126c. Exact-head full test output, browser tests and development/live endpoint checks are still unavailable; do not mark complete.


## 2026-12-25 — Exact-head Actions runner blocker and verification handoff

- Current scanner code head: `67104096765bbd92091a4e294000c32a7cd793dd`. Workflow `.github/workflows/tests.yml` defines `runs-on: ubuntu-latest`, then checkout, Python 3.12 setup, `pip install -e ".[dev]"`, `node --check app/web/app.js`, `pytest -q`, and `node --test tests/frontend_market_data.test.cjs`.
- Exact-head run `51779034237` completed failure; job `160073871343` has `steps=null`; log download returned 404 BlobNotFound. No checkout, dependency install, syntax command, pytest or node test has executed. This is a GitHub Actions runner/provisioning blocker, not a test assertion failure.
- Local `git clone` also fails because this environment cannot resolve github.com. Do not pay for a plan or add infrastructure to bypass this. Specific help needed from another agent/operator: inspect repository/account Actions runner availability and resolve the hosted-runner provisioning issue without spending; alternatively run the exact workflow commands in an already available local environment and provide full output. Do not change workflow to skip tests or mark success.
- Isolated V8 syntax and scanner UI logic checks pass, including exact base-symbol CoinLore profile lookup and Binance pair-chart fallback. These do not replace Python/Node suites or browser checks.
- Production Render remains branch main, autoDeploy=no, autoDeployTrigger=off; latest deploy is still `fe0e4c9f3ac26c994134b22fe3b05c64f7eb9c11`. No merge or deployment.


## 2026-12-25 — UI batch-size contract correction and exact-head check

- Re-reviewed the live scanner implementation against its frontend regression contract. Found that the UI requested `batch_size=3` while the regression test and documented two-symbol user batch expected `batch_size=2`. The API still safely permits a maximum of three, but the UI should honor the explicitly tested/documented two-symbol default and keep user-triggered full-scan request cadence bounded.
- Corrected the UI request to `batch_size=2` in commit `1d3044dcb9214bfaf753a2369ffbce5372811812`. Fetched the branch versions of `app/web/app.js` and `tests/frontend_market_data.test.cjs` afterward and confirmed the UI sends batch size 2, contains no batch-size-3 request, and the regression source expects batch size 2.
- Exact-head Actions lookup for commit `1d3044dcb9214bfaf753a2369ffbce5372811812`: no push run, no pull-request run and no combined status checks were returned at inspection time. Therefore this change has not been tested by the repository CI.
- Prior documentation head `a251cc9d9f7fde153e88a97b595ee8e5425bca54` had push run `51778986781` and PR run `51778988868`, both concluded failure. Their jobs `160073713986` and `160073721034` returned `steps=null`; no test command output is available. This is a runner/CI execution blocker, not evidence that assertions failed or passed.
- Remaining release gates are unchanged: execute full Python and Node suites on exact head, run browser desktop/mobile checks, verify live scanner and representative pair-profile/chart behavior against a reachable development instance, and review the complete diff. Keep PR #103 draft; no merge, Render config change or deployment. Production auto-deploy remains disabled.


## Exact latest-head CI result after batch-size correction

- Latest documentation head `20c14f151d968f80d7eb470b665141a8284022d8` triggered Actions push run `51779391522`; it completed with conclusion `failure`.
- Job `160075038531` returned an empty step list. The job-log endpoint returned HTTP 404 with `BlobNotFound`. There is no evidence checkout, dependency installation, or any test command executed. This is a CI runner/log availability failure, not a test assertion failure and not a pass. Python/Node test status remains NOT VERIFIED.
- PR comment `8064943834` records the correction and this verification checkpoint. No duplicate retry was started.
- No local clone, full suite execution, real browser test or reachable dev API test is currently available from this environment. PR #103 remains draft. No merge, deployment, Render configuration change, or spending occurred.


## 2026-12-25 — User-started full-universe research loop

- Added Run full research and Pause controls. A user explicitly starts the browser-side loop; it requests up to three pairs per batch at 15-second intervals (about four batches/minute, below the shared six/minute API budget). Manual next-batch remains available.
- Loop stops on any failed batch, HTTP 409 snapshot mismatch, cursor non-advancement, or user pause. It resumes from the sessionStorage cursor when the user starts it again. No background worker, auto-start on page load or server-side scheduled scan is introduced; the browser tab must remain open.
- Added regression coverage for a two-batch full scan, the 15-second pacing, pause after the current batch, and the existing snapshot/reason/profile/chart behaviors. Actual test callbacks passed in an isolated V8 harness; full Node/Python test suites remain blocked by GitHub Actions runner provisioning and unavailable local clone.


## 2026-12-25 — Full-scan cursor integrity guard

- The browser now validates every batch response before persisting results or advancing the cursor: next_offset must advance within the ranked list, returned report/unavailable symbols must exactly cover the cursor interval without duplicates, report statuses must be complete/incomplete, and a finished cursor must reach the end of the list.
- Invalid/incomplete batch responses leave the cursor and result map unchanged; the full-scan loop stops on the resulting error rather than skipping a coin. Session restore derives completion from the bounded cursor.
- The current UI requests two symbols per batch, at most four batches/minute during a user-started full scan. The API accepts up to three per request and shared global budget remains six requests/minute.
- Added a frontend regression for incomplete batch coverage and no cursor advance. Isolated V8 harness passed the invalid-cursor test and the full-scan two-batch/pause test. Complete project suites remain pending CI runner availability.


## 2026-12-25 — Full-scan and cursor-validation exact-head CI result

- Latest code head tested by GitHub Actions: `0f9a50bd5b9ba429e284fd03cb32cae380cbd254`. Run `51779632844` completed failure; job `160075812604` returned `steps=null`, and log retrieval returned 404 BlobNotFound. No checkout, Python install, Node syntax check, pytest or frontend test command ran. CI remains NOT VERIFIED.
- Isolated V8 validation on this code head passed: JavaScript syntax parsing, scanner structural assertions, profile-first navigation/fallback, full scan across two batches with one 15-second delay, pause after current batch, snapshot persistence, evidence reason rendering, and invalid batch coverage rejection without cursor advancement.
- PR remains draft; no merge or production deployment. Render production stays on main commit `fe0e4c9f3ac26c994134b22fe3b05c64f7eb9c11`, autoDeploy=no, trigger=off.


## 2026-12-25 — Latest documentation-head CI confirmation

- Latest PR head `4d41c24dbedfadeb7317b683f49a5a5d1da6060b` also triggered Actions run `51779732438`, which failed; job `160076132934` returned `steps=null`, log download returned 404 BlobNotFound. No workflow command ran. This confirms the runner issue persists even on the docs successor; full test suite remains NOT VERIFIED.


## 2026-12-25 — Provider restriction stop behavior

- Research-batch API now surfaces `provider_restricted` and numeric `retry_after_seconds` when a per-symbol HTTP exception reports Binance 403/418/429/451. Per-symbol unavailable entries preserve the original upstream status and Retry-After value.
- The browser stops the user-started full scan on provider restrictions, keeps the current batch cursor (so unavailable symbols can be retried later), stores visible per-symbol outcomes, and instructs the user to wait or wait until source access recovers. No automatic retry or venue bypass.
- Added API regression for 429 + Retry-After and frontend regression for stopping full scan while retaining cursor. Isolated frontend test callbacks pass; complete pytest/Node suite remains blocked by Actions runner failure.


## 2026-12-25 — Provider-restriction regression and latest CI result

- Added backend response fields `provider_restricted` and `retry_after_seconds` for Binance 403/418/429/451. The frontend stops the full scan, retains the current batch cursor and reports the retry guidance; pending coverage is computed from the validated cursor so restricted outcomes are not misreported as completed progress.
- Added API regression for Binance 429 + Retry-After and frontend regression for stopping the full scan while retaining the cursor. Isolated V8 syntax and frontend regression callbacks pass on code head `6c80434fc985854ad0bae304307a3d54654695ba`.
- Exact-head Actions run `51780120395` failed. Job `160077385974` has an empty steps array; log download returned 404 BlobNotFound. No test command executed. Full Python/Node suites remain NOT VERIFIED.


## 2026-12-25 — Latest exact-head verification checkpoint

- Current PR documentation head: `fd8b8f026b521c75e0ed79df7f284ae6dec8011a`; exact-head Actions run `51780207225` failed. Job `160077660707` returned `steps=null`; log download returned 404 BlobNotFound. No workflow steps or test commands executed.
- Static source checks on this head confirm both scanner API routes, mandatory screen token, provider restriction fields, one full-scan loop and pause handler, cursor outcome integrity guard, profile-first/chart fallback, UI controls and request budgets. Isolated V8 frontend regression callbacks pass; these do not substitute for Python/Node suites or browser tests.
- PR #103 remains open/draft and mergeable. No merge or deployment. Render production configuration remains autoDeploy disabled; production commit remains fe0e4c9f3ac26c994134b22fe3b05c64f7eb9c11.


## 2026-12-25 — Provider restriction early-stop safeguard

- Code review found that the research-batch API detected Binance 403/418/429/451 restrictions but continued attempting the remaining symbol(s) in the same batch. That could make extra upstream requests after the venue had already signaled a restriction.
- Updated `get_binance_spot_research_batch` to stop immediately on the first provider restriction and return explicit `not_attempted_after_provider_restriction` unavailable outcomes for the remainder of the selected slice. This preserves exact per-symbol cursor-interval coverage while preventing further calls in the restricted batch.
- Added `test_research_batch_stops_after_first_provider_restriction`, asserting only the first symbol is requested, the remaining symbol is explicitly unattempted, the response retains `provider_restricted`, and retry guidance is returned.
- Commits: implementation `1b20f75749143e471922c54c1f3a983b8778e1d1`; regression `7a0c5dd4d80acc4fd587cd2696ba69c97d284d29`.
- Exact-head push workflow run `51782680218` for `7a0c5dd4d80acc4fd587cd2696ba69c97d284d29` failed before steps; job `160085522498` returned `steps=null`. Log retrieval returned GitHub Actions storage 404 `BlobNotFound` (2026-12-25T12:08:03Z). No Python or Node test command ran. Tests remain NOT VERIFIED.
- Local clone attempt also failed before checkout because the runtime could not resolve `github.com` (`Could not resolve host: github.com`). Do not interpret either infrastructure failure as a source-code test failure or pass.
- PR #103 remains draft/open; no merge or deployment. Production remains unchanged and Render auto-deploy remains disabled.

## 2026-12-25 — Frontend cursor regression contract and isolated V8 checks

- Rechecked the frontend regression test against the hardened cursor-validation implementation. The test still expected the earlier direct assignment `scannerOffset=batch.cursor?.next_offset`, while the current UI correctly parses `nextOffset`, validates it and only then assigns `scannerOffset=nextOffset`. Updated the regression to assert the validated pattern rather than weakening the implementation.
- Commit: `131e31349dff22e98880ef2340fee942e62c0129`.
- Fetched current `app/web/app.js` and `tests/frontend_market_data.test.cjs`; verified the stale assertion is absent and the new parsed/validated cursor assertions match the source.
- Executed the actual scanner client section in an isolated V8 harness with mocked screen/batch responses. PASS: two-symbol batch completion, incomplete/HOLD reason rendering, provider-restriction cursor retention and wait guidance, malformed batch rejection without cursor/result advancement, and exact BTC base-symbol CoinLore profile opening in a separate tab.
- Full `app/web/app.js` and isolated scanner section parse successfully in V8. These are isolated checks only, not the repository's full Node/Python test suites or real browser/API checks.
- Exact-head Actions runs for code/test commit `131e31349dff22e98880ef2340fee942e62c0129`: push run `51782952112` and PR run `51782956402` both failed before steps; jobs `160086402057` and `160086416875` returned `steps=null`. No test command ran; suites remain NOT VERIFIED.
- Local clone remains blocked by DNS resolution for github.com. Do not merge or deploy until full suites and browser/live API verification are completed.

## 2026-12-25 — Frontend suite audit: latent dashboard defect and assertion drift

- Executed all 36 registered frontend market-data regression callbacks in an isolated V8 harness using the current branch `app.js`, `index.html`, and `styles.css`. Initial run exposed three failures: two stale static assertions (mover comparator and optional-chain cursor expression) and one real dashboard defect (the top-market-leaders container was never populated).
- Fixed the dashboard defect by rendering the first five valid, deduplicated market-cap-ranked assets into `#home-market-leaders`; each row preserves unavailable 24h change as an em dash rather than fabricating zero.
- Updated static assertions to match the current `changeOf()`-based mover comparators and `batch.cursor?.finished` validation. A malformed literal `\\n` introduced in the previous test edit was also corrected to a real newline; all test definitions now parse.
- Re-ran the same 36 frontend regression callbacks against current branch source: 36/36 PASS in the isolated V8 harness. This is not the official Node runtime and does not replace `node --test`; backend pytest is also not run.
- Commits: dashboard fix `353cc5db2d450d6a49657ff92d017642ed9fffd1`; test contract updates `49cd77209fc7ed96d4d9ed74f59f003d0d24eb83` (intermediate syntax repair `99aaf3c83673269170f5e58bda812ec040c2d4d5`).
- Exact-head Actions runs for `49cd77209fc7ed96d4d9ed74f59f003d0d24eb83`: push `51783378305` and PR `51783380440` both failed before any job steps; jobs `160087788569` and `160087795332` returned `steps=null`. No official Node or Python test command ran.
- PR #103 remains draft/open; full official tests, browser desktop/mobile, live API and representative profile/chart checks remain release gates. No merge or production deployment.

## 2026-12-25 — Shared scanner rate-budget test isolation

- Recounted all HTTP calls to `/api/v1/scanner/binance-spot/research-batch` in `tests/test_market_signal_api.py`. The test suite was making seven calls against the intended shared six-per-minute process-local budget; the extra batch-size-4 validation request could receive a 429 depending on test timing, making the test suite self-interfering.
- Replaced that extra HTTP request with an assertion against the FastAPI route's declared `batch_size` query constraint (`le == 3`). This verifies the bound without consuming the runtime request budget. The remaining API test calls total six, within the configured budget.
- Commit: `2fa4fd1ff890f6c857805fe8cdd74308b1143312`.
- Exact-head push run `51783575465` failed before steps; PR run `51783580393` was queued at last check. No completed test output available yet. Continue checking the PR run and do not claim pytest pass without actual steps/logs.

## 2026-12-25 — Provider restriction cursor semantics

- Refined the provider-restriction response so its `cursor.next_offset` points to the first restricted symbol, not past the selected batch. The API tracks the index of the symbol that first triggered 403/418/429/451, stops further upstream requests, and labels only later symbols `not_attempted_after_provider_restriction`.
- Updated the browser to validate full selected-slice outcome coverage separately from cursor progress when `provider_restricted=true`. It retains completed outcomes before the restricted symbol, holds the cursor at the restricted symbol for retry, and pauses the full scan with Retry-After guidance.
- Updated API and frontend fixtures to assert the cursor remains at offset 0 when the first symbol is restricted. This prevents external clients from accidentally skipping the restricted symbol if they honor the cursor.
- Commits: backend `d4936ff02424310498994b241bb41bd3c338474f`; frontend `36c5737b31a5c7463132c061fe55f0d2607da741`; tests `078e6cdad539480764b494006e4756f3178ac38f` and `1667531a1bb824e584d9578bcf40adabab7f2324`.
- Re-ran all 36 frontend regression callbacks in isolated V8 after these changes: 36/36 PASS. Official Node/Python suites and browser/live API checks remain NOT VERIFIED.

## 2026-12-25 — Latest restriction-cursor regression and source parse audit

- Re-fetched the current PR #103 head after parallel branch updates. Confirmed backend restriction semantics: first Binance 403/418/429/451 symbol is reported unavailable, later symbols in the same selected slice are explicitly `not_attempted_after_provider_restriction`, and `cursor.next_offset` remains at the first restricted symbol. This lets clients retry the restricted symbol rather than skipping it.
- Reviewed the matching API test `test_research_batch_surfaces_binance_restriction_and_retry_after`; its previous assertion incorrectly expected the cursor to advance past a one-symbol restricted batch. Corrected it to expect `next_offset == 0` and `finished is False`. Current branch test file contains one definition of this test and no duplicate Python test names.
- Static source check: JavaScript parser construction (`new Function`) accepted both current `app/web/app.js` and `tests/frontend_market_data.test.cjs`; Python API test source currently contains 15 test definitions, no duplicate names, six scanner batch HTTP calls (within the six/minute shared budget), and three restriction-focused tests. This is a syntax/structure check only; it does not execute Python or Node tests.
- Exact-head CI at prior code head `6968145e14ff5b5000ecb7afb268a700d0a664d1`: push run `51783938865` and PR run `51783943066` both failed before job steps; jobs had `steps=null`. Reran failed PR jobs for run `51783943066`; rerun job `160089857991` was queued at first poll. Await a completed run with actual steps/logs before asserting tests pass.
- PR remains draft. Full Python/Node suites, real browser desktop/mobile, and live development API/profile/chart verification remain required. Production and Render deployment settings unchanged.

## 2026-12-25 — Cursor bounds and session-state validation

- Backend now rejects `offset` values greater than the current ranked-market count with HTTP 422 rather than returning a cursor beyond the universe.
- Browser session restore now accepts only integer offsets in `[0, ranked_markets.length]`. Corrupt/fractional/out-of-range session values reset to offset 0 with no restored result map.
- Added API regression for an out-of-range cursor (direct route-function invocation avoids consuming the shared public request budget) and frontend regression for a fractional saved cursor.
- Commits: backend `1bff3fe3cf8202c9e9a555ad8b882e5da68566b8`; frontend `4dfc7c341ba673b0c1070cad5b75d0acd41422b8`; tests `603751157ff4a0659b8ef4ecf3cd4bc3a4c0aa2e` and `e2dfdf7aa7a843c223e582f488abc4adbf8d5702`.
- Isolated frontend regression callbacks now pass 37/37 in V8. Official Node/Python test commands, browser tests and live API checks remain NOT VERIFIED.

## 2026-12-25 — Latest scanner source audit and CI retry

- Static source audit on current implementation confirms: dynamic Binance Spot USDT universe; venue-wide rolling 24-hour ticker screening with `live_verified=false`; six-hour process-local screen cache; 2/min screen and 6/min batch shared budgets; strict cursor snapshot token; offset bounds; stop-on-restriction and cursor-at-first-restricted-symbol semantics; integer-only session restore; user-started paced browser loop; exact CoinLore base-symbol profile lookup and Binance pair-chart fallback; no scanner auto-start on homepage.
- All 37 registered frontend regression callbacks passed in the isolated V8 harness against current branch frontend files. JavaScript source and each frontend test definition parse. This is a custom V8 execution harness, not official Node `node --test` and not browser automation.
- Exact code/test head `e2dfdf7aa7a843c223e582f488abc4adbf8d5702`: Actions push run `51784112669` and PR run `51784119861` both failed before steps; jobs `160090141601` and `160090164003` returned `steps=null`. Re-running the PR job created attempt job `160090424640`, which again failed with `steps=null`; log retrieval returned 404 `BlobNotFound` at `2026-12-25T12:21:38Z`. No official test command executed.
- Latest docs-only branch head at the time of this note may be newer than the code/test head; verify PR #103 head SHA before any further check. PR remains draft/open, not merged. Full official Python/Node suites, real browser desktop/mobile, live development API, and representative CoinLore profile/Binance candle checks remain release gates. No production merge/deploy; Render auto-deploy remains disabled.

## 2026-12-25 — Latest exact-head runner and source-structure checkpoint

- PR #103 head observed at start of this checkpoint: `af1ebf654d0ed77d73eaec22c72f1cfe91fdb631`; PR remains open/draft and mergeable. No production merge/deployment.
- Exact-head Actions runs `51784306477` (push) and `51784308821` (pull_request) both concluded failure. Jobs `160090761229` and `160090769792` have `steps=null`; no test commands ran. Earlier runner retries likewise produced no steps and Actions log downloads returned 404 `BlobNotFound`. Treat this as runner provisioning/log availability failure, not a passing or failing code assertion.
- Re-fetched current scanner source and tests: `app.js` and `tests/frontend_market_data.test.cjs` pass JavaScript parser construction; frontend test source has no duplicate test names; API test source has 15 unique test definitions, six scanner research-batch HTTP calls within the configured shared six/minute budget, offset>total validation, and fractional session cursor rejection. Scanner controls are present in HTML. These are static checks only.
- Existing isolated V8 audit recorded 37/37 frontend callbacks passing. This is not official Node `node --test`, browser automation, or backend pytest.
- Production Render service remains branch `main`, `autoDeploy=no`, `autoDeployTrigger=off`, plan `free`; latest live deployment remains `fe0e4c9f3ac26c994134b22fe3b05c64f7eb9c11`. Do not deploy without explicit approval.
- Remaining release gates: official Python and Node suites on the exact final code head; desktop/mobile browser smoke tests; reachable development API validation of universe/screen/batch/409/restriction handling; representative exact base-asset CoinLore profiles and Binance pair candlestick charts. Keep PR draft until all gates pass.

## 2026-12-25 — Static asset cache token refreshed after final frontend edits

- After the final scanner/frontend fixes, refreshed both homepage static asset URLs to `?v=scanner-cursor-integrity-20261225` and updated `tests/test_homepage_cache_busting.py`. CSS and JavaScript use the same new token.
- Re-ran the isolated V8 frontend regression harness after this change: 37/37 callbacks PASS; CSS/JS cache tokens match. This still does not replace official Node or backend Python tests.
- Current Render service was re-read: branch `main`, plan `free`, `autoDeploy=no`, `autoDeployTrigger=off`, one Singapore instance. Latest live deploy remains `fe0e4c9f3ac26c994134b22fe3b05c64f7eb9c11`; scanner branch is not deployed. No service settings or deployments were changed.
- PR #103 remains draft/open and unmerged. Exact current PR head was `473b0ef46d619d9c6cd5de2802ddec0d7613d419`; its push/PR Actions runs `51784394159` / `51784396539` were queued at last inspection. Verify their final job state before reporting.

## 2026-12-25 — Latest branch-head CI confirmation

- PR #103 exact head `b181b4944f8258169f7d4fd7d44c7be582f8cc26`; PR remains open, draft, unmerged and mergeable. Comparison against main: 228 commits ahead, zero behind; 21 changed files.
- Exact-head Actions push run `51784444234` and PR run `51784448941` both concluded failure before steps. Jobs `160091203114` and `160091217900` returned `steps=null`; no test commands ran. This confirms the hosted-runner allocation/storage problem persists after the latest docs checkpoint.
- Frontend source and isolated harness last verified 37/37 callbacks passing. Official Python/Node suites and live/browser checks remain unverified. Do not merge or deploy until those gates are cleared.
- Render production remains on main commit `fe0e4c9f3ac26c994134b22fe3b05c64f7eb9c11`, free plan, autoDeploy disabled. No production changes.