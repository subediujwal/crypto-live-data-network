# Reliability and provider-policy audit — 2026-12-26

**Repository:** `subediujwal/crypto-live-data-network`  
**Working branch:** `fix/research-scan-reliability` (head at time of report: `b3a02ca3e58a3213af88542612586d4f349326ce`; later policy/test commits follow)  
**Related issues:** #120 (scanner reliability), #238 (provider data-use clearance)  
**Related pull requests:** #121 (parent reliability branch), #129 (child repair branch; changes ported to parent), #240 (provider-policy draft; changes ported to parent)

## 1. Problem #120 — scanner reliability and false availability

### Root causes found
- Binance Spot received HTTP 418 after earlier rate limiting. The adapter had a process-local cooldown; Render restart/spin-down can lose in-memory state.
- When Binance omitted `Retry-After`, the exception did not always expose the actual default cooldown applied by the adapter.
- The hourly publisher was intended to run by script path, but its import path did not reliably include the repository root.
- Candle validation could report an earlier candle-finality mismatch before detecting a later future-dated candle open.
- Multi-timeframe tests used stale or incomplete synthetic timestamps and fakes that did not accept the exchange-server-time keyword, causing accidental real-provider calls or invalid fixtures.
- Global request-budget state leaked between tests, producing spurious 429 responses.
- The homepage had a Market Leaders container but did not populate it.

### Impact
- Binance scans can be unavailable or partial after a 418.
- A restart can forget an in-memory cooldown; no cross-restart persistence is claimed.
- Publisher execution and test results were not reliably representative.
- The homepage's Market Leaders section was empty despite having ranked provider data.
- Historical candle data must not be mistaken for fresh recent-trade verification.

### Fixes applied on this branch
- Return the applied Binance cooldown as `Retry-After` when the provider omits the header; retain the restriction and shared in-process cooldown.
- Detect any future-dated candle open across the full window before per-candle finality checks.
- Add repository-root path setup before publisher imports so direct invocation from an external working directory works.
- Add a publisher CLI smoke test and missing-`Retry-After` cooldown tests.
- Use deterministic exchange-server-time fixtures and explicitly opt into Bybit only in tests that exercise the independent fallback.
- Reset process-local request-budget counters between API tests.
- Populate the top-five homepage Market Leaders list from provider market-cap ranks.
- Preserve 6h in the multi-timeframe research contract and align tests to `1h/4h/6h`.

### Verification
Latest successful test workflow after the provider-guard and adapter-cache expansion:
- Backend: **398 passed**, 1 warning.
- Frontend market-data regressions: **29 passed**.
- JavaScript syntax: passed.
- Workflow: run `51976587965`, job `160703244587`, commit `89376f0b94a592b485dbf02e50701895a726d409`.

### Remaining work
- No fresh production scan has been verified after these changes.
- Binance Spot cooldown remains process-local. No durable shared store is confirmed in the Free-only setup; do not claim restart persistence or add paid infrastructure.
- Binance API Market Data Terms (updated 2026-12-04) create an unresolved question about hosting datasets/derivative real-time feeds and relaying them to ChatGPT. Keep Binance data-use flags false until written clarification covers this use.
- Bybit fallback is a separate venue request. The current code may use Bybit for remaining multi-timeframe candles after a Binance 418 only if enabled; the reported Singapore Render runtime is not approved for Bybit. Keep Bybit disabled until jurisdiction and terms are independently cleared.

## 2. Problem #238 — provider data-use clearance and cache bypass

### Root cause
The application previously relied on connectivity/access flags and adapter-level behavior. Those controls did not separately represent permission to fetch, process, cache, host, or relay data. A cached response could also bypass a network-only provider gate.

### Impact
A provider could be technically reachable while the application had no documented right to expose its data through a public cloud-hosted website/API for ChatGPT-assisted research.

### Fixes applied on this branch
- Added `app/provider_data_use.py` with per-provider default-deny flags, independent of connectivity flags.
- Guarded outbound HTTP transports for Binance Spot, Binance USD-M Futures, Coinbase, Bybit, Kraken, CoinPaprika, CoinLore, and CoinGecko Demo.
- Guarded CoinLore MCP requests and its in-memory research cache.
- Added clearance checks before adapter-level cache reads in CoinPaprika, CoinLore, CoinGecko Demo, and Binance USD-M Futures, so background workers cannot bypass the policy with a cache hit.
- Added API middleware that blocks provider-backed routes before handlers can return cached provider data.
- Multi-provider routes and shared caches require clearance for every provider that may contribute; one cleared provider cannot authorize another provider's cached data.
- Exposed the enforcement state and per-provider flags in `GET /api/v1/data-quality`.
- Documented the provider rights/capability review in `docs/PROVIDER_DATA_USE_POLICY.md`.
- Explicitly distinguish CoinLore's hourly/30-minute USD price observations from intraday OHLCV candles; do not manufacture candles from those observations.

### Verification
- Default-deny, zero-outbound-call, cache-blocking, combined-provider, Futures-vs-Spot, and adapter-transport tests were added.
- The test fixture enables provider flags only for mocked tests; production defaults remain false.
- Latest full CI result for the provider-guard expansion is successful: 398 backend tests and 29 frontend market-data tests passed, with JavaScript syntax checks passing.

## 3. Release decision

This branch is an engineering fix candidate, not a production-ready trading feed.

- No provider data-use flag was enabled in Render.
- No production environment variable was changed.
- No production deployment or merge was performed.
- No automatic trading or order execution was added.
- If there is no legally cleared source with fresh, complete, same-venue candles and recent-trade evidence, the scanner must return unavailable / WAIT rather than invent a price, candle, or signal.

## 4. Follow-up checklist

- [ ] Complete current CI on the provider-guard-expanded branch head.
- [ ] Review the combined PR #121 branch and reconcile its current GitHub mergeability state.
- [ ] Obtain written provider clarification for the public ChatGPT-facing hosting/relay use.
- [ ] Confirm the actual Render runtime jurisdiction before considering any Bybit access.
- [ ] Determine whether an approved durable shared cooldown store exists within the Free-only constraints; otherwise retain the documented process-local limitation.
- [ ] After explicit owner approval for a deployment, verify production `/api/v1/data-quality`, fresh candle coverage, same-venue recent trades, 1h/4h/6h data, and real scanner results before any trading decision.
