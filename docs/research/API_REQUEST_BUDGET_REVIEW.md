# API request-budget and rate-limit audit

**Review date:** 2026-12-25  
**Current-main baseline:** `814245b5832ec0ea6c8985df23a0a297808d548d`  
**Render service:** `srv-dcme15bl550s738dak50` — Free, one instance, public IP allowlist `0.0.0.0/0`, automatic deploy disabled.

## Summary

Provider adapters already contain useful locks, pacing, caches and upstream cooldowns. However, current `main` has no application-level endpoint rate limiter or shared upstream request budget. Several public routes can bypass or trigger expensive work. The new access-control middleware can protect the service if the owner configures private mode, but the current default remains public and Render has not been configured.

Do not add the analyst/scanner API until request costs and access controls are bounded.

## Existing request-cost controls

| Source/feature | Existing control | Remaining concern |
|---|---|---|
| CoinLore Top 10,000 | 100 pages; one-second request pacing; process-local cache for 300 seconds; single-flight background refresh; failed retries are cooled down for 300 seconds or longer provider Retry-After | Status GET can start refresh; direct cold-cache GET can fetch all pages synchronously |
| CoinLore directory | Full catalogue cache 24 hours; search cache 60 seconds; quote cache 60 seconds; page limit up to 100 | Cache is process-local; no endpoint-level caller quota |
| CoinLore coin research | Up to 11 provider sections plus MCP research; sequential request lock and one-second pacing; section TTLs from 60 seconds to 24 hours; MCP composite cache 15 minutes | A first uncached asset can take many upstream calls; the global lock serializes all asset research |
| CoinPaprika Top 100 | Process-local cache 300 seconds; limit 10–100 | Cache miss can consume a provider request; provider free quota is per IP |
| Binance Futures research | Process-local cache 60 seconds, up to 128 entries, request lock and upstream cooldown | Cache is process-local; repeated symbol variations can still create misses |
| Hourly research snapshot | Process-local one-hour cache after full success; shorter retry cache on partial/unavailable data; generation lock | `?force=true` bypasses the cache and is currently callable without authentication in public mode |
| Binance/Coinbase/Bybit/Kraken market and candle routes | Query bounds and adapter-level error/cooldown handling where supported | Many direct price/candle/trade/analysis calls have no shared route cache or app-level request budget |
| Multi-timeframe analysis | Three timeframe candle bundle cached for 15 seconds; cache age/source timestamps exposed; latest Binance trade fetched fresh on every request | Process-local cache only; no per-client request budget |
| Research summary | Candle window and analysis cached for 15 seconds; latest Binance trade fetched fresh on every request | Process-local cache only; no per-client request budget |
| Top 10,000 refresh endpoint | Background single-flight thread | Public `POST /refresh` calls force refresh; no explicit force-refresh cooldown |

## Expensive or state-changing GET/POST behaviour

1. `GET /api/v1/coins/top-market-cap-10000/status` calls `start_background_refresh()` when the cache is not ready. A status read can therefore start a 100-page background collection.
2. `POST /api/v1/coins/top-market-cap-10000/refresh` calls `start_background_refresh(force=True)`, but a valid ready cache is returned unchanged. It retries failed/idle refreshes; failed retries now return HTTP 429 with a five-minute cooldown or longer provider Retry-After.
3. `GET /api/v1/research/hourly/{report_name}?force=true` bypasses the normal one-hour cache.
4. `GET /api/v1/coin-research/{coin_id}` can initiate up to 11 sequential CoinLore REST section calls plus a composite MCP research request on a cold asset cache.
5. `GET /api/v1/analysis/multi-timeframe/{symbol}` and `GET /api/v1/research/summary/{symbol}` now reuse 15-second per-symbol candle analysis caches, but still fetch a fresh recent trade on every request.

## Security and client identity

- `app/security.py` now supports `APP_ACCESS_MODE=private`, but default mode is public. No Render access environment variables have been set.
- The current Render service is reachable from all IP addresses.
- Render's current guidance says requests pass through Cloudflare and Render load balancers, so the application sees a proxy IP by default and can use forwarded client-IP metadata. However, the exact trusted proxy chain and header-sanitization behaviour for this service have not been verified.
- Do not blindly trust the leftmost `X-Forwarded-For` value for security/rate-limit keys. MDN warns that forwarded values are unsafe unless the relevant proxy hops are trusted and correctly configured.
- A first-stage in-process global request budget can protect upstream providers without trusting client IP headers. It will affect all visitors collectively, reset on process restart/sleep, and is only shared within the current single Render instance.
- Per-client limits should be added only after the trusted Render proxy chain/client-IP extraction is verified. Do not add Redis/Key Value or other paid infrastructure.

## Recommended implementation sequence

