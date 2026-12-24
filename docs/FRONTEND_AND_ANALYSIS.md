# Frontend and analysis

The responsive dashboard is served by the FastAPI application at `/`; static assets are mounted at `/static`. It uses browser-native HTML, CSS, and JavaScript and adds no frontend build dependency.

The dashboard fetches API data on demand. It labels ticker responses unverified because the Binance ticker endpoint does not provide an exchange event timestamp. It does not fabricate percentage changes, market capitalization, rankings, or a global market total. BTC and ETH overview cards use Coinbase BTC-USD and ETH-USD recent public trades. They display the provider event timestamp, server receipt timestamp, event age, and explicit LIVE-VERIFIED / STALE / NOT LIVE-VERIFIED / UNAVAILABLE status. A failed request clears the prior price. The freshness threshold is 30 seconds.

The analysis endpoint calculates RSI(14), MACD(12,26,9), EMA(20), Bollinger Bands(20,2), ATR(14), VWAP over the requested candle window, and a simple close-versus-EMA trend label. Indicators are descriptive calculations over returned candles, not forecasts or trade signals. Wilder smoothing is used for RSI and ATR; the exact methodology is returned in the response.

Coinbase candle integration uses venue-native product IDs and Coinbase granularity values. Coinbase candle `start` is a bucket-opening timestamp; the close boundary is calculated from the requested granularity. This is not a latest-trade timestamp, so `live_verified` remains false.

The chart and analysis workspace accepts a venue-native Binance pair symbol (for example, BTCUSDT or ETHUSDT). The user-selected pair is validated by the API adapter before a public request is made. The overview cards show recent BTC and ETH trades from Binance and Coinbase separately; they are not combined into an artificial USD/USDT aggregate.
