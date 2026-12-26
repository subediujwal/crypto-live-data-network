# Architecture

## Current application shape
- FastAPI serves the packaged HTML/CSS/JavaScript dashboard and versioned JSON API.
- The browser consumes the same documented API contracts; there is no frontend build toolchain.
- Provider adapters isolate venue-specific request, parsing, validation, timestamp and error semantics.
- Analysis functions are deterministic and operate on explicitly selected candle windows.
- The application is read-only. No private exchange credentials, account endpoints, order placement or automated trading are configured.

## Main modules
1. **API/application:** routes, request validation, OpenAPI and upstream error mapping in `app/main.py`.
2. **Exchange adapters:** Binance Spot, Coinbase, Bybit and Kraken adapters under `app/exchanges/`; Binance Futures research is a separate read-only research adapter.
3. **Aggregated asset data:** CoinPaprika Top 100 with labelled CoinLore fallback; CoinLore global directory, search and Top 10,000 catalogue.
4. **Analysis:** deterministic indicators and market-structure fields in `app/analysis/indicators.py`.
5. **Frontend:** responsive dashboard, pair chart, Top 100/Top 10,000 directories, and per-coin research profile in `app/web/`.
6. **Research:** on-demand multi-timeframe and AI-friendly research endpoints; CoinLore coin research profile sections.
7. **Quality/operations:** tests, provider status, timestamps, bounded caches, provider cooldowns, shared process-local request budgets and explicit degraded/unavailable states.

## Data separation and verification
- A market observation belongs to a specific venue and venue-native trading pair.
- Do not combine exchange prices or volumes into one unlabeled value.
- Receipt time and provider event/update time are distinct.
- Candle bucket timestamps are not latest-trade event timestamps.
- Binance ticker snapshots without an event timestamp remain unverified.
- Binance and Coinbase recent-trade endpoints compare provider event time with service receipt time before setting `live_verified`.
- Candle analysis remains historical candle analysis; a fresh recent trade does not make the candle window live-verified.
- Aggregator values are not exchange-native trades, executable liquidity or proof that a token is tradable.
- Missing, malformed and non-finite values remain null/unavailable. Fallback rows carry their own source and status.
- Cross-venue comparison must respect quote currency and timestamp alignment.

## Current API capability map
- `GET /api/v1/health`: application process health only.
- `GET /api/v1/data-quality`: configured source roles and known limitations; not an upstream connectivity probe.
- `GET /api/v1/prices/{symbol}`, `/api/v1/candles/{symbol}`: Binance Spot ticker and candles.
- `GET /api/v1/last-trade/binance/{symbol}`, `/api/v1/last-trade/coinbase/{product_id}`: event-timestamped recent trade checks.
- `GET /api/v1/candles/coinbase/{product_id}`, `/api/v1/candles/bybit/{symbol}`: venue-specific candles.
- `GET /api/v1/market/bybit/{symbol}`, `/api/v1/market/kraken/{pair}`: venue-specific market snapshots.
- `GET /api/v1/coins/top-market-cap`: CoinPaprika Top 100, with labelled CoinLore fallback.
- `GET /api/v1/coins/top-market-cap-10000`: fresh cached CoinLore snapshot only; returns HTTP 202 with refresh state/instructions when no complete fresh snapshot is available.
- `GET /api/v1/coins/top-market-cap-10000/status`: read-only refresh status; it never starts provider work. The frontend explicitly starts an idle refresh through `POST /api/v1/coins/top-market-cap-10000/refresh`.
- `GET /api/v1/coins`: CoinLore catalogue/search with batched quotes.
- `GET /api/v1/coin-research/{coin_id}`: independently sourced coin research sections.
- `GET /api/v1/analysis/binance/{symbol}`, `/api/v1/analysis/multi-timeframe/{symbol}`: deterministic single- and multi-timeframe analysis.
- `GET /api/v1/research/summary/{symbol}`, `/assistant/market/{symbol}`: on-demand AI-friendly research representations.
- `GET /api/v1/research/binance-futures/{symbol}`: read-only Binance Futures research snapshot.
- `GET /docs` and `/openapi.json`: interactive and machine-readable API contract.

## Private AI memory workspace
- app/memory/store.py serializes one bounded JSON snapshot, encrypts it with Fernet authenticated symmetric encryption, and stores only ciphertext in a branch of a separate private GitHub repository. The current project repository is public, so the store's visibility guard blocks access until an owner-created private repository is configured.
- app/memory/api.py exposes owner-only CRUD/search/status endpoints under /api/v1/private-memory/; private mode and the existing Basic-auth middleware are required. Mutations also require the same-origin request header, and requests receive no-store caching headers.
- The GitHub fine-grained token is kept in the application environment and should have Contents read/write permission for this repository only. The Fernet key is a separate server-side secret and must be backed up outside Git. Neither secret is committed or returned by any endpoint.
- GitHub blob SHA is used as an optimistic concurrency token. Stale concurrent writes are rejected with HTTP 409. A bounded process-local lock serializes writes within one process; GitHub SHA checks protect against other instances.
- The service has no local disk or plaintext fallback. The store is a small personal memory workspace, not a high-throughput database. GitHub commit history retains prior encrypted snapshots, so deleting an entry only removes it from the current snapshot; it does not guarantee erasure of historical ciphertext.

