# Coin detail drawer

The global asset directory, Top 100 list, and homepage market leaders open a right-side coin detail drawer. The drawer uses a numeric CoinLore asset ID in its URL hash (`#coin/{asset_id}`) so ticker collisions cannot silently select the wrong asset.

**Identity handling:** CoinLore directory rows already carry numeric IDs and open directly. CoinPaprika Top 100 and homepage market-leader rows may carry provider-specific IDs instead. For those rows, the browser searches `GET /api/v1/coins?search={symbol}&page=1&limit=100`, then requires an exact symbol match and, when a name is available, an exact case-insensitive name match as well. It never falls back to ticker-only matching when the name differs. A single numeric CoinLore ID must remain; ambiguous or missing matches are rejected rather than guessed. CoinLore text search returns at most 20 results. Escape, close, backdrop, and browser history close the drawer; keyboard activation is supported.

The drawer reuses `GET /api/v1/coin-research/{coin_id}`; it does not add duplicate symbol-lookup or candle endpoints. It renders available CoinLore quote metrics, daily OHLCV history, provider technicals, markets, liquidity, profile, performance, forecast and supplementary research. Each available section retains its source/receipt timestamps and cache metadata. Null or unavailable values remain visibly unavailable. The chart is aggregated daily history and does not imply exchange-live verification.

A Binance Spot signal is requested only for the five explicitly mapped USDT pairs already used by the hourly research workflow (BTC, ETH, BNB, XRP and SOL). Other assets do not get a guessed venue pair or fabricated signal. A conditional BUY/SELL label is permitted only when the signal response explicitly reports `research_status: "conditional_scenario"`, contains a matching directional scenario, marks the current market as live-verified, and keeps execution disabled. Otherwise the drawer displays HOLD or WATCHLIST. The drawer is research-only and cannot place orders.

The existing CoinLore research endpoint may return partial/unavailable sections and is provider-paced. Do not interpret a successful HTTP response, a populated chart, a provider technical snapshot, or an evidence score as proof of a live trade or a profitable setup. CoinLore aggregation and Binance Spot conditional research retain separate provenance. The drawer is a client-side detail view, not a new backend data source.


## Identity safety regression guard

For rows with a provider-supplied name, the resolver requires an exact case-insensitive name match AND exact ticker match before opening a numeric CoinLore profile. It must not fall back to a ticker-only match if the name differs. If the provider row has no name, only a unique exact ticker match is accepted. Multiple matches, no matches, invalid IDs and provider failures remain explicit unavailable states. Regression tests cover exact name selection, mismatched name rejection, ambiguous ticker rejection and unique ticker matching only when the name is absent.
