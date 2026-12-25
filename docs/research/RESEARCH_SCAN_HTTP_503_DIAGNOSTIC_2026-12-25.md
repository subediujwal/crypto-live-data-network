## Summary
The archived hourly research report at `docs/research/latest.json` is unavailable: all five configured pairs (BTCUSDT, ETHUSDT, BNBUSDT, XRPUSDT, SOLUSDT) failed with HTTP 503. The report was generated at 2026-12-24T17:52:54Z.

## Evidence inspected
- The saved report is from 2026-12-24, so it predates the later successful Render deployment on 2026-12-25T13:18:26Z.
- Render service `crypto-live-data-network-api` is active and its recent `/api/v1/health` checks returned HTTP 200. Health only establishes process health, not provider availability.
- Current `GET /api/v1/research/summary/{symbol}` attempts Binance Spot candles, then Bybit Spot candles; if both fail, it intentionally returns HTTP 503 with both upstream error details in the response body.
- `scripts/publish_hourly_research.py` currently retries once after a fixed 8-second delay, but catches HTTPError as a string and discards the response body and Retry-After header. This loses the evidence needed to identify the actual upstream failure.
- The workflow `.github/workflows/hourly-research.yml` is `workflow_dispatch` only. The script's `scheduled_interval_hours: 1` field is descriptive metadata and does not itself schedule a run.
- A live API request could not be executed from the available read-only tooling in this session; the web retrieval path reported the Render API URL inaccessible. No current failure has been reproduced, and no current successful research response has been verified.

## Required next steps
1. Run a fresh read-only request to `/api/v1/research/summary/BTCUSDT?interval=1h&limit=100` and capture HTTP status, response body, and Retry-After.
2. Repeat for the other four pairs only if the first request succeeds or indicates a symbol-specific issue; record exactly how many symbols return usable data.
3. If the API returns 503, use the returned `detail.binance` and `detail.bybit` fields to isolate provider status/error. Do not bypass 403/451 or regional restrictions.
4. Improve the publisher to preserve HTTP error response JSON and Retry-After in `errors[]`, and use bounded retry/backoff for transient 503/429 responses.
5. Add tests for 503 body parsing, Retry-After handling, and partial/unavailable report status.
6. Re-run the workflow and verify a fresh report before marking the incident resolved.

## Safety / deployment
No code, service configuration, secrets, or production deployment were changed as part of this diagnosis. No paid services or trading actions were used. Do not mark the scan as fixed until a fresh API request and report are verified.

## 2026-12-25 implementation follow-up — PR #121

**Branch:** `fix/research-scan-reliability`  
**Pull request:** https://github.com/subediujwal/crypto-live-data-network/pull/121  
**Latest inspected branch commit at this audit:** `f170d4940b08eaab0618dbdbac5fbe1a0b3e1cb9`

Implemented on the PR branch:
- Structured publisher failures now retain HTTP status, bounded JSON response details, Retry-After, retryability and attempt count.
- Retries use bounded exponential backoff and jitter for eligible transient HTTP/network failures. HTTP 418 is never retried against Binance; 429 is retried only when the full Retry-After fits the publisher's bounded wait budget. HTTP 403/451 are not retried.
- Retry-After supports delta-seconds and HTTP-date. If the server delay exceeds the retry bound, the publisher stops rather than retrying too early.
- Malformed JSON, invalid response schema, wrong symbol identity and permanent HTTP statuses are not retried.
- Report status requires all five unique configured symbols for `completed`; missing results are explicitly listed as unavailable.
- Reports expose requested, successfully scanned, failed/unavailable, recent-trade-verified and fallback counts, plus actual source venues.
- Partial/unavailable reports exit the collector successfully after writing the diagnostic artifact, allowing the Actions publish step to preserve failure evidence.
- Hourly workflow cron trigger added at minute 17 of every hour; manual dispatch remains available.
- Publisher tests expanded for complete/partial/unavailable accounting, missing/duplicate symbol coverage, Retry-After parsing, 503 body retention, permanent 451 behavior, malformed JSON and history retention.

Verification blockers:
- GitHub Actions run `51808028139` for the PR branch completed as failure before any job steps. The job record reports `runner_id=0`, blank runner name, and `steps=[]`. This is a runner-allocation failure, not a test failure and not a test pass.
- A direct live request from the current execution container to the Render hostname failed at DNS resolution with `Temporary failure in name resolution`. This does not establish that Render or the API is down; it means live API status cannot be measured from this environment.
- Render auto-deploy remains disabled. No deployment was started.

Remaining release gates:
1. Obtain a CI run with an allocated runner and execute the full pytest and frontend checks.
2. Verify the exact PR branch syntax and tests once a runner is available.
3. Execute fresh live research API requests for all five symbols and capture response/source/freshness evidence.
4. Review and merge PR #121 only after tests and review are successful.
5. Obtain explicit production deployment approval, then deploy and verify the exact deployed commit.
6. Close Issue #120 only after live scan and deployed behavior are verified.

No paid services, secrets, production configuration, or trading actions were used.

## Additional adapter/API hardening — 2026-12-25

