# Frontend and analysis

The responsive dashboard is served by the FastAPI application at `/`; static assets are mounted at `/static`. It uses browser-native HTML, CSS, and JavaScript and adds no frontend build dependency.

The dashboard fetches API data on demand. It labels ticker responses unverified because the Binance ticker endpoint does not provide an exchange event timestamp. It does not fabricate percentage changes, market capitalization, rankings, or a global market total.

The analysis endpoint calculates RSI(14), MACD(12,26,9), EMA(20), Bollinger Bands(20,2), ATR(14), VWAP over the requested candle window, and a simple close-versus-EMA trend label. Indicators are descriptive calculations over returned candles, not forecasts or trade signals. Wilder smoothing is used for RSI and ATR; the exact methodology is returned in the response.

Coinbase candle integration uses venue-native product IDs and Coinbase granularity values. Coinbase candle `start` is a bucket-opening timestamp; the close boundary is calculated from the requested granularity. This is not a latest-trade timestamp, so `live_verified` remains false.

The chart accepts a Binance Spot pair symbol (for example, BTCUSDT or ETHUSDT) and offers a venue selector for Binance Spot or Coinbase. Coinbase candles use the venue-native USD product (for example, a BTCUSDT chart selection is mapped to BTC-USD); the chart title and source note show the actual Coinbase product and explicitly warn that USD and USDT quote markets are not identical. The dashboard defaults to Coinbase for the chart because Coinbase candle responses have been observed working while Binance market routes were failing in the production investigation; Binance remains selectable as a separate venue. BTC and ETH overview cards use Coinbase BTC-USD and ETH-USD recent public trades. They show exchange source_timestamp, service received_at, event age, and LIVE-VERIFIED / STALE / NOT LIVE-VERIFIED / UNAVAILABLE state; the backend verifies the event timestamp against a 30-second maximum age. A failed request clears the prior displayed price. The analysis workspace remains Binance Spot-based and is separately labelled; do not infer Coinbase chart provenance for Binance analysis. The two venues are never combined into an artificial USD/USDT aggregate.



## Candle finality in technical analysis
Binance candle adapters expose `is_closed` based on the exchange candle close boundary compared with service receipt time. When this field is present, all indicator calculations exclude candles where `is_closed` is not explicitly true. The analysis sample size and latest close therefore refer only to completed candles. If fewer than 30 completed candles remain, analysis returns a validation error rather than calculating on an unfinished candle. Sources that do not provide a finality flag must document their own finality semantics and must not silently be treated as Binance-finalized candles.


## Candlestick chart interactions
The dashboard draws exchange OHLC candles and volume bars from either Binance Spot or Coinbase USD candles. Hovering the chart shows the selected candle's timestamp, OHLC and volume with a crosshair overlay. Mouse-wheel zoom adjusts the requested candle window between 20 and 500 candles for Binance and up to Coinbase's 349-bucket request window, and debounces requests to avoid bursts. Chart data remains historical OHLCV and is not labelled as latest-trade verified. Drag-to-pan and explicit Older/Latest navigation use venue-specific end-time queries. The chart can move backward through available history and return to the latest window. Chart requests carry a monotonically increasing request ID so slower responses from an earlier navigation action cannot overwrite the currently selected window. An explicit date/time picker and start-time selection are not implemented yet.


## Global coin directory
The dashboard provides a paginated search over the CoinGecko active-asset catalogue, matching name, symbol or provider ID. Each page shows provider-supplied logo (with a text fallback), aggregated USD price, 24-hour percentage change, market capitalization, 24-hour volume, asset ID and data status. Aggregated market data is never described as a venue-specific latest trade or live-verified exchange price. Null price/change/cap/volume values render as unavailable rather than zero.


## Global market overview
The overview calls the versioned `/api/v1/market/global` endpoint and displays aggregated market capitalization, 24-hour volume, BTC dominance, ETH dominance and the optional fear-and-greed snapshot. The UI includes the provider event timestamp and process-cache age, and labels the data aggregated and not live-verified. A failed or unconfigured provider leaves the cards unavailable instead of filling them with zero.


## Market rankings
The dashboard displays 24-hour gainers, losers and volume leaders derived from the top 100 assets by CoinGecko market-cap order. The coverage label is visible next to the panel, the endpoint cache age is shown, and rankings refresh periodically. This is a limited-universe market-mover view, not an all-market ranking or an exchange-specific signal.

Analysis requests also carry a request ID. If users change symbol/timeframe or request a newer analysis before an earlier response returns, the earlier response is discarded and cannot overwrite the current indicator view. The panel labels the requested interval and completed-candle count.


