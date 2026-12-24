# Architecture

## Initial implementation boundary

The first release establishes a small FastAPI application and explicit readiness reporting. It does not yet connect to exchanges, persist market data, or calculate indicators.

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
- Every time-sensitive record must expose source time and ingestion/observation time where available.
- A fallback source changes provenance and status; it must never silently masquerade as the primary source.
- Unknown or missing values remain unknown; they are not filled with invented values.

## Initial API behavior

- `/api/v1/health` reports whether the API process responds.
- `/api/v1/data-quality` reports that no source is configured.
- Application health must not be interpreted as market-data health.

## Technology decisions

- Backend foundation: Python 3.11+ and FastAPI.
- API contract: JSON with explicit status and timestamp metadata.
- Database: deferred until data volume, retention, and free-tier constraints are evaluated.
- Frontend: deferred until backend contracts and verified market-data behavior are established.
- Hosting: existing Render workspace only; deployment requires a free-tier suitability check.
