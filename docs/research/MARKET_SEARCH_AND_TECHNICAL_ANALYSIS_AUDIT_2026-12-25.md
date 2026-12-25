# Global Coin Search and Technical Analysis — Audit

**Date:** 2026-12-25  
**Repository:** subediujwal/crypto-live-data-network  
**Branch:** main  
**Status:** Global Coin Search verified in source and tests; Technical Analysis gaps identified. No application code changed.

## Global Coin Search — already integrated in Market

- The Market section is `section#markets` in `app/web/index.html`; it contains the `coin-search` input, Search button, pagination, result count, source status and `global-coin-rows` table.
- `app/web/app.js` sends `search`, `page` and `limit` to `GET /api/v1/coins`, supports Enter and button submission, and renders loading, empty, error and pagination states.
- `app/exchanges/coinlore.py` uses CoinLore `/search/` for text queries and `/price/` for numeric provider IDs. The search contract supports names, symbols, slugs and token contract addresses; results preserve provider ID, name, symbol, price, timestamps and attribution.
- The result table includes both symbol and provider ID to distinguish ambiguous ticker matches. Click and keyboard activation open the matching research profile in a separate tab.
- Existing backend tests cover CoinLore text search, exact numeric provider-ID lookup, unknown/mismatched IDs, ambiguous ticker preservation and pagination. New frontend tests cover the home leader resolver's exact name+symbol matching and fail-closed handling of duplicate exact matches.
- A source audit found one identity risk in the homepage Top 100 list: CoinPaprika's non-numeric provider ID was being resolved against CoinLore by ticker alone and the first ranked match was selected. Fixed on the active draft branch: the row now carries exact name and symbol; CoinLore resolution requires one exact name+symbol match and a numeric CoinLore ID. Ambiguous or absent matches no longer navigate to an arbitrary profile. Search suggestions now show the exact CoinLore ID.
- Conclusion: Global Coin Search remains in the existing Market section; no duplicate search component or provider request path was added. Code fix and tests are committed but not executed by the full test suite.

## Technical Analysis — implementation update (2026-12-25)

- Implemented on clean current-main branch `fix/technical-analysis-server-time`, draft [PR #115](https://github.com/subediujwal/crypto-live-data-network/pull/115), exact head `663f5fb54aea24ce8dee3ef43c4531a452814532`. This avoids merging or copying the divergent PR #88 branch.
- Added `app/analysis/candles.py` integrity gates: timezone-aware timestamps, exact fixed-interval alignment and continuity, no missing/duplicate/out-of-order candles, Binance inclusive close-time convention, finite positive OHLC, finite non-negative volume and exact integer epoch-millisecond conversion.
- The single-timeframe route now validates the symbol and fixed interval, obtains Binance server time before requesting/serving candles, passes it to the adapter on cache miss and recomputes `is_closed` from `close_time < server_time_ms` on every response including cache hits. It fails closed when server time is unavailable/restricted, candles are stale or malformed, fewer than 34 completed candles exist, or receipt age exceeds 30 seconds. Latest completed close age is bounded by one interval plus 15 seconds.
- Weekly and calendar-month intervals are intentionally excluded from this route until their non-fixed alignment rules are handled. The UI currently exposes 1m, 5m, 15m, 1h, 4h and 1d.
- API response now includes latest completed candle close/source timestamp semantics, exchange-clock reference/timestamp, completed-only flag, continuity status, input/completed/requested counts, source/receipt freshness ages and limits, partial-window state, cache status/age, and `live_verified=false`.
- Frontend now has dedicated symbol/timeframe controls and displays source, latest completed close, exchange finality reference, source/receipt age and cache status. Indicator fields render as unavailable when null; loading, fresh/partial, stale, restricted, rate-limited and unavailable states are distinct.
- Regression coverage added for continuity, inclusive close boundaries, alignment, OHLC bounds, invalid values, cache revalidation, upstream 451, gaps, stale source/receipt, partial and insufficient history, unsupported monthly intervals, independently calculated EMA-20 fixture, and frontend provenance/error states.
- Isolated validation performed locally: 16 Python candle-integrity tests passed; isolated Node checks for null-safe indicators, metadata and error-state classification passed. These are targeted checks, not the full repository suites.
- Full Python/API/frontend suites and `node --check` remain unexecuted. PR #115 exact-head run `51799527994` / job `160139243497` failed before runner allocation (`steps=null`, `logs_url=null`); no CI test step ran. Issue #112 was updated with this evidence.
- Live read-only Binance verification, desktop/iPhone browser checks and final independent review remain pending. The separate private multi-timeframe analyst path still needs its own server-time-finality review. No merge, deployment, paid resource or trading action was performed.

## Remaining Technical Analysis release gates

1. Restore an authorized Actions runner or approved free local test path; execute full backend/API/frontend tests on exact PR #115 head and capture logs.
2. Perform a permitted read-only Binance Spot server-time/kline check and confirm returned source timestamps, inclusive close boundaries and freshness metadata against raw provider responses.
3. Manually verify the Technical Analysis controls, loading/error states and metadata in desktop and iPhone Safari.
4. Independently review the diff and data contract; do not merge/deploy until the user separately approves release.
