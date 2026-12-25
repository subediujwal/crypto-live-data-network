# Crypto Live Data Network — Final Research Scan Audit
Date: 2026-12-25
Scope: `subediujwal/crypto-live-data-network` only

## Executive status

**Production research scanning is degraded, not fixed.** The owner performed live Render UI checks and observed Binance HTTP 418 for all five configured symbols on 1h, 4h, and 1d. The live UI returned zero completed candles and suppressed alternate-provider fallback. This report records those as owner-supplied production observations; this PR's authoring environment did not independently retrieve the raw Render JSON endpoints.

A code change is now prepared on draft PR #121 to treat Binance HTTP 418 as a Binance-only IP-ban condition: stop Binance network requests for the ban window and query Bybit Spot independently, with its own candle validation and same-venue recent-trade verification. This is a provider failover, not a proxy, IP rotation, or retry against Binance. HTTP 403/429/451 remain fail-closed. The branch is not deployed.

## Owner-supplied production observations

Audit performed by the owner on 25 December 2026, local time UTC+05:45, through the Render root UI and `/openapi.json`.

| Symbol | Binance 1h/4h/1d | Completed candles | Fallback | Source | Validation |
|---|---|---:|---|---|---|
| BTCUSDT | HTTP 418 | 0 | Suppressed | None | Fail |
| ETHUSDT | HTTP 418 | 0 | Suppressed | None | Fail |
| BNBUSDT | HTTP 418 | 0 | Suppressed | None | Fail |
| XRPUSDT | HTTP 418 | 0 | Suppressed | None | Fail |
| SOLUSDT | HTTP 418 | 0 | Suppressed | None | Fail |

The owner also observed fresh Coinbase BTC and ETH spot observations (2/2, event age approximately one second at observation time) and 100 CoinPaprika assets loaded. Those feeds do not establish valid OHLCV coverage for all five requested symbols. Bybit's direct Render market/candle routes were not independently tested in the owner audit. Therefore Bybit production availability remains unknown.

## Root cause and safe interpretation

The production UI's explicit Binance 418 is stronger evidence than the earlier historical publisher 503 report. HTTP 418 indicates Binance has imposed an IP-level ban/rate restriction. The Render egress IP is the relevant source identity; rotating IPs, disguising traffic, or retrying before Retry-After would violate the provider restriction and is prohibited.

The old production route failed closed on 418 and did not attempt Bybit. That protected Binance's restriction but unnecessarily made the entire research result unavailable even if a different exchange could independently supply the same market. A separately attributed Bybit Spot request is an independent source, not a method to access Binance through another route. The code must never describe Bybit observations as Binance data or combine Binance candles with Bybit trades.

## PR #121 changes prepared

The following changes are on branch `fix/research-scan-reliability` and draft PR #121:

- Preserve upstream response status/body and Retry-After diagnostics.
- Binance shared cooldown for HTTP 418/429 and explicit access restrictions; no Binance network retry while the cooldown is active.
- Independently attributed Bybit Spot candle failover after Binance 418 in the 1h research-summary route.
- Independently attributed Bybit Spot candle failover after Binance 418 in the multi-timeframe route.
- Same-venue trade observation required for Bybit candles; no cross-venue mixing.
- Binance 403/429/451 remain fail-closed. A 429 is retried by the hourly publisher only when the complete Retry-After wait fits the bounded retry budget; 418 is not retried.
- Existing candle timestamp, continuity, OHLCV, coverage and freshness validation remains mandatory for Bybit fallback.
- Added regression tests for research-summary 418-to-Bybit failover and multi-timeframe 418-to-Bybit failover, including same-venue trade provenance.
- Updated README and research diagnostic to describe the distinction between provider-specific ban handling and independent source failover.

**Important:** these are code and test additions, not executed verification. The PR remains draft until the test suite runs successfully.

## Scheduling

