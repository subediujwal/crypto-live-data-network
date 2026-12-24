# API Load, Capacity and Provider Budget Audit — 2026-12-25

## Scope

Read-only audit of the FastAPI repository `main`, current Render API service configuration, Render deployment history, metrics and logs. The deployed New Research static dashboard is a separate repository and currently calls Binance Futures directly from browsers; it does not call this API.

## Deployment state

- Render service: `crypto-live-data-network-api`, Free web service, one instance, Singapore.
- Service ID: `srv-dcme15bl550s738dak50`.
- Configured branch: `main`; automatic deployment disabled.
- Deployed commit: `b59541ace443f72e92504773c18f96427c7bc421`.
- Repository main at audit time: `f21f418427cf0acbd481348ebcedeae65b85a1c9`.
- GitHub compare reports main is 88 commits ahead of deployed commit.
- Free instance memory limit reported by Render: 512 MiB; CPU limit returned by Render metrics: 0.15 CPU units.
- No database, persistent disk, distributed cache, durable queue or always-on background worker is configured.

The deployment gap is material: do not assume current main's route budgets, private metrics, cache improvements or security controls are live in Render. The static dashboard is not currently dependent on this API, so this mismatch is not evidence that its current Binance dashboard path is broken.

## Provider inventory and workload characteristics

- Binance Spot: ticker, OHLCV, rolling 24h stats and recent public trade. Adapter serializes calls and applies shared Retry-After-aware cooldown after 429/418.
- Binance USDⓈ-M Futures: separate read-only research adapter. Current route is on-demand and selected sections are not continuously polled by the static dashboard.
- Coinbase: venue-specific OHLCV and recent-trade freshness.
- Bybit: venue-specific ticker/candles and separately attributed fallback.
- Kraken: venue-specific market snapshots.
- CoinPaprika: aggregated Top 100 market-cap provider, labelled CoinLore fallback. Repository documentation records a 20,000 requests/month/IP Free allowance, five-minute cache and personal-use terms; public redistribution licensing remains unresolved.
- CoinLore: keyless catalogue/search, Top 10,000 directory and on-demand coin profiles. Adapter serializes and paces requests at approximately one per second; no monthly quota is documented, but fair-use and caching guidance apply.
- CoinLore Top 10,000 cold refresh requests 100 pages sequentially, taking roughly 100 seconds at one request per second. The refresh runs in a single process-local background thread and successful snapshot cache TTL is five minutes.
- CoinLore profile data is loaded on demand and cached per asset/section. Provider calls are paced; the profile does not bulk-prefetch all 10,000 assets.

## Existing main-branch protections

- Bounded process-local TTL cache with per-key single-flight loading.
- 15-second caches for selected analysis candle bundles.
- Shared process-local route budgets: coin research 6/min; Futures research 12/min; analysis/multi-timeframe/research-summary/assistant routes share 30/min; CoinLore directory search 60/min; CoinPaprika Top 100 12/min.
- Private-only process-local request-budget diagnostics expose current-window requests and cumulative allowed/rejected counts.
- Binance adapter serializes outbound requests and pauses all Binance calls after 429/418 using Retry-After or conservative fallback.
- CoinLore serializes requests, paces them and respects provider/local cooldowns.
- Expensive Top 10,000 refresh is single-flight, runs in background, and stops/backs off on provider failures.
- Hourly research forced regeneration is private-only and has a five-minute cooldown.

## Limits of current protection

- Route budgets and diagnostics are process-local, not per-user and not distributed. They reset on restart.
- Multiple instances would each have independent budgets and caches, multiplying effective upstream request capacity and allowing duplicate refreshes.
- Current Render Free service cannot scale beyond one instance.
- Process-local caches and background refresh are lost/interrupted by restart, sleep or redeploy.
- Health endpoint logs are not a measure of human traffic.
- Structured operational logs and durable metrics remain incomplete in the current roadmap.
- The current deployed service is behind source main by 88 commits, so the protections above are repository-main capabilities, not verified production capabilities.

## Render measurements

