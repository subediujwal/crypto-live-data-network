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

**Phase 2 — Data infrastructure: initial Binance adapter implemented; verification remains limited.** The Binance Spot public ticker endpoint is available through the API. Its response has no source event timestamp, so the service explicitly reports `unverified` and `live_verified=false`. No historical database, second exchange, or production deployment is claimed.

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

## Configuration

Copy `.env.example` to `.env` for local configuration. Never commit secrets. The public Binance market-data endpoint does not require credentials.

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Data contract](docs/DATA_CONTRACT.md)
- [Development roadmap](docs/ROADMAP.md)
