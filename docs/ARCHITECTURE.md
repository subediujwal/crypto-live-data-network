# Architecture

## Current implementation

The API foundation now includes a Binance Spot public REST adapter and a single-symbol price endpoint. The adapter uses Binance's market-data-only host and requires no API key. It does not access account data or trading endpoints.

## Target modules

1. **API and application layer** — versioned HTTP endpoints, validation, response schemas.
2. **Exchange adapters** — one adapter per exchange/API, preserving venue identity.
3. **Collection and scheduling** — polling or streaming lifecycle, bounded concurrency, retries and rate-limit handling.
4. **Normalization** — canonical internal representation without erasing original venue, symbol, or source fields.
5. **Quality controls** — timestamps, freshness, duplicates, gaps, outliers, source health and degraded states.
6. **Persistence** — optional PostgreSQL repository with explicit retention and storage controls.
7. **Analysis** — deterministic indicators over validated inputs, with timeframe and calculation metadata.
8. **Frontend** — responsive research dashboard consuming documented API contracts.
9. **Observability and security** — structured logs, health checks, configuration validation and secret isolation.

## Data separation rules

- A market observation belongs to a specific exchange and trading pair.
- Never merge exchange prices or volumes into one unlabeled value.
- Any aggregate must identify its methodology, contributing venues, observation window, and exclusions.
- Source event time and local receipt time are distinct fields.
- The Binance ticker/price endpoint has no source event timestamp. Its response is therefore marked `unverified`, with `live_verified=false`.
- A fallback source changes provenance and status; it must never silently masquerade as the primary source.
- Unknown or missing values remain unknown; they are not filled with invented values.

## Current API behavior

- `GET /api/v1/health` reports process health separately from market-data verification.
- `GET /api/v1/data-quality` reports the configured Binance adapter and its timestamp limitation.
- `GET /api/v1/prices/{symbol}` fetches one Binance Spot ticker price, e.g. `BTCUSDT`.
- Upstream rate-limit responses are surfaced as unavailable/degraded responses with retry metadata; the adapter does not retry aggressively.

## Technology decisions

- Backend: Python 3.11+ and FastAPI.
- API contract: JSON with explicit source, status, and timestamp metadata.
- Database: deferred until data volume, retention, and free-tier constraints are evaluated.
- Frontend: deferred until backend contracts and verified market-data behavior are established.
- Hosting: existing Render workspace only; deployment requires a free-tier suitability check.
