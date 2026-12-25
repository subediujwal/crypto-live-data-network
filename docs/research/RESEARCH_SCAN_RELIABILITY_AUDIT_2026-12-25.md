# Research scan reliability audit — 2026-12-25

## Executive status

**Not complete.** The reliability implementation is in draft PR #121 on `fix/research-scan-reliability`. The live Render service is still running the older `main` deployment. No code from this branch has been deployed, no current five-symbol live scan has been independently verified, and no automated test suite has executed successfully in GitHub Actions.

This audit supersedes earlier intermediate status notes in `RESEARCH_SCAN_HTTP_503_DIAGNOSTIC_2026-12-25.md` where they describe older branch heads or partial fixes.

- Repository: `subediujwal/crypto-live-data-network` only.
- Pull request: [#121](https://github.com/subediujwal/crypto-live-data-network/pull/121), base `main`, branch `fix/research-scan-reliability`, draft/open.
- Audited branch head at this record: `4d1fb72d16e0b525fbcb109b8e7bee96889e6967`.
- Incident: [Issue #120](https://github.com/subediujwal/crypto-live-data-network/issues/120), remains open.
- Production Render deploy: `f36c456d9daba2ee373a981953fba6f6c0f85a5e` (`main`, completed 2026-12-25 13:18:26 UTC). The service is free-tier, in Singapore, and `autoDeploy=false`.
- No paid service, plan, resource, trading action, secret, or production deployment was used or changed.

## What the original evidence does and does not establish

The archived `docs/research/latest.json` on `main` was generated at `2026-12-24T17:52:54.268605Z`. It contains:

| Measurement | Archived evidence |
|---|---:|
| Requested symbols | 5 |
| Successful reports | 0 |
| Reported failures | 5 |
| Symbols | BTCUSDT, ETHUSDT, BNBUSDT, XRPUSDT, SOLUSDT |
| Recorded publisher-side result | HTTP 503 for each symbol |
| Fresh symbols established by that artifact | 0 |
| Candle/source body or Retry-After retained | No |

The archived publisher only saved the string `HTTPError: HTTP Error 503: Service Unavailable`. The body and `Retry-After` were lost. That error was observed by the publisher while calling the network's research-summary API; the API can return 503 after primary Binance plus Bybit fallback both fail validation or fail upstream.

**The historical file does not identify the underlying cause.** It does not establish whether Binance, Bybit, DNS, regional access, an HTTP gateway, a malformed/incomplete candle window, or a timeout caused the failure. There is no evidence in that artifact from which to select one of those explanations. A root cause for the original provider failure therefore remains unconfirmed.

The archived report is historical, not a current market-data result. Render's available application logs show repeated `GET /api/v1/health` health checks returning 200; the filtered query for `/api/v1/research/summary/*` returned no application requests in the inspected period. A healthy process check is not proof of exchange connectivity or research-scan success.

## Implementation changes on PR #121

### Exchange adapter diagnostics and access policy

- Binance and Bybit adapters retain the upstream HTTP status, bounded response-body detail, and `Retry-After` value. JSON bodies are captured as structured detail; non-JSON response text is bounded before reporting.
- Network errors include a bounded reason/type where available; malformed or invalid payloads remain failures, not successes.
- Binance enforces a shared request lock/cooldown after explicit 403/418/429/451 responses. Bybit has equivalent serialized requests and venue-wide cooldown handling for HTTP/API-level access and rate responses.
- Bybit V5 `retCode`/`retMsg` values are retained and selected rate/access codes are classified for diagnostics.
- The research route does not use Bybit to evade Binance 403/418/429/451 responses. Fallback remains possible for appropriate transient/provider or data-validation failures and is separately attributed.
- If both candle venues fail, the API response retains Binance and Bybit errors independently and propagates a meaningful status and retry header where available.

### Candle integrity and event-time freshness

- Research requests use exchange server time to assess candle finality; candle timestamps are not treated as latest-trade timestamps.
- The research path validates symbol, timeframe, requested candle coverage, timestamp parsing/alignment, fixed-interval continuity, close-time convention, finality flags, OHLC relationships, finite/positive OHLC values, non-negative volumes, future-dated opens, and age of the latest completed candle.
- A malformed, incomplete, stale, or discontinuous candle window cannot be converted into a successful report merely because an HTTP request returned data.
- Latest-trade observations are fetched from the same venue as the candle window. A Binance candle set is not paired with a Bybit trade, or vice versa.
- Bybit recent-trade responses now include the same normalized freshness structure as Binance, with exchange event time, receipt time, event age, maximum permitted age, symbol, venue, price, and size evidence.
- The publisher independently checks same-symbol/same-venue identity, exchange event timestamp, receipt timestamp, report generation time, measured event age, maximum-age policy, event verification flag, and positive price/size before counting a trade as fresh.

### Aggregate scan, report and cache semantics

- Each configured symbol is attempted independently; a failed symbol does not prevent recording the others.
- Reports distinguish successful candle research from fresh same-venue trade verification. A five-symbol candle-only result is **partial**, not complete.
- `completed` requires valid candle research and fresh same-venue trade evidence for all five configured symbols.
- Report counts include requested, successfully scanned, failed, fresh-event verified, unverified-freshness, and fallback-symbol counts.
- Reports expose attempt time, last valid scan time, last complete fresh scan time, actual source venues, cache status/age, per-symbol candle-cache status/age, freshness warnings, and provider diagnostics.
- Publisher history and `latest.json` include data status and exact per-symbol failures. `last-successful.json` is only replaced by a complete fresh five-symbol scan and is retained through partial/unavailable attempts.
- Duplicate, unrequested, or contradictory error entries are filtered from the per-symbol failure count.
- Aggregate API scans have a 120-second overall deadline; remaining unattempted symbols are explicitly marked unavailable with `scan_deadline_exceeded`.
- The hourly report/history API lock wait is limited to five seconds and returns HTTP 503 plus `Retry-After: 5` if another scan currently holds the lock.
- The hourly report endpoint has a shared bounded request budget, separate from the research-summary budget, to discourage repeated expensive scans from exhausting other analysis routes.

### Hourly scheduling and dashboard

- The PR branch's `.github/workflows/hourly-research.yml` declares a schedule at minute 17 of every hour, serializes the scheduled workflow, records reports, and fails the workflow if the report is not complete.
- **This schedule is not active on `main`.** The current main-branch workflow remains manual-dispatch only until the PR is reviewed and merged. A schedule in a draft branch is not a running schedule.
- The dashboard now displays actual source venue per symbol, event/candle ages, freshness state, fallback use, cache state, counts, last attempt/success/complete timestamps, and bounded upstream error details.
- The frontend no longer labels a Bybit fallback as Binance data. UI text explicitly describes the hourly archive schedule as pending release.
- Frontend request timeout is aligned with the 120-second aggregate deadline plus response overhead.

## Verification record

### GitHub Actions

The most recent exact-head workflow run observed for the audited head was run `51811133037` (PR event, head `4d1fb72d16e0b525fbcb109b8e7bee96889e6967`). It concluded `failure` at 2026-12-25 16:00:56 UTC. Its job record contained `steps: null`, no logs, and no evidence of test execution. Earlier attempts show the same runner-allocation failure pattern (`runner_id=0`, empty runner name, no steps).

A rerun of failed jobs was requested for run `51811133037`; its result is pending re-check. A GitHub Actions job that fails before a runner executes a step is **not** a test failure, but it is also **not** a pass. No Python or frontend test suite is claimed as executed or passed.

A static JavaScript parse check using the current PR-branch contents succeeded for both `app/web/app.js` and `tests/frontend_market_data.test.cjs`. This establishes syntax parsing only; it does not establish runtime behavior or replace the frontend tests.

### Live API and exchange checks

A fresh read-only request to the Render API and separate public Binance/Bybit endpoints could not be made from the current execution environment because DNS resolution of the Render and exchange hostnames failed there. The web retrieval path also could not open the Render API URL. This is a limitation of this verification environment; it is not evidence that the Render service or the exchanges are down.

Consequently, no current live measurements are available:

| Symbol | Request attempted against live Render API | Current scan success | Fresh trade verified | Actual source | Fallback |
|---|---:|---:|---:|---|---|
| BTCUSDT | No — DNS/tool access blocked | Unverified | Unverified | Unknown | Unknown |
| ETHUSDT | No — DNS/tool access blocked | Unverified | Unverified | Unknown | Unknown |
| BNBUSDT | No — DNS/tool access blocked | Unverified | Unverified | Unknown | Unknown |
| XRPUSDT | No — DNS/tool access blocked | Unverified | Unverified | Unknown | Unknown |
| SOLUSDT | No — DNS/tool access blocked | Unverified | Unverified | Unknown | Unknown |

No current success count, current failure count, current provider status code, current event timestamp, or current exchange source is inferred or invented.

### Production

Render's inspected live deploy record remains on commit `f36c456d9daba2ee373a981953fba6f6c0f85a5e`, not the audited PR head. The production service was not modified or deployed. Its market-data behavior therefore cannot be inferred from the PR-branch implementation.

## Remaining work and completion checklist

- [ ] Obtain an Actions runner for the exact PR head and execute the full Python and frontend test suites. Investigate the repository/account-level runner allocation blocker without enabling paid capacity.
- [ ] Fix any real test failures revealed once tests execute; rerun the full suite on the final branch head.
- [ ] From a network environment that can resolve the configured hosts, call the Render research-summary endpoint for each of the five symbols individually and save HTTP status, headers, response body, source venue, validated candle count/coverage, exchange server time, latest completed candle age, latest-trade event time/age, and fallback usage.
- [ ] Call the actual hourly API endpoint and verify the response's exact scan counts, timestamps, freshness classification, and generated research content.
- [ ] Run the hourly publisher end-to-end against the live API. Confirm `latest.json`, `history.json`, and `last-successful.json` semantics using actual source evidence, not fixtures.
- [ ] Merge/activate the hourly workflow only after code review and successful CI. Verify a real scheduled run on `main`; workflow metadata alone is not proof of scheduling.
- [ ] Obtain explicit approval before any production deployment. After approval, deploy the verified commit and independently confirm Render reports that exact commit as live.
- [ ] Close Issue #120 only after CI, all five live scans, the scheduled archive, and authorized production verification are complete.

## Current conclusion

The PR now contains substantial reliability, data-integrity, diagnostics, scheduling, and dashboard corrections. However, the incident is **not verified solved**: the original archived 503 cause is unknown, the exact-head CI job has not executed tests, current exchange/Render API reads are blocked by DNS from this environment, the hourly schedule is not yet active on `main`, and production is still on the older deployed commit. Keep PR #121 and Issue #120 open; do not report the network as operationally fixed until the outstanding evidence above exists.


## CI follow-up after the audit draft

The audit document itself was committed as `17f35900594856e83dc0972f365415ae3f589004`. GitHub Actions then created exact-head run `51811245580` (run number 3872) for that PR head. Its only job (`160176528022`) ended with conclusion `failure`, but its job payload again had `steps: null` and no logs. The earlier run `51811133037` was also rerun (attempt 2); it again failed before any step execution. This confirms the test suite still has not run; it does not expose a failing assertion or a code-level test failure.

The current PR branch head after these documentation additions is the value reported by the PR #121 API; verify it before any subsequent edit. The PR remains draft/open and mergeable. No production deployment occurred.


## Latest head check — 2026-12-25 16:02 UTC

After the preceding documentation commit, the PR #121 API reported branch head `9360fac717b981183e45e956b9f2a26a778a2706`, still draft/open and mergeable. The exact-head Actions run was `51811312254`; it completed with conclusion `failure` at 16:02:17 UTC. Its only job (`160176742822`) again returned `steps: null`, no logs. The failure occurred before tests executed. Treat this as runner provisioning failure evidence, not a red test result and not a passing test result.


## Cached-event freshness follow-up — 2026-12-25

A final review identified that a successful recent-trade observation could age past 30 seconds while its hourly aggregate report remained inside the one-hour cache TTL. That would preserve an old `live_verified=true` flag beyond its validity window. The branch now rechecks same-symbol/same-venue trade identity, event timestamp, receipt timestamp, declared freshness age, and the 30-second maximum before serving any cached report that contains a verified trade. If any previously verified event has expired or its metadata is inconsistent, the cached report is not served and the API performs a new scan. A dedicated test mutates a cached event timestamp into the past and asserts that a new five-symbol scan is performed.

The dashboard now adds `cache_age_seconds` to the stored event age before assigning the `FRESH EVENT` state or showing event age. It therefore does not keep displaying an old cached event as current.

The current code head at this follow-up was `3bc47e721771ab179f2060fccaf46751294ade4c`. Exact-head Actions run `51811552442` ended in failure before executing any steps; its job payload had `steps: null` and no logs. The updated frontend app and frontend test source both passed a static JavaScript syntax parse check. No test suite ran and no live scan was verified.


## Scheduling fallback investigation and latest adapter check — 2026-12-25

The connected Render workspace was checked read-only:
- No Render Cron Job service exists.
- No Render Workflow is registered.
- Render's official Cron Jobs documentation states that Cron Jobs are billed by running time with a **$1/month minimum per cron service**; Render's Free plan documentation excludes Cron Jobs from the free-instance service types. See [Render Cron Jobs](https://render.com/docs/cronjobs), [Render free services](https://render.com/docs/free), and [Render pricing](https://render.com/pricing). No Render Cron Job or paid alternative was created.
- GitHub documents that private repositories receive included Actions compute according to the owning account's plan, while additional usage may be billed. The connected GitHub tooling does not expose that account's allowance/usage. Thus the runner-allocation failure cannot be attributed to exhausted minutes, account billing, or any other specific cause from current evidence. See [GitHub Actions billing and usage](https://docs.github.com/en/actions/concepts/billing-and-usage).
- The existing scheduled GitHub Actions workflow on this PR branch remains the only already-integrated scheduling path that does not add an external paid service; it is not active until reviewed/merged to `main` and still requires a working runner.

Bybit recent-trade parsing now requires the response row to explicitly include the requested symbol; a missing or different symbol is rejected. This avoids assigning a queried symbol to malformed provider evidence. A specific regression test was added.

At this check, PR #121 head was `382bb985876e57bb5fe06122d688ba323b356f6e`, open/draft and mergeable. Exact-head run `51811693376` concluded failure; its job `160177956786` had `steps: null` and no logs. The Python/backend/frontend tests remain unexecuted. The frontend files still pass static JavaScript parser checks only.

## Historical Render request trace — 2026-12-24

Additional Render application logs and the exact deployed source were inspected after the first audit draft.

- Deploy dep-dcmlj7flot8c73a79us0 was live on b59541ace443f72e92504773c18f96427c7bc421 from 2026-12-24 17:43:34 UTC.
- Between 17:52:11 and 17:52:54 UTC, Render's Uvicorn app logs recorded two HTTP 503 completions for each research-summary route, all five symbols. The second request for every symbol followed the first by about eight seconds, matching the deployed publisher's fixed 8-second retry.

| Symbol | First 503 (UTC) | Retry 503 (UTC) |
|---|---|---|
| BTCUSDT | 17:52:11.577624 | 17:52:19.815280 |
| ETHUSDT | 17:52:20.060902 | 17:52:28.806483 |
| BNBUSDT | 17:52:29.035455 | 17:52:37.264740 |
| XRPUSDT | 17:52:37.496894 | 17:52:45.721419 |
| SOLUSDT | 17:52:45.957785 | 17:52:54.178081 |

### Historical deployed code path

Inspection at the exact deployed commit b59541ace443f72e92504773c18f96427c7bc421 establishes that the then-deployed get_research_summary route fetched a Binance recent trade and then Binance Spot klines. It had no Bybit candle fallback. The latest-trade failure was recorded as trade_error, but the subsequent kline request continued. Both requests used the same Binance adapter and its shared process-level cooldown.

The same commit's _upstream_http_error mapped Binance HTTP 418 and 429 to public HTTP 503; other ExchangeDataError statuses mapped to 502. The historical Binance adapter classified 418/429 as rate-limit/IP-restriction responses and used a shared cooldown of 120 seconds for 418 or 60 seconds for 429 when Retry-After was absent. Thus a 418/429 on the first recent-trade request could have set the shared cooldown, causing the following kline and later symbol requests to fail with the same upstream status. The observed five-symbol 503 sequence within about 43 seconds and the eight-second retries are consistent with this mechanism.

### Root-cause assessment

**Strongest hypothesis: Binance HTTP 418 or 429 rate limiting/IP restriction triggered the shared adapter cooldown, and the old publisher retried far too early.** This explains the status mapping, all-five-symbol pattern, shared process cooldown, and observed 8-second retry interval better than the earlier assumption that the old deployed route tried both Binance and Bybit.

This remains a hypothesis, not a confirmed provider response: the old publisher discarded response bodies and Retry-After, and Render logs retained only response status lines. The exact 418 versus 429 status, provider response body, and whether the first restriction was on the recent-trade or kline request cannot be recovered. Read-only error-level logs and text searches for Binance/Bybit/ExchangeDataError/Retry-After returned no additional entries.

Separately, the old deployed /api/v1/research/hourly/latest and /history routes proxied private GitHub report files and could return 503 when GITHUB_RESEARCH_READ_TOKEN was missing or GitHub was unreachable/returned certain access/rate errors. Those hourly-report proxy 503s are a separate display/publication-path failure, not evidence about the five Binance candle requests. No secret values were read.

### Fixes that address the suspected failure mechanism

PR #121 now records upstream HTTP details/Retry-After; applies bounded retry/backoff rather than an 8-second unconditional retry; exposes 418/429 distinctly; enforces venue-wide cooldowns; never uses Bybit to bypass Binance 403/418/429/451; and permits separately attributed fallback only for eligible non-restriction failures. The code changes are not yet deployed, and live provider behavior remains unverified.
## Runner-allocation and free scheduling audit — 2026-12-25 16:13 UTC

### Exact-head GitHub Actions evidence

The latest observed PR-head run at this checkpoint is run `51812577070` for head `99d70e3bff6805f77b7130bd91007c931af2fc46`. Its only job is `160180785115` and the GitHub Jobs API reports:

- `runner_id: 0`, `runner_name: ""`, `runner_group_id: 0`, `runner_group_name: ""`;
- requested hosted-runner label `ubuntu-latest`;
- started `2026-12-25T16:12:17Z`, completed `2026-12-25T16:12:26Z`;
- `steps: []`, with no downloadable job log (`BlobNotFound`).

A rerun of the prior exact-head job was also requested once: run `51812468402`, attempt 2, job `160180793436`; it likewise returned `runner_id: 0`, empty runner/group metadata and `steps: []`. The repeated failure occurs before checkout, setup-python, dependency installation, backend pytest, Node syntax check or frontend tests. These are not test assertion failures.

At the same time, GitHub's public status page showed Actions operational and recorded no public incidents for 2026-12-25: https://www.githubstatus.com/. This makes a published global Actions outage less likely, but does not rule out a private account/repository billing budget, spending cap, policy restriction, or a backend runner-assignment issue. A similar `runner_id=0`/no-steps symptom has been reported by other users of private repositories in GitHub Community discussion #215971 (Dec 19, 2026): https://github.com/orgs/community/discussions/215971. That community discussion is anecdotal, not evidence of this account's specific cause.

No repository workflow change can repair a runner allocation refusal when GitHub has not assigned a runner. The current workflow already uses the supported hosted label `ubuntu-latest`; no self-hosted runner, paid plan, new Actions budget, or billing change has been enabled. The GitHub integration does not expose account billing configuration or check-run annotations for the failed jobs, so the root reason behind `runner_id=0` remains unavailable to this audit.

**Account-owner action required:** inspect GitHub account (or organization, if applicable) Billing & licensing / Actions usage and budgets for a spending cap, exhausted included minutes, payment problem or policy restriction. If no local cause is displayed, open a GitHub Support request and provide run `51812577070`, job `160180785115`, and the `runner_id=0`, empty runner group, `steps=[]`, and `BlobNotFound` evidence. No spending or upgrade is needed to perform this check.

### Permitted no-cost scheduling alternatives considered

- **Render Cron Job:** not eligible for this Free workspace. Render's Free documentation says service types other than web services, static sites, Postgres and Key Value do not support Free instances: https://render.com/docs/free. Render's Cron Jobs documentation states a minimum $1/month cron-job service charge: https://render.com/docs/cronjobs. Excluded because the user prohibits spending.
- **External free HTTP scheduler (for example cron-job.org):** the provider says it is free and supports scheduled custom HTTP requests, but also says execution times can be delayed and are not guaranteed: https://cron-job.org/en/faq/. It can GET the public on-demand hourly API and thereby trigger an in-memory scan, but it cannot execute `scripts/publish_hourly_research.py`, commit `latest.json`/`history.json`/`last-successful.json` to this repository, or provide the repository's durable publication evidence. It is therefore not equivalent to the GitHub publisher and was not adopted as a replacement.
- **Keep the Free Render web service awake with periodic pings:** not selected. Render notes that a ping every 15 minutes keeps a Free web service awake and uses about 720–744 of the workspace's 750 free instance hours in a 30–31 day month, leaving almost no allowance for other free instance usage: https://render.com/articles/do-render-apps-sleep-or-have-cold-starts. This adds a resource-usage risk and still does not provide the GitHub archive/publish step.

Thus the only fully suitable no-cost durable scheduler identified remains GitHub Actions, once the private-account runner-allocation blocker is resolved. No external scheduler account was created or configured.

### Local isolated regression subset re-run

The isolated harness under `/tmp/cldn-check` was re-run after the cache-integrity additions: `python -m pytest -q` => **25 passed in 0.15s**. Collection included five TTL-cache tests (including concurrent single-flight behavior), three cached-report helper tests, and publisher tests for complete/partial/unavailable accounting, duplicate/missing symbols, Retry-After parsing, bounded 429 and 503 handling, permanent 451, invalid JSON, same-venue Bybit freshness, stale candle/trade rejection, history retention and last-successful preservation. The harness is manually assembled from copied source/test subsets; it is not the full repository test suite or an exact-head CI run.

### Status at this checkpoint

- PR #121 remains draft/open; latest observed head: `99d70e3bff6805f77b7130bd91007c931af2fc46`.
- Issue #120 remains open.
- `main` workflow remains `workflow_dispatch` only; the hourly cron declaration exists on PR #121 only and is not active until merge to the default branch plus a real scheduled run.
- `main/docs/research/latest.json` remains the old 2026-12-24 report, 5 requested / 0 successful / 5 generic HTTP 503; no current live symbol result is available.
- Render production remains on `f36c456d9daba2ee373a981953fba6f6c0f85a5e`, Free tier, auto-deploy disabled. No merge, deployment, paid resource, secret operation or trading action was performed.
- The mission remains **NOT VERIFIED COMPLETE**.
## Latest runner and scheduler determination — 2026-12-25 16:13 UTC

### Hosted-runner root blocker

The latest exact-head job checked at this time is run `51812577070` (head `99d70e3bff6805f77b7130bd91007c931af2fc46`), job `160180785115`. The GitHub Actions Jobs API returns `runner_id=0`, `runner_name=""`, `runner_group_id=0`, `runner_group_name=""`, label `ubuntu-latest`, start `16:12:17Z`, finish `16:12:26Z`, and `steps=[]`. Downloading its logs returns a 404 `BlobNotFound`. The previous job was also rerun once; run `51812468402` attempt 2 failed with the same runner/group zero and empty steps. Therefore no test phase ran on either attempt.

Official GitHub Status currently lists Actions as operational and says no incident was reported on 2026-12-25: https://www.githubstatus.com/. A similar private-repository hosted-runner symptom (`runner_id=0`, empty runner/group fields, no steps/logs) is described in GitHub Community discussion #215971, posted 2026-12-19: https://github.com/orgs/community/discussions/215971. This community report is anecdotal and does not establish this repository's cause. The exact cause may be account/workspace budget or payment restriction, policy restriction, or backend runner assignment; the repository/API evidence does not reveal which.

GitHub Actions account billing/budget information and check-run annotations for this failure are not available through the current repository connector. The owner should inspect GitHub account/organization Billing & licensing and Actions usage/budgets for any cap, exhausted included minutes, payment or policy block; if none is shown, provide GitHub Support with run `51812577070`, job `160180785115`, and the runner-id/empty-steps/BlobNotFound evidence. No plan upgrade, budget increase or paid runner is authorized.

### Free scheduler alternative conclusion

Render Free supports web services, static sites, Postgres and Key Value, but not other service types: https://render.com/docs/free. Render's Cron Jobs documentation states a minimum $1/month charge per cron-job service: https://render.com/docs/cronjobs. A Render Cron service is therefore excluded by the no-spend constraint.

cron-job.org advertises a free scheduler capable of scheduled custom HTTP requests: https://cron-job.org/en/faq/. Its FAQ also says runs can be delayed and punctual execution is not guaranteed. It could ping the public on-demand hourly report route, but it cannot execute this repository's Python publisher or commit the durable `latest.json`, `history.json` and `last-successful.json` artifacts to GitHub. The API report is process-local and is cleared when the Render Free service sleeps/restarts. This HTTP-ping option is not equivalent to the GitHub Actions publisher and is not adopted without a deliberate change in the archive/reliability requirement and the user's external account setup.

Render's documentation also notes that pinging a Free web service every 15 minutes keeps it awake and consumes roughly 720–744 of the 750 free instance-hours in a 30/31-day month: https://render.com/articles/do-render-apps-sleep-or-have-cold-starts. This is not a safe substitute for scheduled publishing and leaves almost no free-hour margin; it was not configured.

### Focused local harness

The local isolated subset was re-run: `cd /tmp/cldn-check && python -m pytest -q` => **25 passed in 0.15s**. Collected tests include TTL cache expiry/deletion/single-flight behavior; cached-report five-symbol/freshness/same-venue integrity; publisher complete/partial/unavailable coverage; retry-after date/delta and 429/503 handling; permanent 451; malformed JSON; valid/stale completed candles and trades; Bybit same-venue fallback; history retention and last-successful preservation. This is a manually assembled source/test subset, not full repository pytest or exact-head CI.

### Current disposition

PR #121 remains draft/open; Issue #120 remains open. `main` still has a `workflow_dispatch`-only hourly workflow; the cron entry exists on PR #121 only. `main/docs/research/latest.json` is still the old 2026-12-24 17:52:54.268605 UTC report (5 requested, 0 successful, 5 generic HTTP 503). No present-day API response has been verified for any configured symbol. Production remains on `f36c456d9daba2ee373a981953fba6f6c0f85a5e`, Free, auto-deploy disabled. No merge/deploy, spend, secret access or trade occurred. Mission status: **NOT VERIFIED COMPLETE**.
## Open-PR overlap and merge-order audit — 2026-12-25

Read-only file-list and metadata inspection identified four open drafts touching overlapping scanner, exchange and API files:

| PR | Base → head | Shared paths / role |
|---|---|---|
| #117 — hourly research provenance/on-demand refresh | `main` `69b7a359` → `feat/hourly-research-refresh-provenance-20261225` `5e293e75` | `app/main.py`, `app/analysis/candles.py`, Binance/Bybit adapters, frontend, hourly tests; explicitly preserves on-demand browser/cache semantics and keeps archive workflow manual-only. |
| #118 — scheduled persistent hourly archive | `fix/technical-analysis-server-time` `af952880` → `fix/hourly-research-scheduled-pipeline-v2` `736a65ef` | `app/main.py`, `app/cache.py`, Bybit, publisher script, hourly workflow, tests; it is a stacked PR based on a non-main branch, not a direct main-based branch. |
| #119 — private Analyst candle finality | `main` `69b7a359` → `feat/analyst-server-time-finality-audit-20261225` `b24c362f` | `app/main.py`, Binance, `app/analysis/candles.py`, analyst tests, contracts/docs; separate Analyst feature but edits shared data-integrity code. |
| #121 — research scan reliability | `main` `282f053f` → `fix/research-scan-reliability` (current head at checkpoint `10589847`) | Scanner, adapters, candle helper, cache, request budget, publisher, hourly workflow, UI, tests and audit docs; contains integrated hourly reliability work and states the shared candle helper was aligned with #119. |

### Safe merge/reconciliation sequence

1. Keep all drafts open while Actions runner allocation and live provider verification are blocked. No merge can be validated in the current state.
2. Once exact-head CI works, review #119 as a distinct private Analyst correctness change. If selected for merge first, merge only after its own full tests and review, then rebase/merge its shared candle-helper and Binance/main changes into #121 and rerun the entire suite.
3. Compare #117's provenance/UI improvements with the equivalent changes already present in #121. Port any unique desired changes; do not merge both branches blindly because they modify the same summary/API/adapter/UI code and #117 intentionally retains an on-demand-only archive model.
4. Review #118 as a stacked alternative to the archive work. Its base branch must be reconciled first; do not retarget or merge it directly to `main` without checking the parent branch contents. Compare its private GitHub archive proxy and publisher changes against #121 before deciding which implementation remains authoritative.
5. After choosing/porting the unique features, update #121 against current `main`, rerun all backend/frontend checks on the final exact head, verify the five live endpoints, then verify a scheduled run. Keep Issue #120 open until those checks pass.
6. Production deployment remains a separate gate requiring explicit owner approval.

These are recommendations for safe sequencing, not merge actions. No PR was retargeted, merged, closed or deployed by this audit.

## Publisher validation follow-up and direct DNS check — 2026-12-25 16:20 UTC

### New publisher contract validation

The latest `scripts/publish_hourly_research.py` validator now rejects a response unless:
- `request.fallback_used` is explicitly boolean and agrees with the actual venue (`bybit` means fallback true; `binance` means false);
- `candle_window.fallback.used` agrees with the request fallback flag, and a Bybit fallback explicitly identifies Binance as the primary source;
- the analysis sample count is an integer, matches `technical_analysis.candle_count`, is no smaller than `CANDLE_LIMIT - 1` and no larger than the full candle payload count;
- requested candle count, completed-candle status, latest close timestamp/age, selected venue exchange-clock proof, and same-venue trade freshness remain valid.

Added regression cases for inconsistent fallback claims, partial completed-candle sample size, indicator/candle sample mismatch, and a consistent Bybit fallback. A subsequent branch commit added tests that HTTP 403/418/451 do not retry and transient HTTP 500 retries with bounded backoff.

### Isolated local regression harness (updated)

The manually assembled subset under `/tmp/cldn-check` was extended with the new fallback, candle-sample and transient/permanent HTTP status cases. Command: `cd /tmp/cldn-check && python -m pytest -q`. Result: **32 passed in 0.17s**. This is a copied source/test subset designed for focused feedback; it is not a full repository checkout, does not run the entire backend/frontend suite, and is not exact-head GitHub Actions evidence. The new assertions have not been executed by GitHub Actions.

### Direct network resolution

Python `socket.getaddrinfo(host, 443)` from the current execution container failed with `Temporary failure in name resolution` for each of:
- `crypto-live-data-network-api.onrender.com`
- `data-api.binance.vision`
- `api.bybit.com`

This independently confirms the current tool execution container cannot resolve the Render API or either exchange host. It does not indicate whether those services are available from Render's Singapore runtime or the user's network. No fresh market-data response can be claimed from this execution environment.

### Latest exact-head CI check

The current PR head at this checkpoint is `d27c015a3682fc29a02ec7b6e7da2268ce6c1382`. Actions run `51813542497`, job `160183853529`, ran from 16:19:59Z to 16:20:07Z and failed with `runner_id=0`, `runner_group_id=0`, empty runner/group names and `steps=[]`. No checkout or tests executed. This is a repeated hosted-runner allocation failure.

PR #121 remains draft/open, Issue #120 remains open, main's hourly workflow remains manual-dispatch-only, and Render production remains on commit `f36c456d9daba2ee373a981953fba6f6c0f85a5e` with auto-deploy disabled. No merge, production deployment, spending, secret operation, or trade occurred. Mission status remains **NOT VERIFIED COMPLETE**.
## Final checkpoint — 2026-12-25 16:22 UTC

- Current PR #121 head after the documentation checkpoint: `dfffaf1ed8bb906e81a78fbce6c13b27b88f8261` (open, draft, unmerged).
- Latest Actions run `51813814950`, job `160184708012`, failed from 16:22:08 to 16:22:14 UTC with `runner_id=0`, empty runner/group names, `runner_group_id=0`, and `steps=[]`. No test step executed. Its paired run `51813806824` also failed in the same pre-runner state.
- The local isolated copied-source harness now passes **32 tests in 0.17s**, including publisher fallback-provenance and candle/indicator sample-count assertions, permanent HTTP 403/418/451 non-retry, transient HTTP 500 retry, bounded 429 Retry-After, cache integrity, report status/accounting and preservation tests. This remains a manually assembled copied-source subset, not a full repository test suite or exact-head Actions result.
- Direct container DNS resolution and the web retrieval path both failed for Render, Binance and Bybit endpoints. Live responses for BTCUSDT, ETHUSDT, BNBUSDT, XRPUSDT and SOLUSDT remain unverified.
- The master completion checklist, AI handoff and project step record were refreshed with the 32-test evidence and current DNS/runner blockers. Issue #120 remains open.
- `main` hourly workflow remains `workflow_dispatch` only; the cron schedule exists only on PR #121. Production remains unchanged on the prior `f36c456d9daba2ee373a981953fba6f6c0f85a5e` deploy; auto-deploy disabled.

Final status: **NOT VERIFIED COMPLETE**. The code hardening, regression cases and durable audit records are present on the PR branch, but no full backend/frontend CI, current live-symbol scan, real scheduled archive run or production verification can be claimed. Do not merge/deploy/close Issue #120 until those release gates are passed.
## Autonomous mission checkpoint — 2026-12-25 16:52 UTC

### Binance 418 and exchange-request handling
- The owner-supplied evidence remains the only confirmed production 418 capture in this audit: Binance returned HTTP 418 for BTCUSDT, ETHUSDT, BNBUSDT, XRPUSDT and SOLUSDT across 1h/4h/1d, with zero completed candles and no fallback used. This is an IP-ban response, not successful market data. Binance's current Spot API documentation describes 418 as an IP auto-ban after continued requests without backing off from 429; it documents temporary ban windows of two minutes to three days and Retry-After as seconds until the ban expires. The triggering 429 sequence and exact egress IP were not captured here; do not infer more than the 418 response proves. See https://developers.binance.com/docs/binance-spot-api-docs/rest-api/general-api-information.
- The Binance adapter's one-process shared lock/cooldown covers all Binance endpoints and concurrent threads in the Render API process (the current service is one instance with the default single-process uvicorn app.main:app start command). It honors raw Retry-After seconds or HTTP-date and uses a conservative 259200-second cooldown when a 418 omits the header. It does not rotate addresses or retry a provider while the in-process cooldown is active. Important residual limitation: the cooldown is in memory and is reset by process restart; no persistent/free state store is attached. Do not claim restart-durable ban enforcement until a no-cost durable state mechanism exists.
- Binance and Bybit HTTP error-body capture now preserves valid JSON or full plain-text body up to 64 KiB and flags larger bodies as truncated; raw Retry-After is retained separately. The upstream error body is no longer silently reduced to a 1 KiB excerpt for ordinary-sized text responses. This code and its new tests are not yet executed.

### Multi-timeframe and signal correctness changes
- app/main.py now obtains exchange-server time before trusting Binance candles; on Binance 418 it makes no further Binance candle requests in that scan and attempts independently attributed Bybit Spot candles. Each timeframe validates venue/symbol/interval identity, requested versus actual count, timezone-aware server/receipt time, source age, interval alignment, continuity, OHLCV integrity, venue-specific close-time convention/finality, future timestamps and latest completed-candle age. Each successful timeframe reports its source, counts, latest completed candle and age, and cache status.
- Cache residence time is added to server and candle ages. Expired entries are invalidated and refreshed once; stale results are not promoted to fresh. Per-timeframe analysis failures remain partial/unavailable rows rather than aborting all other timeframe results. If timeframes use mixed venues, their provenance is explicit; a single-venue trade is not attached to mixed candle sources.
- app/analysis/market_signal.py now emits the actual selected venue in the signal's root exchange field rather than hard-coding Binance. Same-venue trade validation requires matching venue/symbol, a fresh event timestamp and receipt timestamp, consistent reported age, positive finite price/size.
- Regression tests were added/updated for no Binance candle call after 418, Bybit-only fallback attribution, discontinuous Bybit candles, exchange-server-time failure, per-timeframe deadlines/partial outcomes, signal exchange identity, and full bounded Binance/Bybit HTTP error bodies. They are additions only until executed by CI or a permitted local test environment.

### Provider suitability and restrictions
- Bybit V5 Spot documentation defines public /v5/market/kline and /v5/market/recent-trade endpoints, but no HTTP status, API error code, candles or trades were obtained for any of the five symbols from Render in this audit. Direct Bybit API access through the available web/container network was also inaccessible; this is not evidence of an API outage. The current Bybit service-restricted-jurisdiction notice lists Singapore as excluded for Bybit services/products. Render runs this API in Singapore. Treat Bybit as not cleared for production use from this runtime pending written clarification from Bybit that this specific public read-only market-data use from the Render Singapore region is permitted. Do not use routing/proxies to evade a regional restriction. See https://www.bybit.com/en/help-center/article/Service-Restricted-Countries/trade/spot and https://bybit-exchange.github.io/docs/v5/market/kline.
- Coinbase's public Advanced Trade endpoints can technically provide 1h/4h/1d candles and timestamped trades for products that are actually listed, but the existing adapter is not wired into the five-symbol research fallback. Current listing research supports four USDT products (BTC, ETH, XRP, SOL) but not BNB/USDT; do not assume BNB/USD is equivalent to BNB/USDT. Coinbase Market Data Terms restrict redistribution/dissemination to third parties without written consent. The intended flow to ChatGPT and the public API's access model require permission/terms clarification before enabling Coinbase as a source. Existing owner evidence for Coinbase BTC/ETH is spot observation only, not five-pair multi-timeframe coverage.
- OKX documents unauthenticated public Spot candle/trade endpoints and rate limits, but its API Agreement restricts market data to personal non-commercial use and forbids making it available to third parties without prior written consent; no OKX integration or live test is authorized on the available evidence. Kraken's current adapter returns an unverified ticker snapshot only, not an event-time trade plus validated 1h/4h/1d OHLCV series, so it is not a valid substitute yet.
- Provider policy references: https://www.coinbase.com/legal/market_data ; https://www.okx.com/en-sg/help/okx-api-agreement ; https://www.okx.com/docs-v5/en/ ; https://docs-legacy.kraken.com/api/docs/guides/global-intro/.

### CI, scheduling and production
- Latest code/test head in this checkpoint: 91376d2dcf18cf610e267744326a217699397983. Latest Actions run for that head: 51817376983; job 160196118588 concluded failure with an empty steps list, and fetching its log returned BlobNotFound. No checkout, install, Python tests or frontend tests ran. This is a pre-runner execution blocker, not a failing test suite and not a pass. The Actions connection cannot read the top-level Summary annotation or account billing/usage settings. Owner action: inspect run 51817376983 in the GitHub UI for the exact allocation annotation and review account/repository Actions policy and usage; do not enable paid usage. If unexplained, contact GitHub Support with the run/job IDs and empty-step/log evidence.
- Main's workflow remains workflow_dispatch only. The PR branch declares 17 * * * * UTC plus workflow_dispatch, a single concurrency group with cancel-in-progress false, and a 35-minute job timeout. No scheduled run has executed on main; the cron is not active until merged to the default branch. Render has no Cron Job service in this workspace. Render Cron has a minimum charge and is not an acceptable free replacement under the project constraints.
- Render API service srv-dcme15bl550s738dak50 remains Free, Singapore, one instance, branch main, auto-deploy off, start command uvicorn app.main:app --host 0.0.0.0 --port $PORT. Latest live deploy remains dep-dcn6puks728c73dd8d2g at f36c456d9daba2ee373a981953fba6f6c0f85a5e. No deploy or provider test was triggered. Recent logs show health and Coinbase spot observations, not a fresh five-symbol research scan.
- The PR remains open and draft. Issue #120 remains open. Production is not verified by this branch and no production deployment was authorized.

**Disposition: NOT VERIFIED COMPLETE.** The branch has meaningful reliability hardening, but exact-head tests, Render Bybit/provider reachability and policy clearance, all 15 production symbol/timeframe results, a real hourly scheduled run, restart-durable Binance cooldown, and production verification remain outstanding.


## Provider access safety gate and latest CI evidence — 2026-12-25 16:58 UTC

- Added explicit environment opt-in: BYBIT_DATA_ACCESS_ENABLED defaults to false. Bybit ticker and candle HTTP routes return HTTP 503 with data_status=unavailable when disabled; the multi-timeframe and single-timeframe research paths do not call Bybit fallback while disabled. This is a fail-closed release guard because the Render service is in Singapore and Bybit's current restricted-jurisdiction notice lists Singapore as excluded. It must remain disabled until Bybit clarifies in writing that the specific public read-only market-data use from this runtime is permitted. No provider probe or routing workaround was performed.
- Disabled fallback responses preserve the Binance ban's Retry-After in the HTTP response header as well as the nested upstream diagnostic.
- Added unexecuted tests for disabled Bybit direct endpoints, disabled 418 fallback in multi-timeframe and single-timeframe summary paths, and Retry-After propagation. Existing Bybit positive-path tests explicitly enable the flag in test setup. No tests have yet run on this exact code.
- Latest code/test head: 10fca0c40a7b5a65a21f09b1c0736fcc4ac6cf51. GitHub Actions run 51818165502, job 160198654294: conclusion failure, no step metadata (steps=null), and the job log artifact is missing (BlobNotFound). The run API records the failure but does not expose the top-level runner-allocation annotation or account/repository Actions settings. This is a pre-test infrastructure failure; exact reason remains unverified. Owner action: open https://github.com/subediujwal/crypto-live-data-network/actions/runs/51818165502 and inspect Summary/Annotations plus repository/account Actions policy and capacity. Do not enable paid usage.
- This does not change deployment: the live Render service remains on main commit f36c456d9daba2ee373a981953fba6f6c0f85a5e, Free plan, Singapore, one process, auto-deploy disabled. The Bybit gate is not deployed and the production behavior is unchanged.
- Disposition remains NOT VERIFIED COMPLETE: no exact-head test pass, no 15-cell live production scan, no provider clearance or live Bybit verification, no verified hourly scheduled run, and no restart-durable Binance cooldown.


## Final provider-terms review and current PR-head CI — 2026-12-25 17:00 UTC

- Coinbase Market Data Terms (last updated August 7, 2026) expressly limit market-data use to personal/research purposes; absent prior express written consent they prohibit redistributing/displaying/disseminating Market Data or Derived Works to third parties, building an end-user application, and using any Market Data or Derived Work for the research, development or operation of AI technologies. Because this network is specifically designed to deliver market data to ChatGPT, Coinbase must not be activated as a fallback without explicit written approval covering that use. See https://www.coinbase.com/legal/market_data, especially sections 2, 3.2, 3.5.
- OKX API Agreement (published March 26, 2026; updated July 28, 2026) permits certain authorized AI-agent read access in section 3.4, but section 9.4 independently restricts market data: even public-endpoint data may not be published, redistributed, made available to third parties, or used to build/operate a market-data service or analytics platform without prior written consent. The planned ChatGPT-facing network therefore must not use OKX without explicit written approval. See https://www.okx.com/en-gb/help/okx-api-agreement, sections 3.4 and 9.4.
- This supersedes any earlier shorthand that described Coinbase/OKX only as redistribution caveats: the Coinbase AI-technology restriction is explicit; OKX's public-endpoint and third-party data restrictions remain applicable notwithstanding AI-agent read-access language.
- Current PR head after documentation changes: 84f9739f536f1b20d3228277119f5db7c76d828f (documentation-only commit after the latest code/test head 10fca0c40a7b5a65a21f09b1c0736fcc4ac6cf51). Latest branch-head Actions run: 51818275670, job 160199019413, failed with steps=null and no log blob (BlobNotFound). The same code/test-head run 51818165502 was retried as attempt 2; it again failed before any step, job 160199101319, with no log blob. No tests were executed.
- Owner action remains: inspect run 51818275670 in the GitHub UI for Summary/Annotations and Actions account/repository policy/capacity; inspect the prior retry 51818165502 if useful. Do not enable paid usage. Exact runner/provisioning cause is unverified by the connector.


## Coinbase and Bybit access policy — final code-path gate (2026-12-25)

- The ChatGPT-facing project must not silently use exchange market data where the provider terms prohibit AI-technology use or third-party redistribution. COINBASE_DATA_ACCESS_ENABLED is now false by default; Coinbase recent-trade and candle endpoints return HTTP 503/unavailable when disabled. The private analyst endpoint will not schedule Coinbase trade requests unless the flag is explicitly enabled. This addresses Coinbase Market Data Terms sections 2, 3.2 and 3.5, which prohibit third-party display/redistribution and use related to AI-technology research/development/operation absent prior written permission.
- BYBIT_DATA_ACCESS_ENABLED remains false by default; direct Bybit Spot routes and research fallback remain fail-closed. The analyst endpoint no longer schedules Bybit trade requests while disabled. Enabling either source requires appropriate written provider clearance and owner authorization for the exact use and runtime.
- /api/v1/data-quality now declares Coinbase and Bybit unavailable, access_enabled=false, live_verified=false, and an empty available-data list by default. This is a policy gate, not a claim that upstream exchanges are technically offline.
- Added/updated tests for disabled Coinbase/Bybit direct routes, access flags, analyst trade-source omission, and existing positive-path tests now explicitly opt in to test adapters. These tests are added but remain unexecuted because GitHub Actions jobs continue to fail before any step and no local project checkout is available.
- Latest code commits: cd41ae75e118aa978b77bcc677d9732cce13ca07 (main provider gates and analyst scheduling); c898c93403c26e4029d226810ef0802e9a51eba1 (analyst gate test); 84d7f72881af62e7169943ffe69c524563947d17 and 8bcbe8a8dc797f2993e9d70f7e25490adcb52cfe (route/data-quality/default tests and stray EOF literal cleanup); 60eb4173568e38053eb09ac56074081f78e05e69 (deterministic disabled-default test).
- Bybit and Coinbase are not valid production fallback providers at this stage. No provider has been live-verified from Render for this five-symbol 1h/4h/1d use and cleared under the applicable provider terms. Do not turn on either flag without written permission.


## Latest branch verification — provider gates and Actions state (2026-12-25 17:06 UTC)

- The access-control gate now covers every exchange-specific call path identified in app/main.py: Bybit ticker and kline routes, Bybit multi-/single-timeframe fallback, Bybit analyst trade observations, Coinbase recent-trade and candle routes, and Coinbase analyst observations. BYBIT_DATA_ACCESS_ENABLED and COINBASE_DATA_ACCESS_ENABLED both default false. The analyst response reports disabled provider trade sources. /api/v1/data-quality calls the two sources unavailable with access_enabled=false and live_verified=false by default. The public endpoints fail with HTTP 503 rather than making a prohibited upstream request. Direct/analyst endpoint regression tests were added; tests were not executed.
- The current PR head at the time of this verification was fc0c2287c3d364d4c9f205fdcfc663f584769c77. Actions run 51819099943 on the branch head failed, job 160201603838 had steps=[] and no job log (BlobNotFound). Actions run 51818992973 for code/test commit 60eb4173568e38053eb09ac56074081f78e05e69 also failed, job 160201266772 had steps=[] and no job log. No tests ran. The connector does not expose the top-level runner annotation or account/repository Actions capacity/policy. Do not claim a specific underlying infrastructure cause without owner-side GitHub UI evidence.
- The main hourly workflow is confirmed to be workflow_dispatch only. The feature-branch hourly workflow declares 17 * * * * UTC, concurrency group hourly-market-research with cancel-in-progress=false, a 35-minute timeout, and publishes diagnostic latest/history before marking an incomplete run unsuccessful. last-successful.json is only updated when the five-symbol report is completed/fresh. However, the cron is not active on main and no scheduled run is verified.
- Production remains the prior Render main deployment f36c456d9daba2ee373a981953fba6f6c0f85a5e; Free plan, Singapore, one instance, autoDeploy=no. OpenAPI and /api/v1/data-quality were not fetchable via the available HTTP inspection tool. No market research endpoint was probed in production to avoid another Binance request while the historical 418 condition remains unresolved and to avoid any unapproved Bybit/Coinbase use. No deployment was made.
- The five-symbol evidence remains owner-supplied historical evidence only: BTCUSDT, ETHUSDT, BNBUSDT, XRPUSDT and SOLUSDT each returned Binance HTTP 418 for 1h/4h/1d, zero completed candles, fallback suppressed, no latest completed candle, no measurable candle age, and no verified recent-trade timestamp in that snapshot. The requested candle count was not included in the supplied evidence. All 15 cells remain production-unavailable/unverified; this is not a new live probe.
- No provider is currently both verified live from Render for this use and cleared by terms for the ChatGPT-facing data flow. Bybit remains disabled pending written clearance for Singapore runtime. Coinbase remains disabled pending written AI-use permission. OKX remains unsuitable pending written third-party data-service permission. Kraken's adapter still lacks validated candles plus event-time trade coverage. The Binance cooldown is in-process memory and resets on restart.

**Disposition: NOT VERIFIED COMPLETE.** Keep PR #121 draft/open and Issue #120 open. Owner actions: inspect GitHub Actions run 51819099943 Summary/Annotations and Actions settings without enabling paid usage; obtain written permission/clarification from any proposed provider; resolve the no-cost restart-durable Binance cooldown strategy; restore exact-head test execution; then verify all 15 live production cells and an actual hourly scheduled run before declaring done.


## Final exact-head CI confirmation — 2026-12-25 17:07 UTC

Final consistency read confirmed PR #121 remained open/draft at head 5de209207d02612932f1670189c1ff9bfb33b8bc. Actions run 51819248003 for that exact head failed; job 160202077512 has steps=[] and job log retrieval returns BlobNotFound. No test process executed. This is the latest verified CI result for the PR head at that time. The exact runner allocation cause remains unverified because the available GitHub connector does not expose the top-level Summary/Annotations or account/repository Actions allocation policy. Owner must inspect the GitHub UI run page before any CI diagnosis is called confirmed.
