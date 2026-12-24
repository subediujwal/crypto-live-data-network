# Architecture

## Current implementation
- FastAPI application exposes versioned JSON APIs and serves a packaged responsive HTML/CSS/JavaScript dashboard.
- Binance Spot adapter provides ticker price and OHLCV klines from the public market-data host.
- Coinbase adapter provides public Advanced Trade OHLCV candles using native product IDs and granularity values.
- Dependency-free analysis functions calculate SMA, EMA, RSI, MACD, Bollinger Bands, ATR and window VWAP.

## Modules
1. API and application layer — FastAPI routes, validation, OpenAPI.
2. Exchange adapters — one adapter per exchange, retaining venue identity and native symbols.
3. Analysis — deterministic functions with explicit input windows and methodology.
4. Frontend — responsive dashboard consuming the same public API contracts.
5. Quality and observability — source status, timestamp semantics, error mapping and freshness limitations.
6. Persistence/collection — intentionally deferred until retention, free-tier constraints and lifecycle are assessed.

## Data separation
- A market observation belongs to a specific venue and venue-native trading pair.
- Never combine exchange prices or volumes into one unlabeled value.
- Receipt time and source event time are distinct.
- Candle bucket timestamps are not latest-trade event timestamps.
- The Binance ticker has no source event timestamp; it is marked unverified.
- Both candle feeds are marked `timestamped_candles` and `live_verified=false`.
- Fallback data must carry its own source and status.
- Unknown values remain unknown.

## API
- `GET /api/v1/health` reports application health, not exchange freshness.
- `GET /api/v1/data-quality` reports configured adapters and limitations.
- `GET /api/v1/prices/{symbol}` fetches a Binance Spot ticker.
- `GET /api/v1/candles/{symbol}` fetches Binance Spot candles.
- `GET /api/v1/candles/coinbase/{product_id}` fetches Coinbase candles.
- `GET /api/v1/analysis/binance/{symbol}` calculates indicators from Binance candles.
- `GET /docs` and `/openapi.json` expose the API contract.

## Operational constraints
No database, persistent collector, WebSocket consumer, worker, private exchange credentials, or automated trading is configured. Render Free service may sleep and has resource quotas. Do not claim uninterrupted collection or durable historical storage.


## Global asset market-cap view
- The dashboard requests the ten highest reported market-cap assets from CoinGecko through `/api/v1/coins/top-market-cap`.
- CoinGecko aggregate values remain separate from exchange adapters and are always marked `live_verified=false`.
- The successful top-ten response is cached in process for 60 seconds; provider failures remain explicit unavailable responses.

## Hourly research collection and publication

A scheduled GitHub Actions workflow (`.github/workflows/hourly-research.yml`) runs at minute 17 of each UTC hour and calls the existing `/api/v1/research/summary/{symbol}` API for BTCUSDT, ETHUSDT, BNBUSDT, XRPUSDT and SOLUSDT. The dependency-free `scripts/publish_hourly_research.py` validates each report and writes a latest snapshot plus a bounded 24-run history under `docs/research/`. The dashboard reads these public JSON files from the repository's raw-content host; it does not poll the research API itself.

This is scheduled batch collection, not a continuously running worker. GitHub scheduled workflows are best-effort and can be delayed or skipped. The Render Free service may sleep, adding cold-start delay. The UI shows actual report time and overdue/stale state rather than promising exact hourly delivery. Failed symbols remain explicit and successful symbols are retained. The candle analysis remains historical and `live_verified=false`; recent trade freshness is a separate field. No exchange credentials, database, paid resources, or order execution are used.

## Publication limitation — private source repository

The source repository is private. The scheduled collector can write JSON reports to the repository, but public visitors cannot fetch those files anonymously from raw.githubusercontent.com. The draft dashboard's static report URL is therefore not usable on the public website yet. Do not merge or deploy until an owner-approved public publication path is selected. No repository visibility or credential changes have been made.
