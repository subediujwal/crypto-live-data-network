# Technical Analysis and Hourly Analysis audit — 2026-12-25

## Scope and current code

API repository: `subediujwal/crypto-live-data-network`
Branch: `feat/technical-hourly-data-integrity`
PR: https://github.com/subediujwal/crypto-live-data-network/pull/90

### Technical Analysis findings

The public `GET /api/v1/analysis/binance/{symbol}` route previously fetched candles without first obtaining exchange server time and did not reject a gapped or interval-misaligned candle window before calculating indicators. The AI research-summary route had a Binance-to-Bybit candle fallback, but did not independently validate the provider-specific candle close convention and continuity.

Implemented in PR #90:
- Fixed-length interval map with UTC alignment offsets (including Monday-aligned weekly candles).
- Calendar-month `1M` rejected with an explicit 422 until calendar-varying month boundaries are supported.
- Binance server time fetched before candle retrieval and passed to `get_klines`.
- Binance candles validated for timezone-aware open/close boundaries, interval alignment, exact inclusive close boundary, strict chronological order and no missing intervals.
- Bybit fallback validated separately with its exchange response timestamp and exclusive close boundary.
- Invalid candle windows fail closed; no silent filtering of missing intervals.
- Technical-analysis and research-summary responses expose completion-time reference, completed-candle count and last completed candle close time.
- Shared analysis helper used by the private analyst path also receives server-time context and strict continuity validation.

### Hourly Analysis findings

The API's hourly report endpoint is an on-demand generator with a process-local cache. The separate GitHub Actions archive workflow uses only `workflow_dispatch`; there is no hourly cron schedule. The old UI incorrectly called this “automatic research,” displayed a speculative “next scheduled check,” and reported a “schedule delayed” state. The publisher metadata also advertised a scheduled interval that did not exist.

Implemented in PR #90:
- API and manual archive metadata no longer claim a scheduled interval.
- UI now displays on-demand snapshot status, cache TTL and cache age instead of a next-run estimate.
- History copy explicitly identifies the last 24 records as process-local and subject to Render Free sleep/restart clearing.
- Manual archive workflow remains manual-only; no new schedule or paid service was added.

### Verification

- Isolated Python checks passed for contiguous Binance candles, Bybit exclusive close boundaries, missing intervals, misaligned open times, weekly UTC alignment and rejection of calendar-month intervals.
- Exact-head GitHub Actions run `51712848323` failed before runner allocation. Job had `runner_id=0`, zero executed steps and no logs. This is not a code test result.
- Full backend pytest, FastAPI integration, frontend Node tests and live browser/provider verification remain unverified.

### Remaining risks and next steps

1. Obtain a functioning no-cost test runner for the private API repository; run full pytest, frontend Node tests and compile checks on the exact final head.
2. Inspect any test failures and fix implementation or fixtures without weakening tests.
3. Verify server-time and completed-candle metadata against actual Binance/Bybit read-only public responses where permitted.
4. Verify Technical Analysis and Hourly Analysis in browser after API deployment authorization.
5. Decide whether durable hourly report history/scheduling is actually required. Current cache/history are process-local and the archive workflow is manual-only; do not imply otherwise.
6. Verify provider licensing, API CORS and Render deployment/access gates before public release.

No paid services, secrets, account endpoints, trading, orders or production deployment were introduced.


## Follow-up static review — 2026-12-25

A further source review of PR #90 found and corrected a separate multi-timeframe response bug: the result builder referenced an undefined local `fallback_used` before the enclosing bundle had returned, and it duplicated completion-time dictionary keys. The same block incorrectly described a provider server timestamp as the last completed candle close. The fix derives fallback status from the timeframe's primary error, preserves the provider timestamp/reference, and reports `last_completed_candle_close_time` as a separate field. Regression assertions were added for Binance primary and Bybit fallback provenance. These tests remain unexecuted.

Exact-head Actions run `51714374721` failed before steps were allocated (zero steps, no logs); no code test result is available. PR #90 remains draft. Full pytest, frontend Node tests, compile checks, and live browser/provider verification remain open.


## Archive release gate update

The New-research public archive publisher has been merged, but its hourly cron is intentionally paused and the workflow is manual-only. It now requires Binance `completion_time_reference=exchange_server_time`, completed-candle-only confirmation, at least 34 completed candles and a last completed close timestamp. The currently deployed Render API commit `b59541ace443f72e92504773c18f96427c7bc421` does not return this metadata (it uses local receipt time), so the archive must not publish it as verified hourly research. PR #90 contains the required backend changes but remains unverified because its private Actions job failed before runner allocation. Do not deploy or re-enable the schedule until exact-head backend tests pass and deployment is explicitly approved.


## 2026-12-25 — Static-site CORS regression coverage

- PR #90 includes exact-origin CORS for `https://new-research-market-dashboard.onrender.com`, GET/OPTIONS only, no credentials, and Retry-After exposure.
- Added tests that the deployed website origin's preflight is allowed and an unlisted origin is not granted CORS.
- The currently deployed Render API commit `b59541ace443f72e92504773c18f96427c7bc421` does not include this middleware. Browser Global Coin Search remains blocked until PR #90 passes exact-head tests and is deployed with explicit authorization.