- `main` workflow `.github/workflows/hourly-research.yml` is still manual-only (`workflow_dispatch`); hourly scheduling is not active on production main.
- PR #121 branch workflow includes cron `17 * * * *` plus manual dispatch and a concurrency guard.
- GitHub Actions jobs for the PR continue to fail before runner assignment. Latest inspected run: 51814798177; job 160187906219; `runner_id=0`, no runner name, zero steps. This is consistent with a pre-assignment rejection, but the precise account/repository reason is not available from the job payload inspected here.
- Do not enable paid usage to resolve the runner issue. Owner should inspect the top-level run annotation and account Actions billing/budget settings, then contact GitHub Support if no free-plan setting explains the rejection.

## Deployment evidence

Render service: `crypto-live-data-network-api` (`srv-dcme15bl550s738dak50`), Free plan, Singapore, configured branch `main`, auto-deploy disabled.

Latest Render deploy inspected: `dep-dcn6puks728c73dd8d2g`, live, commit `f36c456d9daba2ee373a981953fba6f6c0f85a5e`. Current GitHub `main` is `282f053f0bda7e2165098d3f7e3a5e411cd3bb6a`, three documentation-only commits ahead of that deployed commit. No code changes from PR #121 have been deployed. No production deployment was initiated.

## Test and verification ledger

| Check | Result |
|---|---|
| Owner live UI Binance checks | 0/5 fresh; all 5 returned HTTP 418 across 1h/4h/1d |
| Owner live Coinbase BTC/ETH spot checks | 2/2 live-verified at observation time |
| Owner live Bybit check | Not performed / unknown |
| OpenAPI schema | Owner reports v0.5.0, 26 routes |
| Repository code edits | Added on draft PR #121 |
| Automated tests | Added, not executed successfully |
| Latest PR Actions run | Failed before runner allocation; 0 steps |
| Hourly cron on main | Not active |
| Hourly cron on PR branch | Configured, not verified by a successful scheduled run |
| Production deploy of PR changes | Not performed; explicit approval required |

## Required next actions

1. Owner checks GitHub Actions run annotation and free-plan billing/budget status; do not enable paid spending.
2. Obtain a successful test run on the exact PR #121 head. Run the full backend/frontend suite, not just the new regression tests.
3. Verify Bybit Spot independently from Render for BTCUSDT, ETHUSDT, BNBUSDT, XRPUSDT and SOLUSDT, including 1h/4h/1d candle windows and recent trades. Record exact HTTP status, response timestamps, candle counts, validation, and source provenance.
4. Re-check the five-symbol hourly research endpoint. Required completion is 5/5 fresh, validated symbols, with source and fallback counts explicit. If Bybit is unavailable or fails validation, report partial/unavailable; do not fabricate success.
5. Verify the hourly workflow on a successful scheduled run after it is merged to main.
6. Only after CI and live evidence are satisfactory, request explicit production deployment approval. Then deploy and independently verify the deployed commit and live report.
7. Keep Issue #120 and PR #121 open until the above evidence exists.

## Completion checklist

- [x] Owner supplied direct production evidence of Binance HTTP 418 affecting all five symbols.
- [x] Root cause interpretation recorded; Binance IP-ban restrictions will be respected.
- [x] Independent Bybit failover implementation prepared for HTTP 418 on the PR branch.
- [x] Same-venue trade provenance retained in the fallback path.
- [x] Regression tests added for both research-summary and multi-timeframe paths.
- [ ] Full automated test suite passes on exact PR head.
- [ ] Bybit production availability independently verified for all five symbols.
- [ ] Five-symbol scan produces fresh validated results.
- [ ] Hourly workflow runs successfully on schedule.
- [ ] PR merged after review and verification.
- [ ] Production deployment explicitly approved, completed, and verified.

**Final status: NOT DONE.** The branch now has a proposed independent-provider recovery path, but test execution, Bybit live verification, hourly automation, merge, and production deployment remain outstanding.


### 418 cooldown and fallback diagnostics refinement

If Binance or Bybit returns HTTP 418 without a Retry-After header, the PR branch now applies a conservative 259,200-second (three-day) cooldown, matching the maximum ban duration described in the owner-supplied Binance documentation review. An explicit Retry-After is always honored instead. Successful Bybit fallback reports retain the primary Binance upstream status and Retry-After in both request metadata and the candle fallback object. Regression assertions cover the 418 status and Retry-After provenance. These changes are untested until CI runs.

### Multi-timeframe signal-builder compatibility

