# Coin detail drawer

The global asset directory, Top 100 list, and homepage market leaders open a right-side coin detail drawer using the numeric CoinLore asset ID. The URL hash is `#coin/{asset_id}`, so identity is unambiguous even when tickers collide. Escape, the close control, backdrop, and browser history close the drawer; keyboard focus is trapped while it is open.

The drawer reuses `GET /api/v1/coin-research/{coin_id}`; it does not add duplicate symbol-lookup or candle endpoints. It renders CoinLore quote metrics, the existing daily OHLCV history section, provider technicals, markets, liquidity, profile, performance, forecast and supplementary research with each section's source/receipt timestamps and availability. Null values remain unavailable. The chart is aggregated daily history and does not imply exchange-live verification.

A conditional Binance Spot signal is requested only for the five explicitly mapped USDT pairs already used by the hourly research workflow (BTC, ETH, BNB, XRP and SOL). Other assets do not get a guessed venue pair or fabricated signal. When a signal is present, `signal_eligible !== true` is rendered as WATCHLIST and the exact `research_status` is shown. HOLD is never promoted to BUY/SELL. This drawer is research-only and cannot place orders.

The existing CoinLore research endpoint may return partial/unavailable sections and is provider-paced. Do not interpret a successful HTTP response, a populated chart, a provider technical snapshot, or an evidence score as proof of a live trade or a profitable setup. CoinLore aggregation and Binance Spot conditional research retain separate provenance. The drawer is a client-side detail view, not a new backend data source.