The PR branch was extended after reviewing the complete upstream error path:
- The research-summary route now preserves HTTP 451 and 403 instead of flattening regional/access restrictions into a generic 503. Transient provider failures remain retryable server errors.
- When both candle venues fail, the route includes both venue-specific statuses and error messages, plus a top-level `Retry-After` header when either venue supplied one.
- Binance's HTTP adapter now retains `Retry-After` for non-rate-limit HTTP errors as well, including 403/451; its existing shared cooldown still prevents repeated requests during a restriction window.
- Added route tests for regional restriction propagation and transient provider retry metadata, and an adapter test for Binance 451 Retry-After preservation.
- The tests workflow now ignores pushes that change only `docs/research/**`, preventing hourly report commits from triggering the entire backend/frontend suite. Pull-request checks remain enabled.

Latest verification attempt for the updated branch:
- Workflow run `51808283627` (head `c0431fa8c82aecbb27dc5b0053505e116ba59f25`) completed as failure before tests started.
- Its job record has `runner_id=0`, empty runner name, and no steps. No Python or JavaScript test was executed.
- Live Render DNS lookup from the current execution container remains unavailable; API health and all five symbol results therefore remain unverified.

The changes remain in draft PR #121 and are not deployed.

## Restriction-safe fallback policy — 2026-12-25

A further review found that the original route attempted Bybit after any Binance candle error, including explicit 403/451 access or regional restrictions. That could circumvent a provider restriction. The PR now fails closed on Binance 403/451 and returns the restriction status and Retry-After without calling Bybit. Temporary provider failures may still use the separately attributed Bybit fallback. When both venues fail, the route preserves both venue errors and emits a top-level Retry-After when available.

Added regression coverage:
- A Binance 451 response must not call the Bybit adapter.
- Transient Binance/Bybit failures must retain upstream status and Retry-After.
- Binance's HTTP adapter must retain Retry-After for 451 responses.
- Publisher must not mark missing, duplicate, or unrequested symbols as successful coverage.

Latest branch head: `9d60439bedb0a492a3da5b8fb6a46a50832b9e99`.

The exact-head Actions run `51808432778` initially failed before any step with runner_id 0. One rerun was requested; attempt 2 is still queued without an allocated runner at the time of this note. This is not a test result.

## Report completeness update — 2026-12-25

Both the archived publisher report and the on-demand hourly API response now expose:
- `last_attempted_at`
- `last_successful_scan_at` (null when no requested symbol returned a valid report)
- `last_complete_scan_at` (null unless all five requested symbols succeeded)
- Exact requested/successful/failed counts
- Number of symbols with an exchange-time-verified recent trade
- Number of symbols using the Bybit fallback
- Actual source venues

The API hourly endpoint also preserves each failed symbol's upstream detail and response Retry-After header. Publisher reports normalize results to one valid entry per configured symbol; duplicate/unrequested symbols cannot inflate successful coverage, and missing symbols are explicitly represented as unavailable.

New tests cover these timestamp/count fields for complete, partial and unavailable snapshots. These tests have not executed because GitHub Actions continues to fail before runner allocation. The current execution container cannot resolve the Render hostname, so live endpoints remain unverified.

Latest branch work includes commits through `35ab0c3d7441aa30d366d0a46b9e46feb5a3918e`; verify the branch ref before using this as the final head SHA.

## Rate-limit policy correction — 2026-12-25

The publisher's current retry policy includes HTTP 429 as transient and retries only within a bounded three-attempt budget. It honors delta-seconds and HTTP-date Retry-After values, adds small jitter, and stops without retrying early when the server delay exceeds the 30-second retry bound. HTTP 418 remains non-retryable; 403/451 remain permanent restrictions. The API propagates Binance 418 as the upstream diagnostic and uses a separately attributed Bybit data request as an independent-source failover; it never retries Binance during the ban. Binance 403/429/451 remain fail-closed. The hourly publisher retries 429 only when its bounded Retry-After/backoff budget can honor the wait; it does not retry 418.

## Final technical audit additions — 2026-12-25

The research-summary route now uses exchange clocks and validates the candle window before indicator analysis:
- Binance server time is fetched and passed into the Binance candle adapter; Bybit's response-level server timestamp is used for its candle finality.
- Every candle's open/close timestamps and `is_closed` flag are cross-checked against the venue's server time. Future-dated opens are rejected.
- Candle coverage, fixed-interval alignment, interval continuity, close-time convention, OHLC bounds, finite positive OHLC values, and non-negative volume are validated.
- The latest completed candle must be within one requested interval plus a 15-second tolerance of exchange server time.
- If primary candles fail validation, an independently attributed Bybit window may be used. Binance 403/429/451 errors fail closed. Binance 418 triggers an independent Bybit Spot failover while the Binance adapter remains in its IP-ban cooldown; no Binance retry or proxying is attempted.
- The latest trade observation is requested from the same venue as the candle window. Binance candles are never paired with a Bybit trade or vice versa.
- The publisher independently compares trade event time, adapter receipt time, report generation time, freshness age, max-age bound, symbol, venue, price and size before counting a symbol as freshly verified.
- A scan is `completed` only when all five symbols have validated candles and a fresh same-venue trade event. Candle-only reports remain partial, with separate successful-candle and freshness counts.
- `last-successful.json` is updated only by a complete five-symbol scan and is preserved through partial/unavailable attempts.