## Asset research navigation
- `/asset/{coin_id}?rank={rank}` serves a shareable coin research profile.
- Directory asset selection opens the corresponding profile in a separate browser tab so the directory remains available.
- The profile requests its research sections on demand and shows partial/unavailable sections explicitly.
- The profile candlestick chart uses CoinLore aggregated USD daily OHLCV. It is not an exchange-native execution chart and is not live-verified.

## Caching, persistence and collection
- Provider caches, the 15-second analysis-candle response caches and the Top 10,000 in-progress refresh are process-local. Render restarts/sleep can clear them or interrupt refreshes.
- `app/cache.py` provides a bounded, per-key single-flight TTL cache. Single-timeframe analysis, multi-timeframe candle bundles and research-summary candle analysis use a 15-second TTL. Source and receipt timestamps are preserved and cache status/age are exposed. The latest trade is fetched on every multi-timeframe/research-summary request and is never cached with historical candles.
- No application database, durable market-data collector, persistent volume, or always-on worker is configured.
- `scripts/publish_hourly_research.py` can call the research API and write a latest report plus a bounded 24-run history to `docs/research/`.
- The current `.github/workflows/hourly-research.yml` has only `workflow_dispatch`; it is a manual workflow, not an active hourly schedule.
- The GitHub project repository is public. The dashboard's hourly report proxy still uses a server-side token, but repository source is not private; do not claim otherwise.
- A pure five-timeframe analyst report contract and regression tests now exist under `app/analysis/analyst.py`; the module is not yet wired into an API route. No scanner, signal lifecycle, archive reader or recurring scan route is integrated. Old PR branches contain a proposed scanner/archive design that still requires a fresh architecture and security review before porting.

## Security, licensing and deployment
- The GitHub source repository is currently public.
- The Render service's currently inspected IP allowlist is `0.0.0.0/0`, so the hosted dashboard/API is publicly reachable. Repository privacy does not make the Render service private.
- `app/security.py` provides configurable `APP_ACCESS_MODE=public|private` access control. Private mode requires a strong server-side `APP_ACCESS_PASSWORD` and protects all dashboard/static/API paths except `/api/v1/health`; invalid or incomplete private configuration fails closed. The default remains public to preserve current behaviour until the owner chooses and configures a mode.
- The user's private-versus-public website preference remains unresolved. No Render environment variable or IP allowlist was changed; the hosted service remains publicly reachable. Do not change production access controls without explicit owner direction.
- `GlobalRequestBudgetMiddleware` enforces shared process-local sliding-window budgets for coin research, Binance Futures research, combined analysis/research routes, coin-directory search and CoinPaprika Top 100. Exhaustion returns HTTP 429 with `Retry-After` and `RateLimit-*` headers. Budgets are shared by all visitors on one process, reset on restart/sleep and do not use client IP or forwarded headers.
- `GET /api/v1/ops/request-budgets` exposes aggregate admitted/rejected counters and remaining route capacity only in private mode; existing HTTP Basic authentication protects it. Metrics are process-local and are not durable or shared across multiple instances.
- Forced hourly latest-report regeneration (`force=true`) requires `APP_ACCESS_MODE=private` and existing Basic authentication; the five-minute process-local cooldown remains. Normal latest/history reads and the dashboard refresh action remain unchanged.
- Per-client limits and brute-force protection remain separate open concerns; do not trust forwarded client IP until the Render proxy chain is verified.
- CoinPaprika Free is documented for personal use; whether the current unrestricted hosted site constitutes permitted use/redistribution is not resolved. Before public release, restrict access to the owner, obtain written provider clarification, or use a source with clear public-display rights.
- Render automatic deployment is disabled. Production deployment requires explicit owner approval.
- Render Free sleep, quota and instance limitations apply. Do not claim continuous background execution or durable collection.

## Engineering gates
- Inspect the current foundation and relevant data path before each change.
- Strengthen missing architecture/contracts/security/storage/test foundations before adding dependent features.
- Add regression tests for defects; run focused and full checks where practical.
- Review diffs for duplicated work, data mixing, secrets, schema drift and unsupported freshness claims.
- Update the project record and handoff only after verification.


## Five-timeframe analyst API (merged to main)

The research-only `GET /api/v1/analysis/analyst/{symbol}` endpoint was merged to main in PR #73 at 646d1f40bf55ab0708b415e46ee076a74f4ae024. It composes five Binance Spot completed-candle analyses (15m, 1h, 4h, 6h, 1d) with fresh Binance, Bybit Spot and Coinbase recent-trade observations. The existing 15-second candle cache is reused; recent trades are not cached with historical candles.

The route is private-mode-only, protected by HTTP Basic authentication, and has a separate 3-per-60-second process-local shared request budget. It preserves venue, quote currency, event timestamps and missing-data states. Evidence scores are not probabilities; the endpoint cannot place orders and does not use account credentials. The public New Research static site does not currently call this API. Public integration remains blocked pending access-model and provider/licensing review.


Post-merge CI 51679469581 passed (224 backend tests, frontend syntax and 22 frontend regressions). Render auto-deploy is disabled, so the source merge did not deploy the API service. The public static website remains disconnected from this private-only route.
