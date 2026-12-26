# Crypto Live Data Network: independent engineering audit

**Snapshot:** 26 December 2026, about 15:00 to 15:30 Nepal time. `main` = `e5966f8d`. Branches were still receiving commits minutes before the audit, so recheck heads before acting.

**Evidence labels:** [Run] reproduced by executing the code, with simulated exchange data. [Read] established from the source. [Unverified] hypothesis or not checked.

> Historical snapshot: this report records the repository state and findings observed during the stated audit window. It is not a claim that these findings remain unchanged today. Recheck current branch heads, PRs, CI, production and data-provider behavior before acting.

## 1. Executive summary

Do not merge or deploy any of the six PRs as they stand. All six conflict with main, and none has a verified CI result.

Fix first:

1. The repository was publicly cloneable by anonymous access. The owner has since confirmed that public visibility was intentional at DeepSeek's request; this is therefore recorded as an owner-controlled visibility decision, not an accidental change. Continue checking for exposed secrets or sensitive data.
2. Screens opened blank on main and on PRs 169, 170, 171, 172 and 175. Only PR 173 showed them all.
3. Scans silently lost coverage when responses were slow or a candle closed mid-scan.
4. BTCUSDT could never receive BUY or SELL.
5. A Binance Futures research route had no private-mode or data-clearance gate.

What holds up: no lookahead was found in the PR 175 backtester, the scan routes failed closed behind private mode and both Futures flags, and no token or private-key pattern appeared in Git history. These are bounded audit findings, not a full security certification.

## 2. Repository and branch state

| PR | Head | Commits ahead of main | Conflicts with main in | Relationship |
|---|---|---:|---|---|
| 169 | 59dd8d06 | 137 | index.html, styles.css | Fully contained in 173 and 175 |
| 170 | ff7f847f | 127 | index.html, styles.css, dark-theme test | Contained in 171; 12 commits not in 173/175 |
| 171 | 93d836f9 | 141 | same three | 26 commits not in 173/175 |
| 172 | 090dba1e | 142 | index.html, styles.css | 7 commits not in 173/175 |
| 173 | 8be555a6 | 159 | all three | Dashboard candidate |
| 175 | 6fdc6f1c | 165 | all three | Backtester candidate; broken CSS |

All six forked from 4f3ef6bc; main had 11 newer commits, including a separate Spot backtester and `/api/v1/scanner/backtest/{symbol}`.

**Not verified:** PR open/closed/draft status, CI results, and the production site. The audit tools could not open those pages.

### Test results in the audit environment

FastAPI was not installed in the audit environment and package installs were disabled, so API tests did not run. The five failures on each branch were in `test_coin_comparison.py`; the two error lines inspected were the missing FastAPI import.

| Branch | Python passed | Failed | Files that could not load | Node tests |
|---|---:|---:|---:|---|
| main | 319 | 5 | 16 | 42 pass |
| 169 | 414 | 5 | 17 | 46 pass |
| 170 | 415 | 5 | 16 | 42 pass |
| 171 | 429 | 5 | 16 | 42 pass |
| 172 | 417 | 5 | 17 | 46 pass |
| 173 | 415 | 5 | 17 | 45 pass |
| 175 | 433 | 5 | 17 | 45 pass |

## 3. Verified completed work

- [Read] PR 175 uses only candles closed at or before the signal time and enters at the next 15m open.
- [Read] Its stop fills at the bar open when price gaps through, stop wins over target in the same bar, and sizing includes fees and stop slippage.
- [Read] Its out-of-sample half runs as one continuous simulation.
- [Read] Candle validation rejects gaps, duplicates, misalignment and bad OHLC without repairing them.
- [Read] Futures scan creation and result routes require private mode and both Futures flags. Scanner responses are no-store.
- [Read] Private mode requires a password of 16+ characters and uses constant-time comparison.
- [Read] The scanner reserves request weight before each call and stops on 403, 418, 429, 451 and 5xx. There is no Spot or other-provider fallback.
- [Run] With fast simulated responses, a 50-pair job completed through the real job store and worker (150/150 candle sets).
- [Run] No duplicate HTML IDs and no page errors on load in PRs 169, 170, 173, 175.

## 4. Critical defects

### C1. Research screens open blank [Run]

- **Evidence:** headless Chromium, menu click, then visibility check.

| Screen | main | 169/172 | 170/171 | 173 | 175 |
|---|---|---|---|---|---|
| Whole-market scanner | blank | blank | blank | works | blank |
| Futures research | blank | blank | blank | works | blank |
| Futures scanner | absent | no menu entry | blank | works | blank |

