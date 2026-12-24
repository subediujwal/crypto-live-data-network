# Crypto Live Data Network

A modular cryptocurrency market-data, analytics, research, and decision-support platform for people and AI research agents.

## Principles

- Accuracy and provenance before speed or presentation.
- Exchange-specific data remains separated and attributable.
- Stale, cached, estimated, fallback, and unavailable data must never be presented as verified live data.
- No automated trading or order execution.
- Free resources only unless the owner explicitly authorizes a cost.
- Features are complete only after tests and operational verification.

## Current status

**Phase 2 — Data infrastructure: Binance Spot ticker and OHLCV candle adapter implemented.** The FastAPI service is deployed on Render Free. The ticker response has no source event timestamp. Kline timestamps identify candle boundaries, not the latest trade event. Accordingly, ticker data is labelled `unverified`, candle data is labelled `timestamped_candles`, and both keep `live_verified=false`. External endpoint access and fresh market-event verification remain to be confirmed. No database or second exchange is connected.

## Local development

Requirements: Python 3.11 or newer.

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -e ".[dev]"
uvicorn app.main:app --reload
```

Open interactive API documentation at `/docs`.

Run tests:

```bash
pytest
```

## API

- `GET /api/v1/health` — application health, separate from feed verification.
- `GET /api/v1/data-quality` — configured sources and known limitations.
- `GET /api/v1/prices/BTCUSDT` — Binance Spot ticker price with provenance.
- `GET /api/v1/candles/BTCUSDT?interval=1m&limit=100` — Binance Spot OHLCV candles; supported intervals follow Binance Spot kline intervals, and limit is 1–500.

## Deployment

- API: https://crypto-live-data-network-api.onrender.com
- Interactive API docs: https://crypto-live-data-network-api.onrender.com/docs

The Render Web Service uses the Free plan. Free-tier availability, sleep behavior, quotas, and operational limits may affect availability; no paid upgrade or add-on is configured.

## Configuration

Copy `.env.example` to `.env` for local configuration. Never commit secrets. Binance public market-data endpoints do not require credentials.

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Data contract](docs/DATA_CONTRACT.md)
- [Development roadmap](docs/ROADMAP.md)
