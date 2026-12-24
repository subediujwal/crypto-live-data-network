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
The FastAPI service provides a responsive dashboard, a searchable CoinGecko-backed asset directory and global market overview, Binance Spot OHLCV and recent trades, Coinbase OHLCV and recent trades, Bybit/Kraken ticker snapshots, and public Binance USDⓈ-M Futures mark/index, funding, open-interest and basis data. Binance and Coinbase recent-trade endpoints apply event-time freshness checks; ticker snapshots and OHLCV candle windows remain explicitly unverified as latest-trade observations. The five-timeframe analyst API preserves venue identity and withholds scenarios when its data-quality gates fail.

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
- `GET /api/v1/coins?search=btc&page=1&limit=50` — searchable and paginated global asset catalogue with aggregated price, 24h change, market cap, volume and logo metadata.
- `GET /api/v1/market/global` — cached CoinGecko global market capitalization, 24h volume, BTC/ETH dominance and sentiment snapshot.
- `GET /api/v1/market/rankings` — top-100-by-market-cap volume leaders and 24h gainers/losers derived from CoinGecko market rows.
- `GET /api/v1/data-quality` — configured venues and limitations.
- `GET /api/v1/prices/BTCUSDT` — Binance price ticker (unverified; source event timestamp absent).
- `GET /api/v1/stats/24h/binance/BTCUSDT` — rolling 24-hour price movement, base/quote volume and trade count (not event-time verified).
- `GET /api/v1/last-trade/binance/BTCUSDT` — latest public Binance trade with event-time freshness check.
- `GET /api/v1/last-trade/coinbase/BTC-USD` — latest public Coinbase trade with event-time freshness check.

Recent-trade endpoints mark an observation verified only when the exchange event timestamp is no more than 30 seconds old (and no more than five seconds in the future). The threshold is configurable per request up to 300 seconds.
- `GET /api/v1/candles/BTCUSDT?interval=1h&limit=100` — Binance Spot OHLCV.
- `GET /api/v1/candles/coinbase/BTC-USD?granularity=ONE_HOUR` — Coinbase candles; optional Unix-second `start` and `end`.
- The chart includes a Binance Spot/Coinbase venue selector. Coinbase chart selections map the base asset to the actual Coinbase USD product (for example BTCUSDT → BTC-USD); the UI discloses the quote difference.
- `GET /api/v1/analysis/binance/BTCUSDT?interval=1h&limit=100` — RSI, MACD, EMA, Bollinger Bands, ATR, VWAP, momentum, realized volatility, pivot support/resistance, breakout and market-structure labels.
- `GET /api/v1/research/summary/BTCUSDT?interval=1h&limit=100` — versioned AI-friendly snapshot with latest trade, candle window, analysis, provenance, and explicit quality status.
- `GET /api/v1/analysis/multi-timeframe/BTCUSDT?limit=100` — separate 15m, 1h, 4h, 6h and 1d analysis windows with per-timeframe provenance and partial-failure states.
- `GET /docs` and `GET /openapi.json` — interactive and machine-readable API contracts.

## Deployment
- API/dashboard: https://crypto-live-data-network-api.onrender.com
- Render dashboard: https://dashboard.render.com/web/srv-dcme15bl550s738dak50
- GitHub: https://github.com/subediujwal/crypto-live-data-network

The existing Render Web Service is on the Free plan. Free-tier sleep behavior, quotas, and availability limitations apply. No managed database, paid add-on, or paid plan is required by the current design. The local SQLite signal fallback is ephemeral. Durable signal history uses a separate private GitHub branch and requires a read-only `GITHUB_ARCHIVE_TOKEN` on Render.

## Data limitations
- Binance ticker response contains no source event timestamp.
- Binance and Coinbase candle timestamps identify candle buckets, not latest trades.
- The dashboard does not invent market capitalization, global market totals, gainers/losers, or unsupported statistics.
- The Coinbase candle endpoint is limited to 350 buckets per request.
- General historical market-data persistence, continuous market-data collection, WebSocket streaming and order books are not implemented. Bybit and Kraken currently provide ticker snapshots only; Binance is the chart OHLCV source and Coinbase provides a separate candle endpoint.
- The coin directory and gainers/losers/volume panels are based on CoinGecko aggregated data; rankings are derived from a top-100-by-market-cap universe, not every listed asset.
- The four-hour signal workflow is implemented but not operational until it is merged to the default branch, the schedule variable is enabled after billing review, and the Render read-only archive token is configured. The private archive branch has not yet been verified as operational.
- Binance USDⓈ-M Futures metrics are separate from Spot data. Mark/index price and current open interest have event-time freshness checks; historical funding/OI/basis records are not live-verified. Public comprehensive liquidation history and top-trader long/short ratios are not provided.
- Technical analysis is descriptive and does not generate trading instructions.