The common `app/analysis/candles.py` helper was aligned byte-for-byte with the helper already present on draft PR #119, avoiding a duplicate implementation. The research summary currently supports fixed intervals through 1d; weekly research-summary candles are deliberately not enabled until their venue-specific bucket alignment is shared and verified.

## Outstanding PR sequencing

- PR #119 (analyst candle finality) and PR #121 both use the shared candle helper. The PR #121 helper was aligned to PR #119's implementation to avoid a content conflict.
- PR #118 and PR #117 also touch hourly archive/on-demand research areas. PR #121 contains the current reliability implementation, but these draft PRs must be reviewed and sequenced before merge to avoid overlapping-file conflicts.
- Do not close or merge any of those drafts based only on this audit. Rebase/reconcile after the owner selects merge order and CI becomes available.

## Current verification state

- Latest verified repository main remains unchanged by this PR; all code changes are on draft PR #121.
- Repeated PR checks still fail before a runner is allocated (runner_id=0, no runner name, empty steps). The GitHub public status page reports Actions operational and no incident on 2026-12-25, so a global GitHub outage is not evidenced. The exact repository/account-level runner restriction remains unknown; do not infer billing as the cause or enable paid spending.
- Live Render API verification remains unavailable because the current execution container cannot resolve the Render hostname. This is an environment limitation, not proof of a production outage.
- No tests are claimed as passed, no five-symbol live scan is claimed, no issue is closed, and no production deployment is authorized or performed.

## Bybit request protection — 2026-12-25

The Bybit adapter now serializes public API requests and enforces a shared process-local cooldown after HTTP or API-level 403/418/429/451 responses. It preserves upstream response details and the full Retry-After duration (including values longer than one day). Subsequent Bybit ticker, candle, and recent-trade calls are paused until the cooldown expires; this prevents repeated calls across endpoints from bypassing a rate limit. Tests were added for API retCode classification, shared cooldown behavior, response-body retention, and long Retry-After values.

## Render request-log evidence — 2026-12-25

Read-only Render application-log inspection over the available seven-day window shows repeated `GET /api/v1/health` health checks returning HTTP 200. A filtered search for `/api/v1/research/summary/*` returned no application requests. This confirms process health checks are active but provides no evidence that a fresh market-research scan has run during the inspected window. The old GitHub `latest.json` report remains the only available scan artifact and is not current. This is not evidence that the research endpoint itself is down; direct requests remain blocked by DNS resolution in this execution environment.

## Cache-age verification correction — 2026-12-25

A focused audit found that the 15-second candle cache retained the latest completed-candle age measured at cache fill. Returning that unchanged age on a cache hit understated the true age at response time. The PR branch now:
- adds elapsed cache age to the latest completed candle age before returning cached data;
- also adds elapsed cache age to Bybit's exchange-server timestamp age;
- invalidates only the affected symbol/timeframe cache entry and performs one bounded single-flight refresh if a cache hit has become stale;
- returns explicit HTTP 503 with stale diagnostics if the refreshed data still fails freshness validation;
- exposes the applied cache-age milliseconds and whether the stale cache entry was refreshed in the research-summary request metadata.

Added deterministic tests for targeted cache deletion/refill and Binance/Bybit cache-age freshness thresholds. This patch is on draft PR #121, not on main or the deployed service.

## Transient 429 retry correction — 2026-12-25

The hourly publisher now treats HTTP 429 as retryable only under the bounded attempt/backoff policy. Retry-After is honoured when present; an indicated delay greater than the configured 30-second retry bound causes the publisher to stop and record the failure rather than retry early. HTTP 418 remains non-retryable. The API adapter's shared cooldown continues to protect Binance. A 429 is retried only if the publisher can wait for the full Retry-After within its bounded retry budget; otherwise the attempt is recorded and stopped. Regression tests cover a 429 followed by success and a long Retry-After that must not be retried early.

## Independent verification checkpoint — 2026-12-25

- Draft PR #121 remains open and unmerged. Latest inspected branch head when this record was written: 516ae27c08a2d2e94e3e827c31a4b4572d7682a8; base is main at 282f053f0bda7e2165098d3f7e3a5e411cd3bb6a.
- A local isolated regression harness ran 22 focused tests (publisher + cache tests): 22 passed. The harness used copies of the relevant source/test logic under /tmp/cldn-check; this is not a full checkout test run and is not an exact-head repository pytest result.
- GitHub Actions runs 51810907779 and 51810918946 failed before a runner executed steps. The job payloads have steps: null; no checkout, dependency install, pytest, JavaScript check or frontend test ran. The account/repository runner-allocation cause remains unknown. No paid plan or runner change is authorized.
- The previous archived report remains the only available market-scan artifact: generated 2026-12-24T17:52:54.268605+00:00, requested 5 symbols, scanned successfully 0, failed 5, all recorded as generic HTTP 503. Its missing response bodies and Retry-After values mean the original upstream failure cannot now be attributed to Binance versus Bybit from that artifact.
- Read-only Render logs show health checks returning HTTP 200, but the filtered research-summary request-log search returned no research requests in the inspected window. This is not evidence that market-data providers worked.
- From this execution environment, direct DNS resolution of the Render hostname failed. Independent direct reads of Binance /api/v3/time and Bybit /v5/market/time were also inaccessible through the available request path. These are tooling/network reachability failures, not proof that the exchange services are down.
- GitHub workflow cron 17 * * * * exists on PR #121 only. The main workflow remains manual-dispatch-only; Actions schedule activation must be checked after an approved merge to the default branch. No scheduled run for this unmerged PR can establish active production scheduling.
- Production Render remains on commit f36c456d9daba2ee373a981953fba6f6c0f85a5e, free plan, Singapore, autoDeploy=no. No deployment, service setting change, paid resource, secret operation or trade was performed.
- Current live verification: NOT VERIFIED. No fresh API response for BTCUSDT, ETHUSDT, BNBUSDT, XRPUSDT or SOLUSDT is available in this audit. No successful scan count or source venue is invented. Issue #120 stays open.