## Expanded technical indicators
The indicator panel includes EMA 9/20/50/200, SMA 20/50/200, RSI 14, MACD and signal/histogram, Bollinger Bands, ATR 14, VWAP, 5/20-candle momentum, per-candle realized volatility, local-pivot support/resistance, breakout/market structure and a 20-candle average-volume ratio. The analysis UI requests 250 candles by default; 200-period averages remain unavailable (null) if the completed-candle sample is shorter than 200.


## AI analyst workspace
The dashboard exposes a dedicated analyst workspace backed by `GET /api/v1/analyst/{symbol}`. It displays the five timeframe trends, current verified trade reference, data-quality status, Binance/Coinbase verified trade observations and unverified Bybit/Kraken ticker snapshots, plus conditional bullish/bearish reference scenarios, invalidation, targets, risk/reward and evidence-score components. A JSON link is available for ChatGPT and Claude. This is deterministic analysis, not a paid LLM integration or an execution signal.


## Signal archive workspace
The dashboard shows archived four-hour research records, expiry, confidence, outcome and aggregate performance. It labels whether the source is the durable private GitHub archive or the ephemeral local fallback. The workflow scans five high-volume Binance USDT pairs per run; it is guarded by the `SIGNALS_SCHEDULE_ENABLED` repository variable and does not execute automatically until explicitly enabled. The archive reader requires a read-only GitHub token in Render.


## Futures analytics workspace
The dashboard exposes Binance USDⓈ-M mark/index price, last funding rate and next funding time, current open interest, funding history, hourly OI history and perpetual basis. Every component retains its own status and timestamp. The workspace explicitly notes that long/short ratios and complete liquidation history are not provided.


## Volatility and breakout workspaces
The dashboard provides on-demand cross-sectional volatility and breakout scans. It shows relative ATR regimes, per-candle realized volatility, breakout state, level, distance, volume ratio and RSI. Results are based on completed Binance Spot candles and show partial provider failures rather than hiding them.


## Stablecoin market monitor
An on-demand table shows Binance Spot stablecoin/USDT pair price deviations, 24-hour change and volume, status thresholds and source freshness. It is explicitly described as relative-to-USDT exchange data, not global supply or a USD oracle.


## Primary coin workflow and screen order
The primary user flow begins with a coin-name/ticker search immediately below the header. Selecting a result updates the selected asset label, exchange pair, candlestick chart, technical-indicator workspace and AI analyst. The chart and analysis are the first major workspace; market overview, rankings, scanners, futures, signal history and the full directory follow below. The chart panel reserves a stable visible area on desktop and mobile and shows explicit loading or error status if candles are unavailable.

## Primary coin analysis layout
The primary dashboard order is global coin search, compact selected-coin research snapshot, selected coin identity and OHLCV chart, then detailed technical analysis and AI analyst workspaces. The compact snapshot is populated from the same /api/v1/analyst/{symbol} contract used by the detailed analyst; it displays a BUY RESEARCH or SELL RESEARCH label only when the report has research_status=conditional_scenarios and a corresponding directional bias. Otherwise it displays HOLD / NO QUALIFIED SIGNAL. It exposes confidence as a rule-based evidence score (not a probability), data-quality status, timeframe coverage, generation time, and verified recent-trade venue availability. Failed requests render an explicit unavailable/degraded state. The summary does not create a separate scoring method or bypass analyst data-quality gates.

## Browser request and freshness safeguards
- The shared dashboard fetch helper aborts any request that exceeds 15 seconds and reports a timeout rather than leaving a panel indefinitely loading.
- Selecting another chart symbol, venue or timeframe aborts the superseded chart request. A request-ID guard remains in place so an older response cannot overwrite the current selection.
- Before drawing, the chart checks that the API response venue, native product/pair and timeframe match the selected controls; candle OHLCV values and timestamps must be valid and chronological, and a valid service receipt timestamp must be present.
- Coinbase recent-trade event age is recalculated in the browser once per second from `source_timestamp` and `freshness.max_age_ms`. A card changes to STALE when the event-time limit is exceeded even if the next network poll has not completed. `received_at` remains a separate service-receipt timestamp.
- Returning to a visible browser tab triggers an immediate price, latest-chart, global-market and rankings refresh. The normal price/latest-chart polling remains 30 seconds; global overview/rankings remain 60 seconds. Historical chart windows do not auto-refresh.
- These client safeguards do not prove that a production deployment is serving the branch or that exchange event timestamps are advancing; verify live responses and the rendered production browser separately.