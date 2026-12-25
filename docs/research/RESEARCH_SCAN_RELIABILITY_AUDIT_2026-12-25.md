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
