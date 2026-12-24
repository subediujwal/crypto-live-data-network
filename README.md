# Crypto Live Data Network

A source-aware cryptocurrency market-data, analytics, research, and decision-support platform for people and AI research agents.

## Principles
- Accuracy and provenance before speed or presentation.
- Exchange-specific data remains separated and attributable.
- Stale, cached, estimated, fallback, and unavailable data are never presented as verified live.
- No automated trading or order execution.
- Free resources only unless the owner explicitly authorizes a cost.
- Features are complete only after tests and operational verification.

## Current implementation
The FastAPI service provides a responsive dashboard, a CoinPaprika-ranked top-100 table, a CoinMarketCap-ranked top-1,000 market-cap directory, searchable global asset catalogue, Binance Spot ticker and OHLCV candles, Coinbase public OHLCV candles, and deterministic technical analysis. Both venues remain independent. Ticker/candle timestamps are interpreted according to the source contract; the API deliberately keeps `live_verified=false` because the implemented endpoints do not establish latest-trade freshness.

## Run locally
Requirements: Python 3.11+.
```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload
```
Dashboard: http://127.0.0.1:8000/  
API docs: http://127.0.0.1:8000/docs  
Tests: `pytest -q`

## API
- `GET /` — responsive research dashboard.
- `GET /coin/BTCUSDT` — shareable Binance pair detail page with chart and analysis workspace.
- `GET /api/v1/health` — process health, separate from feed verification.
- `GET /api/v1/data-quality` — configured venues and limitations.
- `GET /api/v1/coins/top-market-cap-1000` — exactly 1,000 CoinMarketCap-ranked assets, 50 per page in the dashboard, with USD price, market cap, 24h change and separate provider/receipt timestamps. Requires server-side `CMC_PRO_API_KEY`; successful payload cached 20 minutes.
- `GET /api/v1/coins/top-market-cap` — top 100 assets ordered by CoinPaprika-reported USD market capitalization, including USD price, market cap, 24h change, provider timestamp and service receipt time. Aggregated and not exchange-specific/live-verified.
- `GET /api/v1/prices/BTCUSDT` — Binance price ticker (unverified; source event timestamp absent).
- `GET /api/v1/stats/24h/binance/BTCUSDT` — rolling 24-hour price movement, base/quote volume and trade count (not event-time verified).
- `GET /api/v1/last-trade/binance/BTCUSDT` — latest public Binance trade with event-time freshness check.
- `GET /api/v1/last-trade/coinbase/BTC-USD` — latest public Coinbase trade with event-time freshness check.

Recent-trade endpoints mark an observation verified only when the exchange event timestamp is no more than 30 seconds old (and no more than five seconds in the future). The threshold is configurable per request up to 300 seconds.
- `GET /api/v1/candles/BTCUSDT?interval=1h&limit=100` — Binance Spot OHLCV.
- `GET /api/v1/candles/coinbase/BTC-USD?granularity=ONE_HOUR` — Coinbase candles; optional Unix-second `start` and `end`.
- `GET /api/v1/analysis/binance/BTCUSDT?interval=1h&limit=100` — RSI, MACD, EMA, Bollinger Bands, ATR, VWAP, momentum, realized volatility, pivot support/resistance, breakout and market-structure labels.
- `GET /assistant/market/BTCUSDT?interval=15m&limit=100` — uncached, browser-readable HTML rendering of the same AI research snapshot, for clients that cannot expose JSON responses.
- `GET /api/v1/research/summary/BTCUSDT?interval=1h&limit=100` — versioned AI-friendly snapshot with latest trade, candle window, analysis, provenance, and explicit quality status.
- `GET /api/v1/analysis/multi-timeframe/BTCUSDT?limit=100` — separate 1h, 4h and 1d analysis windows with per-timeframe provenance and partial-failure states.
- `GET /docs` and `GET /openapi.json` — interactive and machine-readable API contracts.

## Deployment
- API/dashboard: https://crypto-live-data-network-api.onrender.com
- Render dashboard: https://dashboard.render.com/web/srv-dcme15bl550s738dak50
- GitHub: https://github.com/subediujwal/crypto-live-data-network

The existing Render Web Service is on the Free plan. Free-tier sleep behavior, quotas, and availability limitations apply. No database, paid add-on, or paid plan is configured. `CMC_PRO_API_KEY` is an optional server-side provider credential and must be added by the owner if the Top 1,000 feature is to return data. CoinGecko market-data endpoints require the free Demo API key in `COINGECKO_DEMO_API_KEY`.

## Data limitations
- Binance ticker response contains no source event timestamp.
- Binance and Coinbase candle timestamps identify candle buckets, not latest trades.
- Top-100 market-cap rankings use CoinPaprika aggregated USD ticker observations, not exchange-specific prices or executable liquidity. The free public endpoint needs no key, returns up to 2,000 assets, allows 20,000 requests/month per IP, and updates on average about every five minutes. The adapter caches for five minutes and the dashboard polls at the same cadence. The dashboard paginates the 100 ranked assets in groups of 20. Free API terms are personal-use only and require visible CoinPaprika attribution.
- Top-1,000 rankings use CoinMarketCap `/v3/cryptocurrency/listings/latest`, USD and market-cap descending. The Basic plan currently lists 15,000 monthly credits; 1,000 rows cost 4 credits/request. A 20-minute refresh uses approximately 8,640 credits per 30-day month if every refresh reaches the provider. Keep the key server-side in `CMC_PRO_API_KEY`; accept and comply with CMC's current one-product commercial terms. Those terms restrict end users to personal, non-commercial use, require attribution, allow temporary storage only to serve the product, and prohibit standalone data distribution. No live-verified exchange trade is implied.
- The dashboard does not invent global market totals, gainers/losers, or unsupported statistics.
- The Coinbase candle endpoint is limited to 350 buckets per request.
- Historical persistence, continuous collection, WebSocket streaming, order books, and additional exchanges are not yet implemented.
- Technical analysis is descriptive and does not generate trading instructions.

See [Architecture](docs/ARCHITECTURE.md), [Data contract](docs/DATA_CONTRACT.md), [Frontend and analysis](docs/FRONTEND_AND_ANALYSIS.md), and [Roadmap](docs/ROADMAP.md).