- **Root cause:** `app/web/styles.css` line 62 lists which section each `body[data-view=...]` shows. The missing IDs stay `display:none`.
- **Impact:** the main research features cannot be used.
- **Fix:** take PR 173's selector list (it differs from 175 on that line).
- **Verify:** a browser test that opens every RESOURCE_ITEMS entry and asserts its section is visible (`audit_views.py`).

### C2. Scan coverage collapses when the provider is slow [Run]

- **Evidence:** 100 pairs, simulated latency per request:

| Latency | Candle sets collected | Skipped as stale ticker |
|---:|---:|---:|
| 0 s | 295 of 300 | 0 |
| 0.4 s | 225 of 300 | 75 |
| 0.8 s | 111 of 300 | 189 |

- **Root cause:** tickers are fetched once, but `BinanceFuturesCandleScanner.scan` rechecks their age (90 s limit) before each later market. Requests are sequential.
- **Impact:** lower-ranked contracts are never analysed. Real latency from Render was unmeasured.
- **Fix:** apply ticker freshness once, at ranking time, and record that time. Candle freshness is already validated separately. Do not add concurrency to work around this.
- **Verify:** injected clock at 0.8 s per request; 100 fresh-at-discovery pairs all get requested.

## 5. High-priority defects

### H1. A candle closing mid-scan disqualifies remaining symbols [Run]

- **Evidence:** server time 1 s before a 15m boundary, klines returned after it: 15m: ('partial', 99).
- **Root cause:** scan uses one server time for the whole run. `_fetch_candles` asks for limit+1; after a boundary only 99 rows close before that time.
- **Impact:** symbols fetched after the boundary become unavailable.
- **Fix:** request limit+2 (check the weight band: 102 rows costs the same as 101), then keep the last limit closed bars.
- **Verify:** the boundary case returns available, 100 rows.

### H2. BTCUSDT can never be BUY or SELL [Run]

- **Evidence:** 1h and 4h relative return is 0.0; a BTC-versus-BTC backtest of 1,000 bars gave 0 candidates.
- **Root cause:** `evaluate_futures_research_signal` needs relative return >0 or <0, and BTC is compared with itself.
- **Impact:** the largest market always reads WAIT, which looks like a real verdict.
- **Fix:** when symbol equals benchmark, skip that filter and say so in reasons. Bump the ruleset version.
- **Verify:** a bullish BTC fixture yields BUY; an altcoin still needs relative strength.

### H3. Old results never expire [Run + Read]

- **Evidence:** a 30-day-old candle section validates as valid.
- **Root cause:** the pipeline calls `validate_futures_candle_section` without `now_ms`, so age is measured against receipt time. Stored and resumed results keep their labels.
- **Impact:** `/latest` or a resumed job can present old BUY/SELL labels. The UI shows generation time but no expiry.
- **Fix:** add `valid_until` per result; mark expired on read; refetch or invalidate old checkpointed candles on resume.
- **Verify:** read a stored result two intervals later; no row is still eligible.

### H4. Chart links open a hidden section [Run]

- **Evidence:** `/?futures=ETHUSDT#futures-research` sends the Futures request, but the section stays invisible on 169, 173 and 175.
- **Root cause:** the deep-link code in `app.js` scrolls and loads without calling `openResource('futures-research')`.
- **Fix:** call it. Consider loading only on button press.
- **Verify:** browser test on the URL asserts the chart is visible.

### H5. Checkpoints are near the size limit and very write-heavy [Run]

- **Evidence:** 100 pairs: 12.1 MB checkpoint and 12.7 MB final result against a 16.8 MB cap; about 4.3 GB of JSON serialised across 707 writes. 50 pairs: about 1.1 GB. The database was 34.7 MB after one 100-pair job.
- **Root cause:** `persist` in the scanner rewrites all candles before and after each request. No job retention in `app/scan_jobs.py`.
- **Impact:** slow scans (which worsens C2), disk growth, and job failure if rows grow past the cap.
- **Fix:** one row per symbol/interval, a small weight counter, and keep only the last N jobs.
- **Verify:** bytes written grow linearly with pairs; restart test still resumes.

### H6. Three backtest engines, two that ignore stop gaps [Run + Read]

- **Evidence:** in `futures_walk_forward_backtest.py`, a bar opening at 90 with a stop at 98.53 filled at 98.50.
- **Root cause:** `raw_exit = stop_price`. `scanner_backtest.py` on main has the same pattern [Read].
- **Impact:** losses are understated, and the engines give different answers.
- **Fix:** keep `usdm_futures_backtest.py`; move funding support into it from the older Futures engine; delete or relabel the others.
- **Verify:** gap fixtures for long and short.

## 6. Medium-priority defects

