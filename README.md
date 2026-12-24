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

**Phase 1 — Foundation: in progress.** The initial API skeleton and project documentation are being established. No exchange feed, historical database, or production deployment is claimed to be operational yet.

## Local development

Requirements: Python 3.11 or newer.

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -e ".[dev]"
uvicorn app.main:app --reload
```

Open the interactive API documentation at `/docs`.

Run tests:

```bash
pytest
```

## API

- `GET /api/v1/health` — application health.
- `GET /api/v1/data-quality` — current data pipeline readiness; it does not imply that exchange data is connected.

## Configuration

Copy `.env.example` to `.env` for local configuration. Never commit secrets.

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Development roadmap](docs/ROADMAP.md)
- [Data contract](docs/DATA_CONTRACT.md)
