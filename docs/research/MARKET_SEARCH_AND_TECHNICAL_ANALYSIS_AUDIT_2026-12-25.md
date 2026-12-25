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
- Existing tests cover the Market search UI, CoinLore text search route, numeric provider-ID lookup, pagination validation and separate-tab profile navigation.
- Conclusion: the Global Coin Search inside Market requirement is already implemented. Do not create a duplicate search component or another provider request path.

## Technical Analysis — issues to address

1. `GET /api/v1/analysis/binance/{symbol}` calls `_get_binance_analysis_payload()`, which calls `binance_adapter.get_klines()` without `server_time_ms`.
2. `BinanceSpotAdapter.get_klines()` therefore marks candle completion against local receipt time. The adapter can use Binance server time, and it already has a short-lived server-time cache, but this route does not pass that value.
3. The adapter checks that kline open times are strictly chronological, validates positive OHLC values and non-negative volume, and attaches `is_closed`. It does not currently enforce exact interval continuity on the main branch.
4. `analyze_candles()` correctly removes candles marked `is_closed=False` and requires at least 34 completed candles for the MACD summary.
5. The API returns source, receipt time, data status and cache age, but omits the latest completed candle close time, completion-time reference and an explicit completed-candles-only field from its public response.
6. The frontend `loadAnalysis()` renders indicator values only. It does not show provider source, source/receipt timestamps, cache status/age, or candle-finality semantics. If an indicator value is missing, the catch block displays a generic analysis error rather than field-level unavailable labels.

## Dependency / safe next action

- PR #88 is open, draft and unmerged (head `50f4692e0f0b788f6411a3603abe634d481ab1cb`). Its changed files include `app/analysis/candles.py`, `app/exchanges/binance.py`, `app/cache.py`, the signal builder and continuity tests. It already contains candle-continuity work relevant to this Technical Analysis path.
- Before changing candle validation, compare the exact PR #88 implementation and avoid duplicating or conflicting with it. Once the shared candle-integrity work is verified, update the single-timeframe analysis route to use cached Binance server time for candle finality and expose the latest completed close/finality/cache metadata.
- Update the Technical Analysis UI to show source, symbol, timeframe, completed candle close time, completion reference and cache age. Keep unavailable/partial states explicit.
- Add tests for local-vs-server completion reference, interval gaps, stale candle windows, malformed OHLCV, insufficient completed candles, unavailable upstream data and frontend metadata rendering.
- PR #88 CI is still unverified because recent GitHub Actions jobs have failed before exposing any steps; do not claim the shared changes are tested or merge them prematurely.

## Verification evidence

- Existing backend tests: `test_global_coin_directory_route_uses_keyless_coinlore_search`, `test_global_coin_directory_route_preserves_numeric_provider_id_search`, `test_global_coin_directory_validates_pagination`.
- Existing frontend tests: global Coin Search and separate-tab profile navigation assertions in `tests/frontend_market_data.test.cjs`.
- Existing indicator tests: `tests/test_indicators.py` covers baseline indicator values, minimum candle history, support/resistance, volatility, breakout and exclusion of still-forming candles.
- No runtime tests were executed during this audit. No application code, production configuration, paid resource or deployment was changed.
