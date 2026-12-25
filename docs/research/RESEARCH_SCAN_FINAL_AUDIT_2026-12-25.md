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


## Follow-up: deployed provider gates and exact-head runner retry

- Direct inspection of deployed commit `f36c456d9daba2ee373a981953fba6f6c0f85a5e` confirms its `app/main.py` blob `51a700b0cc60bb795ee969b99a15cf9c88f87e61` has no default-off Bybit/Coinbase access flags. The deployed code exposes direct Bybit ticker/candle routes and Coinbase trade/candle routes; it also schedules Bybit analyst trades (and Coinbase analyst trades for USD pairs) without the feature-branch gates.
- The deployed multi-timeframe path stops on Binance 403/418/429/451, but the deployed single-timeframe `/api/v1/research/summary/{symbol}` handler attempts Bybit fallback for any Binance `ExchangeDataError`, including 418. This is a source-code finding; it does not prove that a Bybit request succeeded. The feature branch corrects the policy: 418 is treated as Binance-specific, Bybit is only independently queried when its explicit access flag is enabled, and Bybit/Coinbase flags default false.
- The exact-head Actions run `51820502897` for prior head `7cda44884e22bffeccdc59ed85e266bf5497664f` has now failed before any step; job `160206098976` has `steps=null` and no job logs. No tests executed.
- Production remains unchanged; no request was made to Binance, Bybit or Coinbase, no provider flag was enabled, and no deployment was initiated. Keep the production provider-gate exposure and single-timeframe 418 fallback discrepancy open until the reviewed PR is testable and separately approved for deployment.


## Binance provider-terms gate — 2026-12-26
- The official Binance API Market Data Terms v1.0, updated 2026-12-04, cover API data including historical market data, order-book metrics and trade-flow data (section 2.1), as well as certain derived outputs (section 2.4). Section 3.3 says the API terms are additional to the CC BY-NC-SA license and that where both impose obligations the stricter obligation applies. Section 4.1 lists certain non-commercial research uses; section 4.3 separately prohibits several uses including hosting the datasets and derivative real-time/historical feeds. The combined wording requires written provider clarification for this hosted ChatGPT-facing service; this audit does not provide legal advice.
- Added `BINANCE_DATA_ACCESS_ENABLED=false` by default to the research feature branch. All Binance Spot and USD-M Futures direct routes, multi/single-timeframe analysis, signal and assistant research, hourly generation via summary, common cached analysis helper, and the private analyst report now fail closed with HTTP 503 before any Binance upstream request unless the flag is explicitly enabled.
- `/api/v1/data-quality` now reports Binance Spot and Futures as unavailable with `access_enabled=false` and no advertised data types while the flag is off. The provider flag is shown in `.env.example` and described in the README.
- The gate preserves adapter code and simulated/unit-test injection capability. A test-only pytest fixture enables the code paths for tests that use mocked adapters; dedicated policy-gate tests explicitly set the flag false and assert no upstream calls. No production environment variable was set.
- Official terms PDF: https://bin.bnbstatic.com/static/cms/cg08ou2ak0tn7mcplvfg/file/357e770240217327e18cb0709bffb5012253c00efaa7b52eb96add4d2fdb99c9.pdf
- Exact-head automated tests remain blocked by the previously recorded GitHub Actions runner allocation issue. These tests are authored but not executed in this session.


## 2026-12-26 — Research summary restriction fallback hardening

- Production audit issue #131 identified that the single-timeframe AI research summary allowed Bybit fallback after a Binance 418 IP ban, even though the endpoint should not attempt a secondary provider after explicit access/rate restrictions.
- In `get_research_summary()`, Binance statuses 403, 418, 429 and 451 now return the source-specific HTTP response immediately with `fallback_attempted=false`; no Bybit candle request is made. This is fail-closed even when `BYBIT_DATA_ACCESS_ENABLED=true`. For non-restriction transient failures, existing fallback behavior still requires the separate Bybit flag and validates Bybit candle provenance before returning.
- Added parameterized regression `test_research_summary_never_falls_back_after_binance_restriction` covering 403/418/429/451; it patches Binance server-time acquisition to raise and asserts no Bybit adapter call, exact upstream status, and Retry-After forwarding.
- Latest PR #121 head: `5bda01c2088e505dd4c22d264a8a408b6e50de3a`. Push run `51840832783` / job `160270967759`; PR run `51840835530` / job `160270977283`. Both failed before steps (`steps=null`, no logs); no tests ran. This remains NOT VERIFIED.
- The outer Binance policy gate still defaults off; PR #121 remains draft/unmerged, and production is unchanged. No alternate provider was contacted and no live feed was requested.