1. [x] Add a five-minute cooldown to repeated Top 10,000 refresh retries after failure; honour longer provider Retry-After values, preserve single-flight behaviour, and return HTTP 429 with a Retry-After header. The endpoint still returns a valid ready cache rather than forcing a new refresh.
2. Separate status inspection from refresh initiation where the frontend can be safely updated. A read-only status endpoint should not unexpectedly start a 100-page job. Also make the direct Top 10,000 GET's cold-cache behaviour explicit because it can fetch all 100 pages synchronously.
3. [x] Add 15-second per-symbol caches for single-timeframe analysis, multi-timeframe analysis and research summary, keyed by normalized symbol and query parameters; include source/cache-age metadata and refresh live trade observations on every request.
4. Add an in-process endpoint request budget for high-cost routes, with HTTP 429 and `Retry-After`; keep the limits conservative and documented.
5. Protect force-refresh and force-regeneration operations behind private-mode authentication or a separate server-side admin token. Never accept an admin token in query parameters.
6. [x] Add tests for cache hits, concurrent single-flight loads, TTL expiry, LRU eviction, exception non-caching, fresh-trade refresh and cache-key separation. [ ] Add explicit tests for restart/process-local limitations and broader request budgets.
7. Add per-client limits only after verifying Render's trusted proxy chain; do not trust arbitrary forwarded headers.
8. Add lightweight metrics for upstream request counts, cache hit/miss, cooldowns, latency and failure class without logging secrets or raw credentials.
9. Re-audit the final diff and provider quotas before exposing analyst/scanner routes.

## Source notes

- Render describes its Cloudflare/load-balancer path, the need to read forwarded client-IP metadata, and the importance of application-level rate limiting: https://render.com/articles/how-render-handles-ddos-attacks
- MDN explains that `X-Forwarded-For` can be spoofed and must only be used for security decisions when the proxy chain is trusted: https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Forwarded-For

## Scope exclusions

No rate limiter, provider adapter, environment variable, Render configuration, secret, paid resource, schedule, trading feature or production deployment was changed during this audit.


## Implementation status — Top 10,000 failed-retry cooldown

PR #47 was merged as `46e4b155fe50fccbae0d824cb782392e007ff123`. A failed background refresh now records its failure time; an explicit retry is blocked for at least five minutes, or longer if CoinLore's provider cooldown requires it. The API returns HTTP 429 and `Retry-After`. The ready-cache behaviour is unchanged: `force=True` does not bypass a valid cache. PR CI run `51673240040` and merged-main run `51673327505` passed 185 backend tests / 1 existing warning, frontend syntax and frontend market-data regressions.

Still pending: global application request budgets/rate limits, trusted client identity and metrics.


## Frontend cooldown feedback follow-up — 2026-12-25

- Backend cooldown and HTTP 429 retry metadata are already merged and CI-verified in main commit `46e4b155fe50fccbae0d824cb782392e007ff123`.
- The frontend retry handler previously read `detail.error`, while the API sends `detail.message`; it also ignored `retry_after_seconds` / `Retry-After`. This made the wait unclear and allowed repeated button clicks during cooldown.
- Frontend follow-up displays the server message and wait, disables the retry button for the returned cooldown, and re-enables it afterward. A frontend regression test covers this behaviour.


## Frontend retry feedback verification

PR #49 merged as `2af4cdafcf3b389d4f51734fa044ff45b69d4bf4`. Exact PR-head run `51673708520` and merged-main run `51673800794` both passed: 185 backend tests / 1 existing warning, JavaScript syntax, and all 20 frontend market-data tests. The retry UI now displays server cooldown text and wait metadata, disables the retry button for that wait, and restores it afterward. Backend cooldown code was not duplicated.


## Implementation status — analysis candle response caches

PR #50 merged as `862d4430bbbb24066a143176bc405f8c39654ba1`. A bounded per-key single-flight TTL cache now backs single-timeframe Binance analysis, multi-timeframe candle bundles and research-summary candle analysis. TTL is 15 seconds; source/receipt timestamps are preserved and cache status/age are returned. The most recent Binance trade is fetched on every multi-timeframe/research-summary request and is not cached. Final PR-head CI run `51674122472` passed 195 backend tests / 1 existing warning, frontend syntax and frontend market-data regressions.

PR #49's Top 10,000 retry UI follow-up was audited and preserved during the branch update: it reads the API's message and Retry-After metadata, disables premature retries and restores the button after the cooldown. It was already merged as `2af4cdafcf3b389d4f51734fa044ff45b69d4bf4` and has a frontend regression test.

Still pending: global application request budgets/rate limits, forced hourly research cooldown, read-only Top 10,000 status, non-blocking cold-cache GET, trusted client identity and operational metrics.


## Status-read and cold-cache GET separation — implementation in progress

- The status endpoint is being changed to call only refresh_status() and return a cached snapshot only when one is already ready. It must not start provider work.
- The frontend explicitly calls POST /api/v1/coins/top-market-cap-10000/refresh after a read-only status response reports idle; the POST remains the only start/retry action.
- The direct snapshot GET is being changed to return a fresh complete cached snapshot only. If none is available, it returns HTTP 202 with the refresh state and an explicit instruction to use the status/POST flow; it must not synchronously fetch 100 pages.
- Adapter cache reads intentionally avoid the long-held fetch lock so status and cache-only reads remain responsive while the 100-page collection runs.


## Implementation status — forced hourly refresh cooldown

PR #52 merged as `a64516663fdb37aa090ce4da2cbf25a1aae6c2a5`. Explicit `force=true` regeneration is limited to one request per five minutes per report name. Repeated force requests return HTTP 429 with `Retry-After` and structured cooldown metadata; ordinary cached reads continue to work. PR CI run `51674625962` passed 197 backend tests / 1 existing warning, frontend syntax and frontend market-data regressions. The subsequent Top 10,000 status/read-only change was merged separately as `7214a3b8794b4da4767aa32d3efd592faa8c01b2`; its main CI run `51675054999` passed 200 backend tests / 1 existing warning plus frontend checks.