## Follow-up fail-closed audit — server-time acquisition

A static review found that the multi-timeframe route could request Binance candles with `server_time_ms=None` after a non-restriction server-time error. The Binance adapter then used local receipt time for finality, contrary to the route's required exchange-clock contract. The route now marks all timeframes unavailable, returns the server-time error, and makes no Binance/Bybit candle calls. A regression test covers a server-time HTTP 503 and asserts no fallback. The test has been added but not run.

Latest source/test head: `ca47a494f157d558c06df437f0d2c3aae6bb74ca`. Actions runs `51715524827` and `51715522391` were queued; no test result is claimed. PR #90 remains draft.


## 2026-12-25 — Hourly archive provenance gate

A follow-up review found that the API repository's manual hourly archive publisher accepted any correctly named research-summary response, even if the response did not prove exchange-clock candle finality or a sufficient completed-candle sample. That could archive an otherwise well-formed but unverified snapshot.

Implemented on PR #90 branch:
- The research-summary API now exposes the candle completion reference and exchange timestamp alongside the last completed candle close.
- The archive publisher now rejects responses unless the timeframe and symbol match, completion is based on exchange server time, both the candle window and indicator analysis confirm completed-candle-only data, at least 34 completed candles and indicator samples exist, the last completed close timestamp is timezone-aware, and historical candles remain explicitly not live-verified.
- Added publisher tests for valid provenance, missing exchange-clock proof, incomplete candle-only claims, insufficient samples and timezone-naive close timestamps.

Commits: API response metadata `4ad2910bbfc97f9513b83c230c8bfd9cbb373a46`; publisher gate `a192edf805069f426fb95de3d234ca69854bc535`; regression tests `4d08f4abd9c407c470d45fa7cb0ff4fa4829bc8b`.

Verification status: static source review only. No workflow run was returned for the new exact head at the time of this record; the latest known backend Actions attempts failed before runner allocation. The new tests have not been executed. PR #90 remains draft, unmerged and undeployed. The manual archive workflow must remain manual-only until exact-head tests pass and deployment is separately authorized.


## Follow-up — exchange completion timestamp cross-check

The hourly publisher gate was tightened one step further: it now requires the exchange completion-time timestamp itself, validates that both the completed-candle close and exchange timestamp are timezone-aware, and rejects a last completed candle close that lies after the exchange-time reference. This prevents a response from passing based only on a string label such as exchange_server_time.

Commits: publisher `9949dfcd8b7fc202abecbe8adb4ae870c4a6358b`; regression tests `4a3d497e004bc854ecb11616d28abe9ff8fbf633`.

The exact latest head has no returned Actions run yet. These tests remain unexecuted. PR #90 remains draft, unmerged and undeployed; no production deployment or schedule activation.


## Follow-up — preserve last successful hourly archive

A further failure-path review found that the API repository's publisher always overwrote latest.json, even when all five market requests failed. That could replace usable research with an empty unavailable report.

Implemented on PR #90:
- latest.json is now updated only when at least one market report succeeded, or when no prior latest.json exists.
- A fully unavailable collection attempt is still appended to the bounded history with zero completed symbols and all failures recorded.
- Added a regression test proving the previous successful latest report survives a subsequent all-symbol failure while the failed attempt remains visible in history.

Commits: publisher `7094cdc763ea3df7a136c6201267561c418d9c1a`; regression test `230e90f958541e24cc6f9c750c21d71537ae3e40`.

Verification remains static only; no Actions run was returned for this exact head. Tests remain unexecuted. PR #90 remains draft, unmerged and undeployed.


## Latest exact-head CI result — 2026-12-25 (hourly archive safeguards)

- Latest PR #90 head: `0b7832502fcc5b8388fcb4da28f51d8ca4a9db3d`.
- GitHub Actions run `51716580638` reached completed/failure, but its job had zero executed steps and no retrievable logs; the step list is empty. It did not run the newly added archive tests or the backend suite.
- No code test result can be claimed. Keep PR #90 draft and do not merge/deploy. Continue static review and seek a no-cost runner; do not purchase or upgrade GitHub/Render services.


## Latest publisher integrity review — 2026-12-25

The hourly publisher now rejects Bybit fallback even when its response includes a valid exchange timestamp; the API labels that clock as `bybit_response_server_time`, while the Binance-only archive requires actual Binance Spot venue and `exchange_server_time`. Publisher checks include request/window venue, no fallback, completed-only flags, at least 34 completed candles and indicator samples, timezone-aware timestamps, last close not later than exchange time, last completed hourly close no more than 3,660 seconds old, and historical candles not live-verified. Regression tests cover Bybit fallback, stale candles, missing provenance, insufficient sample, naive timestamp and last-good report preservation. The timezone assertion was aligned with the actual validator error text.

Latest source/test head: `bc8e124daf82d740e655521c78cb9319278362b7`. Actions run `51717579412` was queued; previous run `51717572869` failed before steps/logs. Tests remain unexecuted; PR #90 stays draft.
