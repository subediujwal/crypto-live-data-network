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