| ID | Finding and evidence | Root cause and impact | Fix | Verify |
|---|---|---|---|---|
| M1 | [Run] A corrupt job database raises DatabaseError | [Unverified] The startup hook opens it, so the whole app would likely fail to boot | Quarantine the file, start with scanner disabled | Boot with a garbage file |
| M2 | [Read] ScanJobWorker._loop does not guard claim or recovery | A SQLite error kills the thread; jobs wait until another request restarts it | Catch, log, back off | Inject a locked-database error |
| M3 | [Read] Provider cooldown is held in process memory | After a restart, a new job can call Binance during a 418 ban | Persist cooldown_until | Restart during simulated 418; no call made |
| M4 | [Read] Render Free loses local SQLite on redeploy, restart or spin-down | Job history and checkpoints are not durable there (Render docs) | Say so in the UI and docs; do not claim restart recovery on this plan | Documented limit |
| M5 | [Read] Default weight budget 342 covers 50 pairs only | API calls with max_pairs=100 return partial by default | Derive the budget from pairs, within the cap | 100-pair default request completes |
| M6 | [Run] candle_limit 35 or 50 changes indicators: MACD histogram -0.114 (35), -0.085 (50), -0.060 (600 bars) | Short seed window; live labels can differ from backtest. At 100 bars I saw no sign flips in 400 samples | Require at least 100 | Parity test, live window against backtest |
| M7 | [Read] Live accepts a last candle up to 2 intervals old; backtest requires under 1 | A missing latest bar can pass live | Use one shared rule | Fixture missing the newest bar |
| M8 | [Read] PR 175 has one 50/50 holdout; folds only slices reporting | It is not walk-forward validation. 5,000 15m bars is about 52 days | Rolling windows over longer history, or rename | Fold boundaries in output |
| M9 | [Read] main Spot backtest at 500 bars leaves 50 in-sample; route has no request budget | Weak sample; repeated calls spend provider weight | Raise the history floor; add a budget rule | Unit and middleware tests |

Low: the landing page makes 5 API calls on load [Run], so any claim of zero requests is wrong. Ruff with default settings reports 260 to 294 findings (not triaged), and CI runs no lint.

## 7. Security findings

| ID | Severity | Finding and evidence | Root cause and impact | Fix | Verify |
|---|---|---|---|---|---|
| S1 | High / owner decision | [Run] Repository was publicly cloneable | Repository visibility setting; code and audit notes are visible to anyone. Owner later confirmed public visibility was intentional at DeepSeek's request. | Keep visibility as an explicit owner decision; audit for exposed secrets and sensitive data. | Review repository settings and scan current history/content for secrets |
| S2 | High | [Read] GET /api/v1/research/binance-futures/{symbol} checks no mode or clearance flag | On a public deployment, anyone can relay Binance Futures data (live state unverified). Budget is 12 per minute | Require private mode and clearance | Public mode returns 404, zero upstream calls |
| S3 | Medium | [Read] Scan POST takes only query parameters, with Basic auth and no CSRF check | [Unverified in a browser] A cross-site form could start scans with cached credentials | Require a custom header and check Origin | Cross-origin form POST gets 403 |
| S4 | Low | [Read] Auth middleware runs outside the budget middleware | Failed logins are not rate limited | Limit failed attempts | Repeated 401s become 429 |
| S5 | Low | [Read] CORS allows POST and Authorization; docs say GET/OPTIONS only | Wider than documented; no credentials mode | Narrow it or update docs | CORS test |

The audit found no localStorage or sessionStorage use in `app.js`, and dynamic Futures values passed through an escaping helper where inspected. This was not a full XSS or logging review.

## 8. Quantitative research findings

- No performance evidence exists. The audit ran only synthetic data. No real historical backtest was in the work inspected.
- The PR 175 engine has no API, script or UI caller.
- Funding: missing from PR 175, present in the older engine.
- Liquidation and maintenance margin: not modelled. Less material at the 1x default, but state it.
- Spread and market impact: only fixed slippage.
- Drawdown: measured at trade close, so intrabar drawdown is understated.
- Universe: single symbol; survivorship and delisting bias uncontrolled.
- Sample size: results under 30 out-of-sample trades are flagged insufficient. 30 is a floor for review, not proof.

## 9. Reproducible test cases

Run from a checkout of PR 175. The three scripts are stored alongside this report under `docs/audit/2026-12-26/scripts/`.

| Command | Reproduces |
|---|---|
| `python docs/audit/2026-12-26/scripts/audit_scanner.py` | C2, H2, H5, M1 |
| `python docs/audit/2026-12-26/scripts/audit_parity_backtest.py` | H1, H2, H6, M6 |
| `python -I docs/audit/2026-12-26/scripts/audit_views.py <checkout>` | C1 |