### Remaining gates

1. Obtain a permitted route to the Render API and test all five summary endpoints individually, capturing actual HTTP code/body/Retry-After/source/age and response timestamps.
2. Obtain GitHub Actions runner allocation for exact-head tests and run full backend and frontend checks; investigate account/repository runner eligibility without spending.
3. Review overlapping drafts #119, #118 and #117 and sequence their shared-file changes before merging PR #121.
4. Merge/activate the hourly schedule only after CI and review are satisfactory; verify an actual scheduled run and persisted latest/history report.
5. Obtain explicit deployment approval before touching production; then verify exact deployed SHA and repeat the five-symbol live scan.


## Final reliability audit pointer — 2026-12-25

The full implementation and completion checklist are recorded in [RESEARCH_SCAN_RELIABILITY_AUDIT_2026-12-25.md](RESEARCH_SCAN_RELIABILITY_AUDIT_2026-12-25.md). That audit supersedes the intermediate branch-head and verification notes above.

The latest PR-head Actions run `51811245580` (run number 3872) and rerun attempt 2 of `51811133037` both ended before any job step ran (`steps: null`, no logs). A static parser check succeeded for the changed frontend script and frontend test source, but this is not a test pass. The PR remains draft/open and mergeable; Issue #120 remains open. Render is still live on `f36c456d9daba2ee373a981953fba6f6c0f85a5e`, not the PR branch. No fresh five-symbol API result was obtained because DNS resolution of the Render and public exchange hosts is unavailable from this execution environment. Production remains unchanged and undeployed.


### Exact-head CI recheck — 2026-12-25 16:02 UTC

The latest exact-head run observed for PR #121 was `51811312254` on head `9360fac717b981183e45e956b9f2a26a778a2706` (PR API head: `9360fac717b981183e45e956b9f2a26a778a2706`). The run failed before test execution; its only job `160176742822` had `steps: null` and no logs. No test assertion results are available. See the final audit file for the full code-change inventory and completion gates.


### Cached report freshness safeguard — 2026-12-25

A cached completed hourly report is now rechecked against each fresh trade's actual event timestamp, receipt timestamp and same-venue identity before it can be served. If a once-fresh event is older than its allowed 30-second window, the cached report is discarded and a fresh scan is generated. The dashboard adds report-cache age to each stored event age before displaying the fresh state. A regression test verifies that an expired cached event triggers a rescan. Exact-head Actions run `51811552442` also failed before any steps ran (`steps: null`, no logs). The detailed evidence remains in [RESEARCH_SCAN_RELIABILITY_AUDIT_2026-12-25.md](RESEARCH_SCAN_RELIABILITY_AUDIT_2026-12-25.md).


### Free scheduling alternatives checked — 2026-12-25

The connected Render workspace has no Cron Job services or Render Workflows. Render's official documentation says Cron Jobs have a $1/month minimum and are not eligible for Free instances; no such service was created. GitHub's private-repository Actions compute allowance depends on the account plan, and the connected tools do not expose account usage. The repeated runner-allocation failure therefore remains unexplained; no billing/quota cause is assumed. The existing hourly GitHub Actions cron in PR #121 is retained as the no-new-service path, but only becomes active after review/merge to `main` and only if GitHub can allocate its runner.

Latest adapter regression: Bybit recent-trade records missing or mismatching the requested symbol are rejected. Current exact-head PR run `51811693376` failed before any step execution (`steps: null`, no logs). Details are in [RESEARCH_SCAN_RELIABILITY_AUDIT_2026-12-25.md](RESEARCH_SCAN_RELIABILITY_AUDIT_2026-12-25.md).

## Historical Render request-log trace and deployed-code analysis — 2026-12-25

Additional read-only evidence was obtained from the Render application logs for 2026-12-24 17:45–18:05 UTC. The active deploy during this trace was deploy dep-dcmlj7flot8c73a79us0, which Render records as commit b59541ace443f72e92504773c18f96427c7bc421 (deploy completed 17:43:34 UTC).

### Actual per-symbol API responses