A further code-path audit found the public signal report builder still hard-coded Binance-only validation even after the multi-timeframe fetcher could retrieve Bybit candles and a Bybit trade. The PR now accepts homogeneous, same-venue Binance or Bybit Spot evidence, requires the trade source to match that venue, and reports the actual source exchange in the reference-price object. Bybit multi-timeframe rows now explicitly carry exchange-server-time completion provenance. A regression test asserts complete candle coverage, a fresh same-venue Bybit trade, and Bybit attribution after a Binance 418. This test remains unexecuted until CI can allocate a runner.

## Verification supersession — 2026-12-25 16:40 UTC

This section supersedes the earlier SHA/run values above:
- Current `main`: `f68c0899146cceadf22e15695b90d58fb5ed0d92`. It is four documentation-only commits ahead of the latest Render deploy; comparison shows no code files changed since the deployed commit.
- Current PR branch at the time of this update: `bd1a63f4cfa7bb0eb37f14a7bd828edbc0bd3d9d`; its latest change after the code/test head is documentation-only. PR #121 remains draft and mergeable.
- Latest code/test-head Actions run: `51816032608`, job `160191826261`, head `3ce917cc92a4682ca66213b6c36184efcf8b5bce`. It failed before runner assignment with `runner_id=0`, no runner name and zero steps. No test process started.
- The PR now also updates the public signal builder to accept homogeneous same-venue Bybit evidence, exposes the actual Bybit reference-price source, and includes primary fallback status/Retry-After diagnostics. Regression assertions cover this path and the original Binance 418 response body.
- The Render service remains Free, one instance, auto-deploy disabled. Latest deploy remains `dep-dcn6puks728c73dd8d2g` at `f36c456d9daba2ee373a981953fba6f6c0f85a5e`. No PR code has been deployed.

## Latest exact-head verification status — 2026-12-25 16:41 UTC

- Current code/test branch head at this update: `08ffedb41059390c102811d3fa92a916abb3d80a`.
- Latest Actions run on that exact head: `51816224689`, job `160192439168`; it completed as failure before runner assignment (`runner_id=0`, no runner name, zero steps). No tests ran.
- The same-venue signal builder now validates homogeneous Binance or Bybit Spot evidence, exposes the actual selected exchange, and carries fallback status, upstream body, and Retry-After into signal diagnostics. Existing Binance-specific diagnostic wording remains covered by the regression tests.
- The 418 failover regression tests cover hourly summary fallback, multi-timeframe fallback, same-venue trade freshness, fallback attribution, and retained Binance status/Retry-After/body. They are still unexecuted due the runner blocker.
- Production remains on Render deploy `dep-dcn6puks728c73dd8d2g` / commit `f36c456d9daba2ee373a981953fba6f6c0f85a5e`; auto-deploy remains disabled.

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



## Independent provider due-diligence follow-up — 2026-12-25 16:47 UTC

