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