Render's Uvicorn application logs recorded two HTTP 503 responses for each direct research-summary endpoint. The second request for each symbol followed the first by approximately eight seconds, matching the old publisher's fixed eight-second retry:

| Symbol | First HTTP 503 (UTC) | Second HTTP 503 (UTC) |
|---|---|---|
| BTCUSDT | 2026-12-24 17:52:11.577624 | 2026-12-24 17:52:19.815280 |
| ETHUSDT | 2026-12-24 17:52:20.060902 | 2026-12-24 17:52:28.806483 |
| BNBUSDT | 2026-12-24 17:52:29.035455 | 2026-12-24 17:52:37.264740 |
| XRPUSDT | 2026-12-24 17:52:37.496894 | 2026-12-24 17:52:45.721419 |
| SOLUSDT | 2026-12-24 17:52:45.957785 | 2026-12-24 17:52:54.178081 |

Therefore the old collector did reach the Render API for all five symbols, and the Render application returned HTTP 503 for all ten summary requests. This is direct application-log evidence; it is not a current/live result.

### What the deployed source proves

Inspection of app/main.py and app/exchanges/binance.py at the exact deployed commit b59541ace443f72e92504773c18f96427c7bc421 establishes:

- The deployed get_research_summary implementation fetched a Binance latest trade and then Binance Spot klines. It had no Bybit candle fallback in that deployed version. Bybit was not an alternative source on that historical route.
- The latest-trade request's ExchangeDataError was caught and retained as trade_error, but the subsequent Binance kline request was still attempted. The Binance adapter used a shared process-level lock/cooldown across recent-trade and kline calls.
- The deployed _upstream_http_error mapped Binance upstream HTTP 418 and 429 to the public research-summary HTTP 503. Other ExchangeDataError statuses were mapped to HTTP 502.
- The deployed Binance adapter classified HTTP 418/429 as rate-limit/IP-restriction responses and, if Retry-After was absent, applied a shared 120-second cooldown for 418 or 60-second cooldown for 429. A rate-limit response on the earlier trade request could therefore put the later kline request, and then other symbols' requests, inside the same cooldown.
- The deployed publisher retried each summary request after a fixed eight seconds and did not respect or preserve the response Retry-After header. The observed second request for each symbol is approximately eight seconds after its first request.

### Strongest root-cause hypothesis (not proven)

The most consistent explanation is that Binance returned HTTP 418 or 429 to the Render service, possibly on the initial recent-trade request, and the shared Binance cooldown then caused the following kline requests for all five symbols to fail. The historical API code would expose those provider statuses as HTTP 503. The publisher's fixed eight-second retry would occur during the 60/120-second cooldown and could not recover the scan. The fact that all five requests returned 503 over a roughly 43-second window is consistent with one venue-wide cooldown.

This is a stronger, code-path-based hypothesis than the earlier broad guess that both Binance and Bybit failed. It is still **not a proven upstream status**: the historic publisher discarded response bodies and Retry-After, and the Render logs contain only the Uvicorn completion status. No 418 vs 429 value or provider body can be recovered from those log lines. Do not report this as a confirmed provider-side root cause.

### Separate hourly-report proxy failures

The same Render log window recorded HTTP 503 for /api/v1/research/hourly/latest and /api/v1/research/hourly/history. At the deployed commit these routes proxied private GitHub report files and returned 503 when GITHUB_RESEARCH_READ_TOKEN was absent, when GitHub rate/access errors were mapped to 503, or when GitHub was unreachable. No environment variable values or secrets were read in this audit. Those proxy responses are a separate publication/display path and do not identify the cause of the five summary-endpoint failures.

Read-only error-level logs and text searches for Binance, Bybit, ExchangeDataError and Retry-After returned no additional entries for the historical interval. No upstream response body is available.

### Corrective work on PR #121

The PR branch preserves provider HTTP bodies/status/Retry-After, distinguishes 418/429 from transient 5xx, and shares a venue-wide cooldown. Binance 418 pauses Binance requests and permits independent Bybit Spot sourcing with separate candles and same-venue trades; 403/429/451 remain fail-closed. The publisher honours bounded Retry-After backoff. These changes address the likely failure mechanism, but current live API tests are still required to verify behavior.

## Production 418 finding and independent-provider recovery — 2026-12-25

The owner supplied a live Render UI audit (25 December 2026, local +05:45) showing Binance HTTP 418 for BTCUSDT, ETHUSDT, BNBUSDT, XRPUSDT and SOLUSDT on each of 1h, 4h and 1d. All five rows had zero completed candles, no source, and unavailable/stale trade references; the UI suppressed fallback. The owner also observed fresh Coinbase BTC/ETH spot observations and a loaded CoinPaprika catalogue. Bybit's direct Render routes were not independently verified in that audit. These observations are owner-supplied production evidence, not an automated test performed by this PR.

Interpretation: Binance 418 is a Binance egress-IP ban/rate-limit condition. The adapter must honor Retry-After, maintain a venue-wide cooldown, and make no further Binance network calls while the ban is active. Do not rotate IPs, disguise requests, or retry early. This does not require the entire research service to fail if another exchange is independently available and permitted. Bybit Spot can be queried as its own source, with its own timestamps, candles, trade event, validation, and attribution; it must never be used as a proxy for Binance data. Coinbase is a separate available observation source for supported products only and must not be assumed to support all five requested symbols.

