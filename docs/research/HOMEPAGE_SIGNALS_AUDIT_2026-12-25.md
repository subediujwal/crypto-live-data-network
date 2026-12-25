# Homepage Multi-Market Signals — Implementation Audit (2026-12-25)

## Scope

Owner request: add the multi-market research signal to the original Crypto Live Data Network home page and continue hardening it until it is ready for use.

Repository: `subediujwal/crypto-live-data-network`  
Branch: `feat/homepage-multi-coin-signals`  
Pull request: https://github.com/subediujwal/crypto-live-data-network/pull/93  
Latest reviewed code head before this audit document: `44d1a06925cda96d8d2416afb3f1a52c328cc9f5`  
PR base: `main` at `69e8e1dade2d06162cbd30a2266c88278c361121`.

## Current implementation

- The home page contains an "Analysed market watchlist" panel for BTCUSDT, ETHUSDT, BNBUSDT, XRPUSDT and SOLUSDT.
- It loads once when the original home route `/` is opened and when the user returns home; it can be manually refreshed and has no background polling loop.
- Each market is analysed using completed Binance Spot 1h, 4h and 1d candles plus a separate fresh event-time-verified Binance public trade for the same pair. Incomplete, stale, wrong-symbol, wrong-venue or unverified evidence fails closed to HOLD.
- BUY/SELL is explicitly labelled "CONDITIONAL BUY/SELL". The home card now shows the reference trigger, invalidation level, two targets and the completed-4h-candle activation condition. The setup is not active until that condition is met.
- The compact API mapping now preserves scenario/evidence details, trade source and event timestamp instead of discarding the conditional setup data.
- The UI retains HOLD reason text and displays price only when the separate trade observation is live-verified.
- The API response is cached in process memory for five minutes when complete, 60 seconds when partial and 15 seconds when all markets are unavailable. The client reads the returned TTL and retries on home re-entry at the matching interval (capped at five minutes); request failures become retryable after 30 seconds. Manual refresh is available. Process restart clears the cache.
- The homepage endpoint's global request budget was raised from 6 to 60 requests per minute. This is a process-wide visitor limit; a five-minute backend cache and bounded refresh lock prevent each cached page view from causing a new five-market upstream scan. Added a regression for the configured limit.
- The five symbol jobs now share one total monotonic deadline derived from the 12-second multi-timeframe candle bundle, Binance adapter timeout and a three-second margin. Each future receives only the remaining time; late results fail closed to HOLD/timeout. Added a deterministic fake-future test for decreasing remaining time and cancellation.

## Changes in this continuation

- `app/main.py`: return scenario/evidence/source metadata in the homepage summary; shared five-market deadline.
- `app/web/app.js`: show the conditional badge, trigger, invalidation, targets and activation rule.
- `app/web/styles.css`: compact responsive conditional setup details and mobile-safe badges.
- `app/request_budget.py`: allow up to 60 cached homepage signal requests/minute rather than 6.
- `tests/test_market_signal_api.py`: verify scenario/evidence preservation and realistic shared-deadline behavior.
- `tests/frontend_market_data.test.cjs`: exercise the homepage signal renderer and verify the conditional details.
- `tests/test_request_budget.py`: verify the homepage route budget configuration.

## Verification status

- Source-level review completed for the route, helper, HTML mount, home-page initialization, manual refresh handler, five-minute re-entry refresh, mobile styles, request budget and tests.
- Exact-head Actions runs `51744230240` (push) and `51744236163` (pull_request) for code/test head `c844b947a19ef1a1e948a0390565e3557700f68d` failed before exposing any steps (`steps=null`). A retry of the pull_request job also failed with no steps. Earlier log retrieval returned `BlobNotFound`. No backend pytest, Node test, JavaScript syntax or compile command can be confirmed as executed. Treat CI as BLOCKED/UNVERIFIED, not as a source-code test failure and not as a pass.
- The latest code adds adaptive cache expiry; the README and audit/handoff docs have also been updated. The current branch head must be rechecked and exact-head CI rerun once runner availability is restored.
- No live Binance provider run or real browser/iPhone rendering test was completed in this continuation.
- Render production service was not deployed. The production deploy is separately gated by explicit owner approval; do not deploy automatically.

## Remaining readiness gates