- **Bybit:** official restricted-jurisdiction guidance (last updated 2026-10-16) lists Singapore as an excluded jurisdiction. Render's production service is hosted in Singapore. Bybit's separate API integration guidance explicitly mentions US and mainland-China IP restrictions, but does not list Singapore. This does not prove the public market-data endpoints will return a geographic 403/451, nor does API reachability alone establish permission. Do not probe or enable Bybit from the Singapore-hosted service until its public-market-data use from that hosting location is confirmed as permitted. Do not change region, rotate IPs, or disguise origin to get around a restriction. Sources: https://www.bybit.com/en/help-center/article/Service-Restricted-Countries/trade/spot and https://bybit-exchange.github.io/docs/v5/guide .
- **Kraken candidate:** official market coverage lists BTC, BNB, ETH, XRP and SOL with USDT quote markets. Its public REST OHLC supports intervals 60, 240 and 1440 minutes (1h/4h/1d), returns up to 720 completed candles plus the current candle, and its public Trades endpoint returns up to 1,000 trades. Public endpoints require no API key. Official rate guidance says public OHLC/Trades are rate-limited by IP and pair and recommends no more than one call per second; implement a shared global limiter and keep calls serial if selected. Sources: https://support.kraken.com/articles/kraken-markets ; https://docs.kraken.com/exchange/guides/general/historical-data ; https://support.kraken.com/gb/articles/206548367-what-are-the-api-rate-limits- .
- Kraken's current location guidance says it is not licensed or regulated in Singapore; this is a regulatory caution, not evidence that its public market-data endpoint is blocked. Its API guidance says prior permission is required for certain non-personal commercial uses of public data. This project is stated to be non-commercial and personal; do not redistribute the data or treat public access as an unlimited data licence. Sources: https://support.kraken.com/articles/where-is-kraken-licensed-or-regulated and https://docs-legacy.kraken.com/api/docs/guides/global-intro/ .
- No Bybit or Kraken public endpoint was successfully queried from Render in this checkpoint. Render's seven-day logs show zero requests to the existing Bybit candle and market routes, zero research-summary requests, and zero multi-timeframe analysis requests. Thus Bybit and Kraken availability, status codes, error codes, timestamp accuracy, candle continuity, trade freshness, and geographic behavior remain **unverified**. Kraken is a documented coverage candidate, not an implemented or verified fallback.
- Next permitted technical step after provider-use eligibility is resolved: implement a venue-isolated Kraken adapter with AssetPairs-based symbol resolution, exchange server-time checks, 1h/4h/1d OHLCV, recent-trade event-time verification, 1 req/s global pacing, bounded cooldowns, and unit tests; then verify it from Render only after a safe deployment is explicitly authorized.



## Coinbase and provider data-rights follow-up — 2026-12-25 16:48 UTC

- **Coinbase candidate:** Coinbase's current public market listings show BTC/USDT, ETH/USDT, XRP/USDT and SOL/USDT; the BNB top-pair listing found is BNB/USD, not BNB/USDT. Its Advanced Trade public candle endpoint is unauthenticated and documents 1h, 4h and 1d granularities with a maximum of 350 candles; public market-trades and server-time endpoints are also documented. Coinbase Singapore Pte. Ltd. holds an MAS Major Payment Institution licence. Sources: https://www.coinbase.com/converter ; https://docs.cdp.coinbase.com/api-reference/advanced-trade-api/rest-api/public/get-public-product-candles ; https://github.com/coinbase/coinbase-advanced-py/blob/master/coinbase/rest/public.py ; https://www.coinbase.com/legal/user_agreement/singapore .
- **Coinbase data-use caution:** Coinbase's Market Data Terms license personal/research use but prohibit redistribution or dissemination of Market Data and Derived Works to third parties without written consent. Because this project is explicitly intended to pass market data into ChatGPT, do not assume that non-commercial status alone resolves this restriction. Confirm whether private use through ChatGPT is covered or obtain written permission before enabling Coinbase data in this network. Source: https://www.coinbase.com/legal/market_data .
- **Bybit data-use caution:** its API Terms prohibit repackaging/reselling API or Service Data and commercial exploitation; the restricted-jurisdiction list also includes Singapore. The official Bybit AI-integration privacy page describes an authorized read-only integration returning public market data to ChatGPT, but that does not automatically grant this independent project the same authorization. Sources: https://www.bybit.com/common-static/compliance/legal/BYBIT/df1923006718fbba8ba70d7d762b9866.pdf ; https://www.bybit.com/en/help-center/article/Service-Restricted-Countries/trade/spot ; https://agent.bybit.com/mcp/privacy .
- **Kraken data-use caution:** public API documentation supports the required pairs/timeframes and public endpoints without an API key, but Kraken's API guidance says prior permission is required for certain non-personal commercial uses; its location guidance says it is not licensed or regulated in Singapore. The user's stated project is private/non-commercial, but use of a third-party AI service should still be checked against provider terms. Sources: https://docs-legacy.kraken.com/api/docs/guides/global-intro/ ; https://support.kraken.com/articles/where-is-kraken-licensed-or-regulated .
- **Provider decision:** Coinbase is a technically promising fallback for four USDT pairs, Kraken for all five, and Bybit for all five technically according to its V5 Spot API. None has been verified from Render in this audit. Do not implement/enable a provider in production until both live data correctness and the intended private ChatGPT use are confirmed to be permitted. No public redistribution is intended.