The PR now implements this distinction:
- Binance 418 triggers independently attributed Bybit Spot candle failover in the 1h research-summary route.
- The multi-timeframe route also permits Bybit candle failover after a Binance 418; Binance 403, 429 and 451 remain fail-closed and do not trigger alternate-provider access.
- For Bybit candles, the latest trade must also come from Bybit. Cross-venue candle/trade mixing remains rejected.
- The Binance adapter's shared 418 cooldown remains in force; subsequent symbols do not send more Binance requests during the ban.
- If Bybit is unavailable, stale, incomplete, or rate-limited, the API returns unavailable/partial diagnostics and never claims fresh success.
- Tests were added for 418-to-Bybit failover in both research-summary and multi-timeframe paths, including same-venue trade provenance. These tests are added but have not yet executed in CI.

Owner-reported production coverage at audit time: 0/5 Binance scans fresh; 5/5 Binance requests returned 418; 2/2 Coinbase BTC/ETH spot observations were live-verified. Bybit status from Render remained unverified. No production deployment was performed.

## 418 cooldown default and successful-fallback provenance — 2026-12-25

The PR branch now uses a 259,200-second (three-day) default cooldown for HTTP 418 when the provider omits Retry-After, rather than the previous 120-second default. This is deliberately conservative because the owner-reviewed Binance documentation describes bans that can extend to three days. If Retry-After is present, its full value is honored instead. Tests were added for this default on both adapters. When Bybit independently supplies valid data after Binance 418, the successful research-summary report now retains the Binance upstream status and Retry-After in request metadata and the candle fallback object, rather than losing the restriction details when the HTTP response succeeds.

## Independent reinspection checkpoint — 2026-12-25 16:45 UTC

- Repository boundary revalidated: all reads and writes in this checkpoint were confined to `subediujwal/crypto-live-data-network`.
- Current PR #121 head after the Retry-After preservation follow-up: `e852a07e451d85adb4d91d66d9b4ceaa108111f1`; base `main` at `282f053f0bda7e2165098d3f7e3a5e411cd3bb6a`. PR #121 remains open, draft, and unmerged.
- Four source/test commits on the PR branch: Binance adapter `c66c94d73aacc8b3ed7197b2aaa25959ba35afd4`; Bybit adapter `09fd13bef813cd809ce91c3151a55a3f68b4d098`; Binance HTTP-date regression `dfd57eb94b9e2c245941da2953a46e9a860a4d92`; Bybit HTTP-date regression `e852a07e451d85adb4d91d66d9b4ceaa108111f1`.
- Independent code review found that the adapters used the original Retry-After value to calculate the monotonic cooldown but re-emitted a normalized seconds value on the first upstream failure. This discarded the exact upstream HTTP-date representation. The first error now preserves the original Retry-After header verbatim; the adapter still enforces the parsed full cooldown internally, and later blocked requests report the remaining seconds. This change is applied to Binance and Bybit.
- Two regression tests were added: HTTP-date Retry-After is preserved exactly, and a second endpoint is blocked locally without another upstream request while the shared cooldown is active. These tests are **added but not executed**.
- Exact prior-head Actions run `51816291906` for commit `9d8589a61965522fba55534253657935c3edc2fd` completed as failure; job `160192656617` had `steps: null` and `logs_url: null`. No test command ran. A new exact-head Actions run `51816544525` for `e852a07e451d85adb4d91d66d9b4ceaa108111f1` was queued at this checkpoint; its outcome must be rechecked before any test claim. The available GitHub connection did not expose the top-level failure annotation or repository Actions billing/settings details.
- Read-only Render inspection reconfirmed service `srv-dcme15bl550s738dak50` is Free, Singapore, on `main`, with auto-deploy disabled. Latest live deploy `dep-dcn6puks728c73dd8d2g` is on commit `f36c456d9daba2ee373a981953fba6f6c0f85a5e`, status `live`. No production deployment or provider request was initiated.
- Render's returned seven-day log query contained no `/api/v1/research/summary/*` request records and no error-level application records; returned application traffic consisted of repeated health-check requests. This is not evidence of successful market-data research. Health checks do not prove exchange connectivity.
- Owner-supplied live UI evidence remains the only production symbol evidence in this audit: Binance HTTP 418 and zero completed candles for BTCUSDT, ETHUSDT, BNBUSDT, XRPUSDT and SOLUSDT across 1h/4h/1d, with fallback suppressed. Coinbase BTC/ETH spot observations were live at the owner's observation time, but do not establish the required OHLCV coverage. Bybit Spot candle/trade availability from Render remains **unverified for all five symbols**. The available external retrieval path could not open Bybit's public time endpoint; this is a tooling/access limitation, not proof that Bybit is down.
- Main's `.github/workflows/hourly-research.yml` remains manual-only. The PR branch has cron `17 * * * *`, a concurrency group with `cancel-in-progress: false`, and a 35-minute job timeout. No scheduled run on `main` has been verified. The GitHub Tests workflow is enabled, but runner allocation is still unresolved.
- No merge, production deployment, paid resource, secret operation, IP rotation, or trade occurred. Keep Issue #120 and PR #121 open. Production remains unchanged.



