# Frontend and analysis

## Dashboard
The responsive dashboard is served by FastAPI at `/`; static assets are mounted at `/static`. It uses browser-native HTML, CSS and JavaScript with no frontend build dependency.

The home page links to hourly research, Binance Futures research and the global market directory. Secondary sections include market overview, Top Gainers/Losers, Top 10,000, Top 100, global search, exchange-specific charts, venue comparison, technical analysis and data-quality/API documentation.

## Asset directory and coin research
- The CoinLore Top 10,000 directory displays rank, asset identity, USD price, market cap, 24-hour change and explicit data status. It supports filtering, pagination, progress/partial states and retry.
- Selecting an asset opens its `/asset/{coin_id}?rank={rank}` research profile in a separate browser tab; the directory remains open.
- The profile loads provider sections on demand, including quote, project profile, markets, liquidity, social statistics, daily history, intraday history, sparklines, technicals, performance, forecast and CoinLore MCP research.
- Section availability and timestamps are independent. Partial provider coverage is not presented as a complete profile.
- The profile daily candlestick chart uses CoinLore aggregated USD OHLCV, not exchange-native trade data. It remains not live-verified.

## Top 100 and global search
The Top 100 table uses CoinPaprika aggregated USD market-cap rankings with a labelled CoinLore fallback. The table paginates 100 assets in groups of 20. It displays source attribution, provider timestamps and service receipt time. Aggregated values are not exchange-specific trades or executable liquidity. The CoinPaprika attribution has a dedicated bold, distinct-color style.

Global asset catalogue/search uses CoinLore metadata and batched quote retrieval. If quote data is missing or unavailable, the asset identity remains visible and the price remains unavailable rather than being coerced to zero.

## Exchange chart and analysis workspace
- The pair chart uses venue-native Coinbase USD products for the mapped BTC/ETH overview/chart path; the visible chart title identifies the actual product and quote currency.
- Candle bucket times are not latest-trade timestamps. The chart keeps source and service receipt metadata visible and does not claim that historical candles are live-verified.
- The separate Binance analysis workspace calculates RSI, MACD, EMA, Bollinger Bands, ATR, VWAP, momentum, realized volatility, support/resistance, breakout and market-structure fields from Binance Spot candles.
- The API also exposes independent 1h, 4h and 1d Binance multi-timeframe analysis with partial-failure reporting.
- Binance Futures research is a separate read-only workspace and must not be conflated with Spot data.

## Scheduled research status
The dashboard includes an hourly-research presentation and reads saved JSON report files. The publisher script can create a latest report and bounded 24-run history, but the current GitHub Actions workflow is manual `workflow_dispatch` only. It is not an active hourly schedule. The source repository is private, so anonymous raw-file delivery is not available. Do not describe the research feed as running hourly or publicly available until schedule and publication path are verified.

## Accessibility and limitations
- The main exchange chart and coin-profile chart are canvas-based. A complete accessible OHLCV table alternative and keyboard chart exploration remain pending.
- No analyst signal strip or recurring market scanner is integrated into current `main`; the old open PR #4 is based on a stale branch and requires a fresh port/review.
- No browser-side automated trading or order execution exists.
- Provider errors, stale responses, partial data and unavailable sections must remain visible. Never retain an old price while labelling it current or verified.
