# Frontend and analysis

The responsive dashboard is served by the FastAPI application at `/`; static assets are mounted at `/static`. It uses browser-native HTML, CSS, and JavaScript and adds no frontend build dependency.

The dashboard fetches API data on demand. It labels ticker responses unverified because the Binance ticker endpoint does not provide an exchange event timestamp. It does not fabricate percentage changes, market capitalization, rankings, or a global market total. BTC and ETH overview cards use Coinbase BTC-USD and ETH-USD recent public trades. They display the provider event timestamp, server receipt timestamp, event age, and explicit LIVE-VERIFIED / STALE / NOT LIVE-VERIFIED / UNAVAILABLE status. A failed request clears the prior price. The freshness threshold is 30 seconds.

The analysis endpoint calculates RSI(14), MACD(12,26,9), EMA(20), Bollinger Bands(20,2), ATR(14), VWAP over the requested candle window, and a simple close-versus-EMA trend label. Indicators are descriptive calculations over returned candles, not forecasts or trade signals. Wilder smoothing is used for RSI and ATR; the exact methodology is returned in the response.

Coinbase candle integration uses venue-native product IDs and Coinbase granularity values. Coinbase candle `start` is a bucket-opening timestamp; the close boundary is calculated from the requested granularity. This is not a latest-trade timestamp, so `live_verified` remains false.

The chart and analysis workspace accepts a venue-native Binance pair symbol (for example, BTCUSDT or ETHUSDT). The user-selected pair is validated by the API adapter before a public request is made. The overview cards show recent BTC and ETH trades from Binance and Coinbase separately; they are not combined into an artificial USD/USDT aggregate.


## Top-ten market-cap table

The dashboard calls `/api/v1/coins/top-market-cap` and displays the ten CoinGecko assets ordered by reported market capitalization, including rank, USD price, market cap and 24-hour change. The table refreshes every 60 seconds while the page is visible. The API applies a 60-second in-process cache to reduce calls against the free Demo API quota. Each row labels the data `AGGREGATED · NOT LIVE-VERIFIED` and shows provider update time separately from service receipt time. Provider failures clear the table and show an unavailable state; stale rankings are not silently retained as current.


## Market-first interface refresh (2026-12-24)

The dashboard uses a clean, light market-terminal visual system inspired by common cryptocurrency market-ranking interfaces. The page opens with the market overview and the 1,000-asset CoinLore directory, followed by the Top 100 table, exchange-native chart, independent exchange snapshots, searchable catalogue, and technical research. Existing DOM IDs and API calls are preserved; this is a presentation and navigation change, not a change to market-data contracts. The chart canvas palette is tuned for the light background. On narrow screens, wide ranking tables remain horizontally scrollable so columns are not silently hidden. All source, venue, timestamp, and not-live-verified disclosures remain visible.
