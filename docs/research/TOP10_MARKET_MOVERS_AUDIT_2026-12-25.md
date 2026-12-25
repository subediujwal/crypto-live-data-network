# Top 10 Market Gainers and Losers — Initial Audit

**Date:** 2026-12-25  
**Repository:** subediujwal/crypto-live-data-network  
**Branch:** feat/top10-market-movers  
**Status:** Feature implementation added on this branch; automated verification is pending.

## Findings

1. The original website's Market Leaders section is `section#top-coins` in `app/web/index.html`. It currently contains the Top 100 market-cap table and pagination, but no Top 10 Gainers or Top 10 Losers panels.
2. `app/web/app.js` loads `GET /api/v1/coins/top-market-cap` in `loadTopCoins()`. The existing `renderTopCoins()` displays each row's `change_24h_pct`, provider timestamp and receipt timestamp. There is no separate movers renderer or additional movers request.
3. `app/main.py` returns CoinPaprika Top 100 data and falls back to the first 100 CoinLore directory rows when CoinPaprika fails.
4. The CoinPaprika adapter already normalizes `price_usd`, `change_24h_pct`, `source_timestamp`, `received_at`, `data_status` and `live_verified=false`. Invalid optional numbers and unusable timestamps remain null.
5. CoinLore directory rows expose the same relevant fields, using provider `meta.synced_at` for `source_timestamp`. Therefore the existing API response can support both the primary provider and its explicitly attributed fallback.
6. Current frontend regression tests explicitly assert that Top Gainers/Top Losers UI is absent. Those assertions must be replaced with positive integration assertions when the feature is implemented.

## Safe implementation design

- Reuse the already loaded Top 100 response. Do not add another polling loop or an additional upstream request.
- Clearly label the ranking universe as the current Top 100 market-cap assets; do not imply it covers every listed coin.
- Use the provider-reported 24-hour percentage change without recalculating it from unlike timestamps.
- Exclude known stablecoin tickers, duplicate IDs, ambiguous duplicate symbols, non-finite or missing percentage changes, missing/non-positive prices, missing timestamps, timestamps more than 15 minutes old, and timestamps more than 60 seconds in the future.
- Never substitute service receipt time for a missing provider timestamp. Display provider and source freshness clearly.
- Sort gainers by percentage change descending and losers ascending. Use symbol and provider ID as deterministic tie-breakers. Gainers must be positive; losers must be negative.
- Keep all values labelled as aggregated provider observations, not exchange-verified trades or executable liquidity.
- If either list has fewer than ten eligible rows, show the available rows and an honest empty/partial state rather than filling with invalid assets.
- Preserve provider attribution and the existing CoinLore fallback label.

## Verification required

- Add deterministic helper tests for positive/negative ordering, ties, duplicate IDs, duplicate symbols, stablecoin exclusions, stale/future/missing timestamps, missing or non-positive prices, booleans, NaN/infinity, empty and partial inputs.
- Add API tests for both CoinPaprika and CoinLore fallback responses.
- Add frontend tests for the two panels, loading/error/empty states, source/freshness labels and no additional polling.
- Run exact-head backend, frontend and syntax CI before merge. Do not deploy without explicit authorization.

## Implementation added on this branch

- Added a pure ranking helper and attached its result to the existing Top 100 API response for both CoinPaprika primary and CoinLore fallback data.
- Added separate Top 10 Gainers and Top 10 Losers panels inside Market Leaders. The browser reuses the existing Top 100 response; no new provider request or polling loop was added.
- Each row shows symbol, name, USD price, provider-reported 24h change, provider source timestamp and timestamp age. Provider name/attribution remains visible in the existing source panel and mover status.
- The helper excludes known stablecoin symbols, duplicate IDs, ambiguous symbols, missing/non-positive prices, invalid changes, missing/invalid timestamps, timestamps older than 15 minutes, timestamps more than 60 seconds in the future, and unchanged assets. Gainers are positive and descending; losers are negative and ascending; symbol/ID provide deterministic tie-breaking.
- Added helper tests for duplicates, ambiguous symbols, stablecoins, stale/future/missing timestamps, invalid prices, NaN/infinity, unchanged values and ties, plus API coverage for CoinLore fallback and frontend integration assertions.
- Exact-head automated CI and runtime verification have not yet been confirmed. Do not merge or deploy until CI executes and the full diff is reviewed.
- No paid provider, secret, subscription, automated trading or production deployment was introduced.


## Review and test expansion — 2026-12-25

- Reconfirmed the implementation uses the existing Top 100 API response for both primary CoinPaprika and attributed CoinLore fallback. The frontend does not issue a second market-movers request; no polling was added.
- Added deterministic coverage for empty and partial results, both-side Top 10 truncation and ordering, and the 503 unavailable state when both provider sources fail.
- Added a raw CoinPaprika fixture integration test: raw ticker JSON is normalized by CoinPaprikaAdapter, then ranked by the shared helper; stablecoin and ambiguous duplicate symbols are excluded.
- Exact tested head: 65ecc679b322f7b81319a7d35d651ef4b909c5e3. Actions run 51741039794 failed before exposing any steps (steps=null); job log download returned BlobNotFound. No CI test command ran. This remains an infrastructure/runner-allocation blocker, not a test pass or a source-code test failure.
- Branch is not merged or deployed. Live provider verification and desktop/iPhone browser verification remain outstanding.


## Review PR

- Draft PR #95 opened against main: https://github.com/subediujwal/crypto-live-data-network/pull/95.
- PR head at creation: 32fafc5ca8952b1a6fd00a4672a30a1775d3df65; GitHub reported mergeable=true and 12 changed files. No PR-event workflow run was visible at inspection time.
- The branch is not merged or deployed. The prior exact-head code/test run and retry did not allocate a runner, so all test execution remains unverified.