## CI terminal result follow-up — 2026-12-25 16:46 UTC

- The queued exact-head PR Actions run `51816597719` for commit `f5af8f7fbc1cdfbb06f252806ca3073df8f49a1d` has now completed as `failure`. Job `160193648147` returned an empty step list; the job-log download returned `BlobNotFound`. No checkout, dependency installation, syntax check, pytest, or frontend test step executed.
- The exact code/test-head run `51816544525` for `e852a07e451d85adb4d91d66d9b4ceaa108111f1` also failed with `steps: null`, `logs_url: null`; no test command executed. The failure is a pre-execution runner/provisioning blocker, not a test assertion failure. The connected GitHub tools do not expose a top-level failure annotation or the repository's Actions billing/runner eligibility settings, so the account-level cause remains unknown.
- Therefore the full suite and the two newly added HTTP-date Retry-After regressions remain **NOT EXECUTED / NOT VERIFIED**. Do not report any test pass for this PR head.
- The current branch is still a draft PR and production remains on the previously recorded Render deploy. No deployment or merge is authorized by this checkpoint.



## Runner investigation follow-up — 2026-12-25 16:46 UTC

- Latest PR branch head at this checkpoint: `de5d2b3706ec2a54bd87795f8d60076060c74a11`. Its Actions run `51816725926` failed; job `160194038763` has an empty steps list, `logs_url: null`, and the job-log endpoint returns `BlobNotFound`. No test step executed. This matches the repeated pre-execution failures on the preceding PR commits, including run `51816597719`.
- GitHub's official public status page currently reports **All Systems Operational** and no incident for 25 December 2026: https://www.githubstatus.com/ . This makes a published platform-wide Actions incident unsupported by the available evidence; it does not exclude an account-specific or isolated runner provisioning restriction.
- The workflow requests `runs-on: ubuntu-latest` (GitHub-hosted). The runner-version deprecation documentation/API found during research is specifically for **self-hosted runners**; it does not establish that a self-hosted runner-version expiry explains this repository's hosted-runner failures. Do not treat the Reddit claim about runner v2.337.0 as a confirmed cause.
- The connected GitHub integration cannot read the private run's top-level UI annotation or account-level Billing/Actions settings. Owner action required: open run `51816725926` in GitHub Actions and inspect the run/job Summary annotations; then inspect the personal account's Actions usage/budget/payment status and repository Actions policy. Do not raise spending limits or enable paid usage. If the annotation gives no cause and account settings look normal, contact GitHub Support with runs `51816725926`, `51816597719`, job IDs `160194038763` and `160193648147`, the empty steps lists, missing log blobs, and UTC timestamps.
- Until this is resolved, no full backend/frontend test suite can be claimed as executed. PR #121 remains draft/unmerged; no deployment has occurred.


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


## Autonomous mission re-audit checkpoint — 2026-12-25 (latest available evidence)

**Disposition: NOT VERIFIED COMPLETE. No production deployment or provider probe was performed.**

### Fresh repository and PR state
- Repository scope remained exclusively `subediujwal/crypto-live-data-network`.
- Latest inspected PR #121 head: `5de209207d02612932f1670189c1ff9bfb33b8bc`; this head is a documentation-only handoff update. PR #121 remains open and draft; Issue #120 remains open.
- Latest recorded code/test changes include explicit default-off gates for Bybit and Coinbase, with the gates applied to direct routes, fallback paths, analyst trade requests and data-quality reporting. Both providers report unavailable rather than silently making requests unless separately authorized and enabled.
- Production main remains behind the feature branch. The current main commit is `f68c0899146cceadf22e15695b90d58fb5ed0d92`; the Render live deploy remains `dep-dcn6puks728c73dd8d2g` / `f36c456d9daba2ee373a981953fba6f6c0f85a5e`. Render service is Free, Singapore, one instance, branch `main`, auto-deploy disabled.

### Exact-head CI and local execution
- Exact-head workflow run `51819248003` was re-run once during this re-audit. The rerun again completed as failure before any job step: job `160205718322`, `steps=null`, no downloadable job logs. **No tests ran; this is not a test failure and not a test pass.**
- The GitHub connector does not expose the top-level Actions Summary/Annotations or account/repository runner-capacity policy. The underlying runner-allocation cause is therefore still unverified. Do not enable paid usage.
- A read-only local `git clone` attempt from the available execution environment failed because `github.com` could not be resolved. No project checkout was available for local pytest execution.
- Test additions remain **IMPLEMENTED BUT NOT TESTED**. Full backend/frontend suite and exact-head test pass remain blocked.

