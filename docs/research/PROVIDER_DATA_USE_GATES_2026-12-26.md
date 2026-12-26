# Provider data-use gate integration

Date: 2026-12-26  
Branch: `feat/provider-data-use-gates-main-20261226`  
Stacked draft PR: #247 (base PR #246 branch)

## Enforcement layers

1. **Provider clearance policy:** `app/provider_data_use.py` treats every provider as not cleared unless its provider-specific environment variable is explicitly true.
2. **Outbound transport and adapter entry:** Binance Spot, Binance USD-M Futures, Bybit, Coinbase, Kraken, CoinGecko, CoinPaprika, and CoinLore adapters wrap HTTP transport and check clearance before provider methods, so cached server-time/universe snapshots and other adapter-level cached returns cannot bypass the policy.
3. **Cache protection:** CoinGecko, CoinPaprika, CoinLore, CoinLore MCP, and Futures research cache-return paths check clearance before returning cached results.
4. **API response middleware:** provider-backed API routes are blocked with HTTP 451 before route execution, preventing public API cache hits from exposing data gathered under a disabled clearance state.
5. **Data-quality disclosure:** `/api/v1/data-quality` reports local connectivity switches separately from provider data-use clearance. These are not proof of upstream availability or permission.

## Provider clearance variables

All default to false:

- `BINANCE_SPOT_DATA_USE_CLEARED`
- `BINANCE_USDM_FUTURES_DATA_USE_CLEARED`
- `BYBIT_DATA_USE_CLEARED`
- `COINBASE_DATA_USE_CLEARED`
- `KRAKEN_DATA_USE_CLEARED`
- `COINGECKO_DATA_USE_CLEARED`
- `COINPAPRIKA_DATA_USE_CLEARED`
- `COINLORE_DATA_USE_CLEARED`

Do not enable a flag without written permission covering this hosted, ChatGPT-facing use. Connectivity switches such as `BINANCE_DATA_ACCESS_ENABLED` and `BYBIT_DATA_ACCESS_ENABLED` are independent.

## Route coverage

The middleware protects provider-backed top-market-cap, coin-resolution, coin-research, comparison, research-summary, hourly research, analyst, exchange candle/price, universe-scan, and scanner result/start routes. Scanner authentication remains a separate owner-only control; data-use clearance never grants login or trading permissions.

## Verification

- Backend/frontend and JavaScript checks passed on latest code commit `2fb9fad62e153be7fe9900e8c3c4a1f79b8d69ab` (Actions run 51986629737).
- Futures backtest API integration passed on the same commit (run 51986629727).
- PostgreSQL migrations, outage/concurrency checks, schema constraints, and idempotent rerun passed (run 51986629667).
- Tests include default-deny state, adapter transport guards, cached-data guards (including Binance server-time/universe caches), combined-provider routes, scanner-route denial, and data-quality disclosure.

## Limitations

- This code does not create provider permission. All clearance flags remain false in `.env.example`.
- No Render environment variables, secrets, provider flags, or production settings were changed.
- No live market-data or production deployment verification is claimed.
- PR #240 is superseded; do not merge it separately. This is a port onto the current-main integration branch, stacked on PR #246.