For the period queried from 2026-12-18 through 2026-12-25, returned samples were sparse:
- Peak memory sample: 79,757,310 bytes (about 76.1 MiB, 14.9% of 512 MiB).
- Latest memory sample: 58,580,990 bytes (about 55.9 MiB, 10.9%).
- CPU samples: about 0.00163–0.00166 units, about 1.1% of 0.15 CPU units at those sampled timestamps.
- Available bandwidth points summed to about 9.098 MB; not a complete month.
- HTTP request-count and latency metrics returned empty arrays.
- Request-log query returned no request-log entries. App logs showed repeated internal `GET /api/v1/health` requests about every five seconds and one external `HEAD /` 405. Do not interpret internal health checks as user visits.
- Service was created 2026-12-24 09:06 UTC; about 13 hours had elapsed by audit time. This is only an elapsed-time upper bound, not confirmed billable instance hours.

Render documents 750 Free instance hours per workspace per calendar month, Free web services spinning down after 15 minutes without inbound traffic, about one minute to spin up, and no horizontal scaling beyond one instance. Exact workspace usage must be checked at Render Billing → Monthly Included Usage. Static-site bandwidth and build minutes also draw from workspace included allowances.

## Findings

### A-01 — Current deployment is materially behind source
The service is deployed at a commit 88 commits behind repository main. Auto-deploy is disabled. A release review and explicit deployment approval are required before assuming main's protections are active.

### A-02 — Process-local rate budgets do not survive restart or coordinate replicas
Current request budgets are a useful single-instance coarse guard, not a global quota. If the API ever runs multiple instances, each instance would permit its own limit and cache miss, multiplying upstream load.

### A-03 — No durable traffic/latency telemetry
Render HTTP metrics and request logs returned no useful series. Existing private budget diagnostics are process-local. We cannot calculate actual API visitors, concurrency, p95/p99 latency, or complete provider consumption.

### A-04 — CoinLore Top 10,000 cold refresh is a long single-process job
The 100-page refresh takes roughly 100 seconds at provider pacing. Single-flight protects one process, but a restart interrupts it and a second instance would not share its state.

### A-05 — Free service is not horizontally scalable or durable
The current plan is one instance with ephemeral local state. Adding a second Free instance is not supported; changing to a paid plan is outside the current no-cost constraint.

### A-06 — Dashboard traffic bypasses this API
The public static dashboard currently sends its own Binance Futures requests from every browser. API route budgets and caches do not reduce those requests until an explicit shared-data integration is designed and tested.

## Recommended next steps

1. Do not deploy the 88-commit gap blindly. Review changes, access-control mode, provider licensing and release delta first.
2. Add structured, privacy-safe route/provider metrics and durable aggregate snapshots.
3. Add explicit upstream request/weight accounting, cache hit/miss/stale counts, in-flight counts, latency buckets and 429/418/5xx counters.
4. Keep current single-instance process budgets as a coarse guard; design a shared quota interface before any multi-instance migration.
5. Add mock-based tests for bursts, simultaneous cache misses, provider cooldowns, restart during Top 10,000 refresh and high-cardinality cache use.
6. Integrate the static dashboard only after designing one cached market snapshot API and validating its public access/licensing posture.
7. Keep CoinLore Top 10,000 refresh on demand, single-flight and paced; do not add bulk profile crawling.
8. Check exact Render usage in Billing → Monthly Included Usage; metrics alone do not show the full monthly quota.
9. Do not buy a database, Redis, plan upgrade, or other paid resource without explicit approval.

## Official references

- Render Free service limits: https://render.com/docs/free
- Binance USDⓈ-M Futures rate limits: https://developers.binance.com/en/docs/products/derivatives-trading-usds-futures/general-info
- Binance USDⓈ-M Futures market-data endpoint weights: https://developers.binance.info/en/docs/catalog/core-trading-derivatives-trading-usd-s-m-futures/api/rest-api/market-data

## Status

**API capacity audit complete; real concurrency remains unmeasured.** The source has useful single-instance protections, but deployment divergence, missing durable telemetry, and process-local coordination are the primary operational risks. No production changes were made.