Minimal H2 check: build identical candle series for symbol and benchmark, run `run_usdm_futures_backtest('BTCUSDT', s, s)`; BUY and SELL counts are both 0.

**Execution requirements:** use the matching historical checkout and install the repository's declared development/test dependencies, including FastAPI and Playwright where needed. These scripts are audit reproductions, not production tests. The scanner/backtest scripts generate simulated exchange data; they do not call Binance or establish live market behavior.

## 10. Files and functions affected

| File | Function or area | Findings |
|---|---|---|
| app/web/styles.css | line 62 view selectors | C1 |
| app/analysis/binance_futures_candle_scanner.py | scan, persist, _fetch_candles | C2, H1, H5 |
| app/analysis/futures_signal_eligibility.py | evaluate_futures_research_signal | H2 |
| app/analysis/futures_scan_signal_pipeline.py, futures_candle_quality.py | freshness | H3, M7 |
| app/web/app.js | ?futures= handling | H4 |
| app/scan_jobs.py | store, worker loop | H5, M1, M2 |
| app/analysis/*backtest*.py | exits, folds | H6, M8, M9 |
| app/main.py | research route, scan POST, CORS | S2, S3, S5 |

## 11. Merge and deployment blockers, and order of work

Owner decisions: repository visibility (S1), and whether the public Futures research route stays. Keep the Futures scan flags off until data-use clearance exists in writing.

1. Fix C1 on main as a small standalone PR, with the browser test.
2. Rebase PR 173 on main and use it as the single dashboard.
3. Add only `usdm_futures_backtest.py` and its tests from PR 175. Do not take 175's CSS.
4. Review the unique commits in 170 (12), 171 (26) and 172 (7), then close 169 to 172 with owner approval.
5. Fix C2, H1, H2, H3, H4, then H5 and H6.
6. Run the full suite in CI with dependencies installed.
7. Deploy only with owner approval, then compare the live commit with main.

## 12. Completion and readiness

The audit gave no percentage: there was no agreed weighting, and a percentage would be invented.

| Objective | State at audit snapshot |
|---|---|
| Scan USD-M perpetuals | Built on branches; not on main; no live run |
| BUY / SELL / WAIT | Works in simulation; H2, H3 open |
| 15m, 1h, 4h closed candles | Works; H1 open |
| Rank by quote volume | Works in simulation |
| Provenance and freshness | Partial: H3, M7 |
| Charts and scanner results | Only PR 173's screens open; H4 open |
| Backtest without lookahead | No lookahead found in PR 175; no real-data results |
| Unavailable separate from signals | Mostly met; H2 is an exception |

**Production readiness at the audit snapshot: not ready.** It needed the blockers above, a passing CI run, data-use clearance, one measured live scan, and a backtest on real history.


---

# Follow-up audit addendum — 26 December 2026, evening Nepal time

This addendum updates the historical snapshot above using a second read-only review of GitHub, the confirmed Render workspace, current Render documentation, and the current Binance API Market Data Terms. It does not silently replace the original audit window.

## A. Production deployment: verified current state

Render workspace **My Workspace** was explicitly confirmed by the owner. The API service `crypto-live-data-network-api` is configured as follows:

- Render Free web service, one instance, Singapore region.
- Connected to `subediujwal/crypto-live-data-network`, branch `main`.
- Build command: `pip install .`; start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
- Automatic deploys are disabled.
- Health-check path: `/api/v1/health`; public IP allow-list is `0.0.0.0/0`.
- No service-level environment-variable keys were listed by the read-only inspection. No secret values were requested or read.
- No Render Postgres or Key Value instance was listed, and the service response contained no persistent-disk configuration.

The latest inspected live deployment is `dep-dcnk83d9fdbs73e9aef0`, commit `f9eb57f43e5d62c8aa366a3bb8bc91fb812983d1`, deployed 26 December 2026. It is live and the build/deploy event succeeded. It is a `main` deployment, not the open USD-M Futures feature stack.

Render's internal health probes returned HTTP 200 for `/api/v1/health`. This is only process health: the endpoint itself says market data is `not_checked` and `live_verified=false`. It must not be presented as proof that Binance data is available or that scanner jobs work. Recent filtered log queries did not return application warning/error or non-2xx request records; this is not a substitute for a traffic, uptime, or live-provider test.

The current `main` code confirms:
- `BINANCE_DATA_ACCESS_ENABLED` and `UNIVERSE_SCAN_BINANCE_ENABLED` default to `false`.
- `APP_ACCESS_MODE` defaults to `public`; the scanner job routes separately return 404 unless private mode is configured. In private mode, the access middleware requires a configured password of at least 16 characters.
- The existing job store defaults to SQLite at `data/scan_jobs.sqlite3`.

## B. Hosting and persistence: official Render documentation

The production service's Free plan is incompatible with a guarantee that its local SQLite job/checkpoint database survives a spin-down, restart, or redeploy. Render's current documentation states that Free web services have ephemeral filesystems; local SQLite changes are lost on redeploy, restart, or spin-down. Free services spin down after 15 minutes without inbound traffic and take about a minute to start again. Free web services cannot attach persistent disks. See:

- https://render.com/docs/free
- https://render.com/docs/disks
- https://render.com/docs/deploys

A Free Render Postgres database is not a durable long-term workaround: the current documentation says it is limited to 1 GB, expires after 30 days, and has no backups. Free Key Value is memory-only and loses state on restart. Render also warns that unusually high outbound traffic, including calls to external databases or APIs, can cause a Free web service to be suspended.

**Engineering conclusion:** the current Free service cannot honestly promise durable resumable scanner jobs using local SQLite. Do not enable the long-running job scanner on this deployment while describing its checkpoint/recovery behavior as durable. Choose one of these explicit product decisions before release:
1. Use a storage/compute arrangement with durability appropriate to the job contract, after the owner approves any cost and service-provider terms; or
2. Redesign the Free-tier experience to be explicitly best-effort/stateless, with no promise that queued jobs or results survive process loss, and verify that the scan can safely complete within the hosting limits.

Do not silently create paid resources, attach a disk, or connect an external database.

## C. Binance market-data rights: current official terms

The current Binance API Market Data Terms PDF identifies itself as version 1.0, last updated 4 December 2026:

https://bin.bnbstatic.com/static/cms/cg08ou2ak0tn7mcplvfg/file/357e770240217327e18cb0709bffb5012253c00efaa7b52eb96add4d2fdb99c9.pdf

Relevant text in the document:
- Sections 2.1 and 2.4 bring developer-documentation datasets and analytics derived from them within the terms.
- Sections 3.1–3.3 state a CC BY-NC-SA 4.0 licence subject to the additional API Market Data Terms.
- Section 4.1 lists non-commercial research and personal non-production backtesting as permitted uses.
- Section 4.3 restricts hosting datasets or derivative real-time/historical data feeds, as well as commercial exploitation.
- Section 4.5 requires attribution and the same CC BY-NC-SA 4.0 licence for redistributed derivative work.
- Sections 7.1–7.2 require compliance with rate limits and prohibit scripts designed to circumvent restrictions.
- Section 8.2 prohibits implying Binance sponsorship or endorsement without written consent.

This is a material release gate for a public website/API that would serve raw observations, charts, market summaries, or derived analysis. Do not infer that a non-monetized project automatically has permission to publicly host or redistribute this content. Issue #113 records the exact clarification requested. Obtain written confirmation from Binance's licensing contact or qualified legal review for this exact owner-operated, non-monetized public website/API use case. Until then, keep the Futures data-use gates disabled and do not widen public access. This addendum records a risk and a clearance requirement; it is not legal advice or a definitive legal interpretation.

## D. Current pull-request topology and verification

The USD-M implementation is a dependency stack, not a group of independent PRs. The main feature path currently runs through:

`#157 → #159 → #161 → #162 → #163 → #164 → #165 → #166 → #168 → #169 → #173 → #178 → #179 → #180 → #181 → #182 → #183 → #185`

Important parallel or follow-up work:
- #170 and #171 are alternate/sibling dashboard branches from the #168 line; compare their unique changes with the consolidated dashboard before deciding whether they are needed.
- #172 and #175 are earlier backtest branches. The canonical backtester work was consolidated into #181; do not merge the older engines blindly.
- #186 is the isolated recovery fix based on #185. It fixes rehydration when a compact checkpoint contains an empty `results_by_symbol` map.
- During follow-up integration, a branch-retarget-only change was found not to include #186's commits or code. The fix and regression test were therefore copied into #188 itself; #188 now targets #185 and explicitly includes the recovery change alongside the canonical Futures backtester, optional caller-supplied funding cashflows, ambiguous-settlement accounting, and adverse stop-gap handling. The #188 consolidated branch must pass exact-head CI before #186 is closed as superseded.
- #177 is a separate mainline research-view visibility fix.
- #187 is a separate mainline Spot backtest stop-gap fix; it is not part of the Futures dependency chain.

Exact-head push CI was inspected for #177, #178–#183, #185, #186, #187 and #188, and successful workflow runs were present. In particular, #188's latest inspected workflow completed successfully through dependency installation, JavaScript syntax checks, coin-comparison regressions, backend tests, and frontend market-data regressions. These are repository CI results using the workflow's fixtures; they do not prove live Binance access, provider permission, production persistence, real-browser behavior, or profitability.

The canonical backtester still has material limits. Funding events are optional caller-supplied inputs; their completeness and provenance are explicitly unverified. If none are supplied, funding is omitted. Liquidation/maintenance margin, partial fills, market impact, exchange outages and intrabar mark-to-market drawdown are not fully modelled. The methodology is fixed-rules chronological train/OOS evaluation, not rolling walk-forward refitting. It remains experimental research, not evidence of a profitable strategy.

## E. Release decision and next gates

**Current release status: NOT READY.** The production API is healthy at the process level but does not run the unmerged USD-M scanner stack. The following gates remain:

1. Resolve the hosting/persistence contract without assuming that Free Render SQLite is durable.
2. Resolve Binance's public hosting/redistribution permission in writing or through qualified legal review; keep data-use flags off until then.
3. Reconcile the dependency stack in order; #188 now consolidates #186's recovery code and test on top of #185. Confirm exact-head CI before closing #186 as superseded.
4. Re-run full exact-head CI after the final integration commit; add deployment-level tests for private access, no-store responses, job lifecycle, restart behavior and storage failure.
5. Perform a permitted live-provider smoke test and validate real candle/funding provenance, coverage and freshness.
6. Obtain separate owner approval before changing production environment variables, enabling provider access, merging release PRs, or deploying.

No Render setting, environment variable, secret, billing plan, disk, database, merge, or deployment was changed during this follow-up audit.


### D1. Canonical backtester is not yet exposed through the application

A direct source inspection of `app/main.py` at PR #188's head (`fix/consolidate-futures-backtest-engines`) found no import or call to `run_usdm_futures_backtest`, and PR #188 changes no API route or frontend file. The canonical backtester is therefore currently a tested Python research module, not a user-accessible API/dashboard capability in this branch. This is not a defect if the intended first release is offline/library-only; if the product requirement includes user-triggered backtests, a separately reviewed, bounded, private-mode API/UI integration is still required. Do not imply the deployed site currently offers this backtest.


### D2. Exact-head test totals for PR #188

The successful GitHub Actions push run on PR #188 head `3838e937009227418c8c2d9c6c0539205cd463f4` was inspected at the job-log level. It reports:
- `tests/test_coin_comparison.py`: 53 passed, 5 warnings.
- Full backend `pytest -q`: 593 passed, 5 warnings.
- Frontend market-data regressions: 45 tests passed.
- The workflow also completed frontend JavaScript syntax validation.

The warnings include dependency/API deprecation notices; they did not fail this run. This is exact-head CI evidence only, not live-provider or production evidence.


## F. Alternative market-data provider review

A second provider-terms check does not reveal a simple free, public-display replacement for Binance USD-M Futures:

- **OKX:** its API Agreement identifies public endpoints for candles, funding rates, mark prices and open interest, but Section 9.4 says Market Data is for personal non-commercial trading/account management and prohibits publishing or displaying it to third parties without prior written consent. The same restriction applies to unauthenticated public endpoints. A public OKX-powered signal dashboard therefore requires written permission; public endpoint access alone is not a licence. https://www.okx.com/en-gb/help/okx-api-agreement
- **Bybit:** its API Terms prohibit repackaging/reselling API or Service Data (Section 6.7) and commercial exploitation of the APIs (Section 6.9). The reviewed text does not clearly grant this project's public website display rights, so do not treat Bybit as an automatically cleared substitute; request written clarification for the exact use case. https://www.bybit.com/common-static/compliance/legal/BYBIT/df1923006718fbba8ba70d7d762b9866.pdf
- **CoinGecko:** its current licensing guidance says paid self-serve plans include public display in customer-facing websites/apps with attribution, while redistribution/syndication is excluded without a custom licence. Its Demo/free plan does not include commercial rights. This may be a candidate for attributed aggregate market context if the selected plan and non-commercial/commercial scope are confirmed, but CoinGecko aggregate data is not a substitute for venue-specific Binance USD-M Futures candles, funding settlements, mark prices or open interest. https://support.coingecko.com/articles/1043089972-what-are-the-differences-between-commercial-and-custom-licenses and https://www.coingecko.com/en/api/pricing

**Conclusion:** do not add OKX or Bybit as a silent fallback or mix their candles/trades with Binance USD-M Futures observations. Any additional venue must have its own adapter, symbol identity, provenance, timestamps, freshness and quality checks, plus written permission for the intended display/processing model. CoinGecko may supplement general market context under the applicable plan and attribution rules, but it cannot validate a Binance Futures signal.


## G. Free external database options checked

Because Render Free cannot keep local SQLite state, two external Postgres free tiers were checked as possible *development/best-effort* alternatives. Neither is a production durability guarantee:

- **Neon Free:** 1 GB Postgres storage per project, 100 compute-hours/month, 5 GB public network transfer/month, compute scales to zero after 5 minutes of inactivity, a 6-hour instant-restore history (up to 1 GB of changes), and one manual snapshot. Automated backup schedules are not available on Free. https://neon.com/docs/introduction/plans
- **Supabase Free:** 500 MB database quota, 5 GB egress, no automatic backups, and projects can pause after a week of low activity. A paused project retains its data, but must be restored before use. https://supabase.com/pricing and https://supabase.com/kb/faqs/platform/free-project-pausing and https://supabase.com/docs/guides/platform/backups

**Assessment:** Neon is the more plausible no-cost prototype for replacing the local SQLite store because its Postgres data persists while compute sleeps and its storage quota is larger. It would still require a Postgres implementation (not just changing the SQLite path), connection pooling/retry behavior, migrations, data-retention limits, and backup/export procedures. The 100 CU-hour and 5 GB egress quotas, scale-to-zero latency, lack of automated backups, and Render's warning about unusually high outbound traffic to external databases remain constraints. Supabase is also viable for experimentation but has less database quota and no automatic backups on Free.

Neither service has been connected, and no account, database, secret or billing setting was changed. Do not connect either service until the owner explicitly selects the provider and accepts its terms/limits. For production-grade scanner job recovery, a paid or otherwise backed-up database/compute arrangement is still the safer target.


### D3. Follow-up branch integration correction (26 December 2026)

A direct compare of the #188 head against the retargeted #186 base showed the branches had diverged (`ahead_by=18`, `behind_by=2`) and the #188 source still contained the old empty-dictionary early return. Retargeting a pull request does not transplant commits into its head branch. The #186 versions of `app/scan_jobs.py` and `tests/test_scan_jobs.py` were therefore applied to the #188 head, and #188 was retargeted back to #185. The resulting source compare is now a straight-ahead stack from #185 with the recovery fix included. The updated code commit `c022103fc90493b1733b084b5af5d44fc4e84a4f` triggered GitHub Actions run 5527; at the time of this note, dependency installation, JavaScript syntax checks and coin-comparison regressions had passed, while the backend suite was still running. This is not yet a passing full-suite result.


### D4. Backtest API and dashboard integration follow-up (26 December 2026)

The earlier D1 finding that the canonical backtester was not exposed is now addressed in a separate draft dependency PR, #200:
- Adds `POST /api/v1/scanner/scans/{scan_id}/backtest/{symbol}`, restricted to private owner mode and the existing USD-M Futures scan/data-use gates.
- Requires a completed Futures scan and reuses only that scan's stored asset and benchmark candles; it does not perform another market-data request.
- Adds a manual dashboard action on eligible BUY/SELL candidate cards and displays out-of-sample trade count, net return, win rate, profit factor and maximum drawdown.
- Discloses that funding events are not supplied, liquidation/maintenance margin and market impact are not fully modelled, and results are research-only, not live-verified, and do not create orders.
- Adds route tests and documents the feature in `docs/USDM_FUTURES_PRIVATE_SCAN_JOB.md`.

Exact-head CI evidence:
- PR #200 head `321c736b7ecf0a2f4936bc95c4e7120decd48a42`: specialized Futures API/engine tests and full backend suite passed (run `51937126085`); the general Tests workflow and specialized PR workflow also passed (runs `51937130948`, `51937130977`).
- Earlier code head `5c0d1d7950b925a0cf538fc093fc84c326bd7f42` additionally passed frontend JavaScript syntax and frontend market-data regression checks (run `51937021919`).
- PR #200 remains an open draft, based on PR #188's branch. No merge or deployment was performed.

### D5. PostgreSQL readiness and migration CI follow-up (26 December 2026)

PR #191 now includes a storage readiness probe at `GET /api/v1/ready`, distinct from process liveness `/api/v1/health`. It returns 503 when the configured scan-job store is absent or unreachable and does not leak connection details. Tests cover uninitialized storage, successful connectivity, and sanitized database errors.

The latest PR #191 head `f82fd55b9b1c3e7a7c55e7070458eb047178085a` passed both push and pull-request migration workflows (runs `51934885468` and `51934890348`). The suite includes PostgreSQL 16 migration/schema checks, idempotent migration, foreign-key cascade and active-job uniqueness checks, SQLite regressions, PostgreSQL outage/failure handling, migration DSN/TLS validation and readiness tests.

PR #191 remains an open draft and depends on the canonical Futures branch. It is not merged or connected to production.

### D6. Current integration and release boundary

At this checkpoint, PR #188, #191 and #200 are all open and unmerged. Their source branches report mergeable, but mergeability is not the same as integration or production validation. The application is still deployed from `main`; the live Render service has not been modified by these changes.

The critical release gates remain:
1. Resolve Binance's written data-use permission for the exact public/private hosting, display and derived-analytics use case; keep the provider/data-use flags disabled until then.
2. Select and explicitly authorize a durable PostgreSQL provider/plan; Render Free's ephemeral filesystem is not a durable SQLite queue.
3. Merge the dependency chain only after owner approval and final base-branch CI/security review.
4. Configure production secrets and storage without exposing credentials; perform migration, restart/recovery and queue-concurrency checks.
5. Deploy deliberately and verify actual upstream market-data provenance, freshness, API readiness, scanner completion, and dashboard rendering on the live service.

No production deployment, provider account, paid resource, environment variable, database credential, or data-use gate was changed in this follow-up. The backtest integration is offline-CI verified, not live-data verified. No profitability or trading-readiness claim is supported.


### D7. Latest HTTP-level owner-authentication regression (26 December 2026)

PR #200 was strengthened with HTTP-level tests on head `e1725189ae62db7367081ffd1942f65c716d1476`:
- An unauthenticated request to the actual FastAPI route is rejected with HTTP 401 and a Basic authentication challenge.
- A valid owner Basic credential reaches the route and receives a no-store, research-only response.
- Out-of-range leverage is rejected by FastAPI with HTTP 422 before scan storage is accessed.
- The specialized Futures API/engine tests and full backend suite passed on both push run `51937434843` and pull-request run `51937439920`. The general workflow passed frontend JavaScript syntax, backend and frontend market-data regressions in run `51937439893`.

The new tests verify the HTTP middleware boundary, not just direct Python function calls. PR #200 remains an open draft based on PR #188; no production deployment was performed.


### D8. Confirmed Render workspace and production boundary (26 December 2026)

The user confirmed use of Render workspace `My Workspace` (`tea-dcmdt4e1egvs73e5mtig`) for a read-only production audit. Current observations:
- API service `crypto-live-data-network-api` (`srv-dcme15bl550s738dak50`) is a Free web service in Singapore, one instance, connected to repository `subediujwal/crypto-live-data-network`, branch `main`.
- Build command: `pip install .`; start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`; configured HTTP health path: `/api/v1/health`.
- Automatic deploys are disabled; public IP allowlist is `0.0.0.0/0`.
- No service-level environment-variable keys were returned by the Render listing. This does not enumerate values inherited from environment groups.
- No Render PostgreSQL instances exist in this workspace.
- Latest inspected deploy `dep-dcnk83d9fdbs73e9aef0` is `live`, built from main commit `f9eb57f43e5d62c8aa366a3bb8bc91fb812983d1`.
- Read-only Render error-log and HTTP 500/502/503 request queries returned no matching records. CPU and memory time-series were returned; HTTP request-count and latency series were empty, so traffic/latency conclusions cannot be drawn.
- Repository inspection of current `main` confirms it does not contain the new Futures scanner identifier or the PostgreSQL readiness route. A matching generic backtest route string elsewhere must not be mistaken for the new scan-bound Futures API in PR #200.
- Direct HTTP verification of `/api/v1/health`, `/api/v1/ready`, and `/openapi.json` could not be completed from the audit runtime because outbound DNS resolution failed; the web retrieval path also reported the service URL inaccessible. Render's deployment state is not a substitute for an end-to-end HTTP check.

### D9. Dependency-chain integration status

A fresh GitHub pull-request read confirms that the Futures scanner dependency chain remains unmerged. PRs #157, #159, #161–#166, #168–#169, #173, and #178–#185 (including #188) remain open; their branches form a stacked sequence rather than independent changes. PR #191 and #200 are also open drafts, based on the #188 branch. GitHub reports the inspected PRs as mergeable, but no branch has been integrated into `main`.

The dependency chain therefore requires a controlled bottom-up integration, with CI re-run against each updated base. A green PR check against its stacked feature base is not equivalent to a green check on `main`. No merge was performed during this read-only audit.

### D10. Authorization boundary

The user confirmed the Render workspace only for the read-only production audit. That confirmation is not an instruction to change Render configuration, provision a database, add secrets, change access controls, merge the stacked PRs, or deploy. Those actions remain outside the authorized scope until separately approved. Binance market-data gates must remain disabled pending written permission for the intended data use.