1. Restore GitHub Actions runner availability without upgrading or enabling paid spending. Then run the full workflow on the exact PR head: `python -m pip install -e ".[dev]"`, `node --check app/web/app.js`, `pytest -q`, and `node --test tests/frontend_market_data.test.cjs`.
2. Review any test failures and fix them; rerun the complete exact-head suite.
3. Verify live Binance source responses and confirm the endpoint respects server-time candle completion, fresh same-pair trade timestamps, rate limits and fail-closed behavior.
4. Verify the home page on desktop and iPhone-sized viewport: initial load, BUY/SELL conditional display, HOLD, stale/unavailable states, manual refresh, re-entry refresh, and accessibility/status announcements.
5. Complete independent review and update PR #93 from draft only after all checks pass.
6. Merge only after tests and independent review pass. Production deployment remains a separate action requiring explicit owner approval.

## Safety and cost boundaries

No exchange credentials, account endpoints, trading orders, automated trading, paid services, subscriptions or Render plan changes were introduced. No production deployment was performed. The signals are deterministic research scenarios, not predictions, win-rate estimates, personal recommendations or executable orders.


## Adaptive cache expiry — additional review

- The first adaptive-cache implementation returned 60-second/15-second TTL values but the cache lookup still used the fixed 300-second constant. This mismatch was caught in source review and fixed: cache reuse now reads the TTL stored in the cached report.
- Added backend regression coverage verifying an all-unavailable cached report older than 15 seconds is refreshed. Added frontend regression coverage verifying partial responses shorten the next home-entry refresh interval to the server-provided 60 seconds.
- Complete reports retain the five-minute cache; partial reports use 60 seconds; all-unavailable reports use 15 seconds; request failures retry on home re-entry after 30 seconds. There is still no background polling.


## Latest PR checkpoint

- PR #93 remains open/draft and GitHub reports it mergeable; branch is 79 commits ahead and 0 behind main at the latest comparison. The PR head is `2205a4e8b56c8c9db8511c6f170b5fbf19763722`.
- The exact latest push and pull_request workflow runs (51744422501 and 51744426662) both failed with `steps=null`; no test steps ran. Do not merge based on this status.


## Documentation-only follow-up checkpoint

- Latest PR head at this checkpoint: `909bd0987c4ec116782ec8952fc531eca258bbb5`; the code/test files have not changed since the adaptive-cache application/test head described above.
- Latest docs-only head Actions runs 51744573416 and 51744577619 also failed before steps were exposed. No test commands ran; the runner issue remains unresolved.


## Manual refresh semantics

- The manual reload control now requests /api/v1/analysis/homepage-signals?force_refresh=true. The backend bypasses a still-valid complete/partial cache only when the cache age reaches the 60-second force-refresh cooldown; within the cooldown it returns the cached result and exposes cache_status=cached. For partial/all-unavailable states, the shorter adaptive cache TTL remains authoritative.
- Added a backend regression that makes an initial scan, confirms an immediate forced request remains cached, advances the monotonic clock beyond the cooldown, and confirms a new five-market scan runs. Added a frontend regression asserting the button sends the force-refresh query.
- README now documents the cooldown.


## Manual refresh implementation details

- The frontend manual reload now calls /api/v1/analysis/homepage-signals?force_refresh=true. The backend honours the force flag only after min(cached report TTL, 60 seconds) has elapsed; during cooldown it returns the cached report and labels cache_status=cached.
- Added backend test test_homepage_manual_refresh_bypasses_cache_after_cooldown and frontend test manual homepage reload requests a rate-limited fresh scan. The endpoint's limitations text now documents the 300/60/15-second adaptive cache periods.
- Current app/test head after these changes is recorded in the project handoff; full CI remains blocked by Actions jobs with no exposed steps.


## Concurrent refresh availability

- Found that a request arriving while another refresh held the lock always received 503, even if a valid cached report was available. The lock-contention path now serves the still-valid cache immediately; it returns 503 only when there is no usable cached report. This keeps the home page available to concurrent visitors without waiting on the upstream scan.
- Added regression test test_homepage_signal_serves_valid_cache_during_another_refresh, checking cached response and cache age under lock contention.
- Manual refresh UI also displays the cached/fresh status returned by the server; force refresh remains protected by the cooldown.


## Latest branch and CI checkpoint

- Latest application logic commit: 15e9758e8ca51d8da73aed7d498a28e6034f639f; latest backend test commit: 4b62b1ef5ea314d4fdcf3f1bd7942ed2fa05ef11; latest PR/docs head at this checkpoint: 586bf1da4787bb1e1b958480b852c9b8be67c52d.
- Exact-head push run 51745384035 failed with steps=null; no test command is confirmed to have executed. Prior repeated push and pull_request attempts on this branch show the same no-step failure pattern. Do not mark tests passed or treat the runner failure as a code assertion failure.
- PR #93 remains open/draft and structurally mergeable; the branch is ahead of main with no behind commits at the last comparison. It is not ready to merge until CI executes and live/browser checks are completed.