See [Architecture](docs/ARCHITECTURE.md), [Data contract](docs/DATA_CONTRACT.md), [Frontend and analysis](docs/FRONTEND_AND_ANALYSIS.md), and [Roadmap](docs/ROADMAP.md).

Technical-analysis endpoints request 250 candles by default so 200-period moving averages can be calculated from completed observations. Results include EMA 9/20/50/200, SMA 20/50/200 (200-period fields remain null when history is insufficient), RSI, MACD, Bollinger Bands, ATR, VWAP, momentum, support/resistance, and a 20-candle volume ratio.

- `GET /api/v1/analyst/{symbol}` — deterministic, source-aware five-timeframe research snapshot for ChatGPT/Claude consumers. See [AI API documentation](docs/AI_API.md).


## Four-hour research signals
- `GET /api/v1/signals/health` — archive configuration and persistence status.
- `GET /api/v1/signals/history?days=30&limit=50` — recent versioned research records.
- `GET /api/v1/signals/performance` — target/stop outcome counts, win rate and average R.
- `GET /api/v1/signals/runs?days=30&limit=30` — scheduled scan runs.

The scheduled workflow is `.github/workflows/four-hour-signals.yml`. It is configured to scan the five highest-volume eligible Binance Spot USDT pairs nominally every four hours, creates bullish/bearish/neutral/no-opportunity research records, evaluates pending records using completed 4h candles, and commits durable JSON records to a private `signals/archive` branch. Scheduled execution is deliberately disabled by default; after review/merge, set the repository variable `SIGNALS_SCHEDULE_ENABLED=true` to enable it. A manual `workflow_dispatch` is available.

To display the durable private archive in the Render API, create a fine-grained GitHub token with read-only Contents permission for this repository and add it to Render as `GITHUB_ARCHIVE_TOKEN`. Optional overrides: `GITHUB_ARCHIVE_REPOSITORY` and `GITHUB_ARCHIVE_BRANCH`. Without this token, the API reports an ephemeral local fallback and warns that it may be lost on restart. No paid database or persistent disk is required by the GitHub-branch archive design.


### GitHub Actions usage guard
The four-hour workflow is disabled by default and only runs on schedule after the repository variable `SIGNALS_SCHEDULE_ENABLED=true` is explicitly set. With six runs per day and a five-minute job timeout, its theoretical upper bound is 900 Linux runner-minutes per 30-day month. GitHub Free includes $12 of monthly compute usage; standard Linux runners are metered at $0.006/minute, and additional usage may be billed if a payment method is present. Other workflows share the same allowance. Do not enable the schedule until the account's remaining included usage and billing controls have been checked. See [GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions).


## Futures market data
- `GET /api/v1/futures/{symbol}` — Binance USDⓈ-M mark/index price, funding history, current/historical open interest and perpetual basis. See [Futures API documentation](docs/FUTURES_API.md).
- Public market-data endpoints only; no exchange key is required.
- Long/short account ratios and comprehensive liquidation history are deliberately excluded because of API-key requirements and unavailable/discontinued public REST coverage.


## Market scanners
- `GET /api/v1/scanners/volatility?timeframe=1h&limit=10` — cross-sectional ATR and realized-volatility ranking.
- `GET /api/v1/scanners/breakouts?timeframe=4h&limit=10` — completed-candle range-break and confirmation scan.
- Supported timeframes: 1h, 4h, 1d. See [scanner methodology](docs/SCANNERS.md).
- DEX/DeFi integrations are not enabled until redistribution rights are confirmed; see [provider licensing review](docs/PROVIDER_LICENSE_REVIEW.md).


## Stablecoin market monitor
- `GET /api/v1/stablecoins/monitor` — Binance Spot stablecoin/USDT pair prices, 24h changes/volumes and deviation from 1 USDT.
- This is exchange-local relative pricing only. It is not global stablecoin supply, market capitalization or a direct USD oracle.