### Production and provider evidence
- Render service metadata and deploy history were rechecked. Filtered Render research-request logs returned no research-summary requests in the available window; the available application logs contain historical hourly research 503 responses from 2026-12-24 and ordinary health checks. No recent successful research scan is evidenced.
- No Binance market-data request was sent: the owner-supplied HTTP 418 ban evidence remains the latest explicit Binance evidence, and probing during an active/unknown ban window would be unsafe.
- No Bybit or Coinbase production probe was sent. The feature branch keeps both disabled by default: Bybit has an unresolved Singapore/jurisdiction permission issue; Coinbase's market-data terms do not clear this ChatGPT-facing AI use absent written permission. OKX also lacks required third-party market-data permission; Kraken does not currently provide the required validated candle plus event-time trade coverage.
- The Binance cooldown on the feature branch is shared within the running adapter/process, but it is in-memory and resets on process restart. A restart-durable no-cost shared store is not configured. This remains a critical limitation against the strict “never retry during an active ban” requirement after restarts.
- Historical owner-supplied evidence remains 5/5 symbols returning Binance HTTP 418 with zero completed candles for 1h/4h/1d. It is historical, not a current probe. Requested candle count, latest candle timestamp/age and same-venue recent-trade timestamps were not present in that supplied snapshot. Current production evidence remains 0/15 cells independently verified fresh.

### Scheduling
- `main` still has `workflow_dispatch` only. The feature branch declares `17 * * * *` UTC, concurrency group `hourly-market-research`, `cancel-in-progress: false`, and a 35-minute job timeout. GitHub scheduled workflows execute from the default branch; therefore the feature-branch cron is not an active production schedule until safely merged to main. No successful scheduled run is verified.
- Render Cron is not a permitted free replacement. No paid scheduler or external service was created.

### Current completion labels
- Binance 418 interpretation and fail-closed/cooldown code: **IMPLEMENTED BUT NOT TESTED** on PR branch; production main is not updated.
- Bybit/Coinbase safe default-off policy gates: **IMPLEMENTED BUT NOT TESTED**; neither provider is cleared/live-verified.
- Full automated test suite: **BLOCKED** before runner allocation; no tests executed on exact head.
- Five-symbol, 15-timeframe production scan: **BLOCKED / NOT PRODUCTION-VERIFIED** (0/15 fresh verified).
- Hourly schedule: **IMPLEMENTED BUT NOT PRODUCTION-VERIFIED** on feature branch; main remains manual-only.
- Restart-durable Binance cooldown: **BLOCKED** pending a permitted no-cost durable storage design.
- Production deployment: **NOT STARTED**; explicit owner approval is required and auto-deploy remains off.

### Exact owner actions needed to unblock
1. Inspect GitHub Actions run `51819248003` in the GitHub UI, including Summary/Annotations and account/repository Actions usage, policy and runner capacity. Do not enable paid usage.
2. Obtain written provider permission for the exact ChatGPT-facing data use and Singapore runtime before enabling Bybit, Coinbase or another source.
3. Decide/authorize a no-cost restart-durable cooldown mechanism, or accept a manual Binance re-enable procedure that prevents requests until the ban window has expired.
4. After a free runner is restored, run the full suite on the exact PR head; then verify provider access and all 15 production symbol/timeframe cells without probing a banned source or enabling uncleared providers.
5. Merge/activate hourly scheduling only after CI and review pass; verify an actual scheduled run. Request explicit production deployment approval separately.

No production state, secrets, paid resources, provider access flags, or trading functionality were changed in this checkpoint.


## Production-code-path safety finding — deployed commit rechecked

The deployed Render commit `f36c456d9daba2ee373a981953fba6f6c0f85a5e` was checked directly, not inferred from a later feature-branch diff. Its `app/main.py` blob is `51a700b0cc60bb795ee969b99a15cf9c88f87e61` and contains no `BYBIT_DATA_ACCESS_ENABLED` or `COINBASE_DATA_ACCESS_ENABLED` opt-in gates.

Observed deployed-code paths:
- Direct Bybit ticker route `/api/v1/market/bybit/{symbol}` calls `bybit_adapter.get_ticker` (around line 457).
- Direct Bybit candle route `/api/v1/candles/bybit/{symbol}` calls `bybit_adapter.get_klines` (around line 563).
- Direct Coinbase trade and candle routes call Coinbase adapters (around lines 511 and 539).
- Multi-timeframe analysis attempts Bybit after non-restriction Binance errors, but explicitly stops on Binance 403/418/429/451 (around line 660).
- **The deployed single-timeframe research-summary route attempts Bybit fallback for every Binance `ExchangeDataError`, including HTTP 418** (around line 842). This differs from the multi-timeframe route and from the intended restriction handling. Whether that Bybit request succeeded or was blocked was not independently observed; this is a code-path finding, not a live network claim.
- The analyst path schedules Bybit trade observations and schedules Coinbase observations for USD-quoted pairs without the new provider opt-in gates (around lines 1110–1135).

The feature branch `fix/research-scan-reliability` contains default-off Bybit/Coinbase gates and checks them on direct routes, fallback paths, and analyst scheduling. However, that branch is not deployed. Therefore the current production deployment is not yet protected by the feature-branch provider access policy. No production request was made and no environment setting or deployment was changed.

**Required disposition:** keep PR #121 open/draft and do not deploy until exact-head CI passes and the provider-gate changes are reviewed. Treat production's existing Bybit/Coinbase paths as a potential unauthorized-access exposure if those endpoints are called; available filtered logs did not show a recent research-summary request, and do not prove that no other endpoint was used.
