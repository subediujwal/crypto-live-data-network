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
- Retries are limited to transient HTTP statuses (408, 425, 500, 502, 503, 504); 418/429 rate limits and 403/451 access restrictions are not retried and network errors, with exponential backoff and jitter.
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

The publisher's retryable HTTP set deliberately excludes 418 and 429. Binance/Bybit rate limits are not retried by the hourly collector; the provider's Retry-After is preserved for operators and the next scheduled attempt. The API propagates 418/429 rather than translating them to a generic 503. Fallback is not attempted after Binance 403/418/429/451, so the scanner does not evade provider access, regional or rate-limit restrictions.

## Final technical audit additions — 2026-12-25

The research-summary route now uses exchange clocks and validates the candle window before indicator analysis:
- Binance server time is fetched and passed into the Binance candle adapter; Bybit's response-level server timestamp is used for its candle finality.
- Every candle's open/close timestamps and `is_closed` flag are cross-checked against the venue's server time. Future-dated opens are rejected.
- Candle coverage, fixed-interval alignment, interval continuity, close-time convention, OHLC bounds, finite positive OHLC values, and non-negative volume are validated.
- The latest completed candle must be within one requested interval plus a 15-second tolerance of exchange server time.
- If primary candles fail validation, an independently attributed Bybit window may be used. Binance 403/418/429/451 errors fail closed and never trigger a Bybit attempt.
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