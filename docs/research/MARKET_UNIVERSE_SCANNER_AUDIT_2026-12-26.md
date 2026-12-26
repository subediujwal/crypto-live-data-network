# Market-Universe Screening Audit — 2026-12-26

**Repository:** `subediujwal/crypto-live-data-network`  
**Base:** `main` at `f68c0899146cceadf22e15695b90d58fb5ed0d92`  
**Working branch:** `feat/market-universe-screening`  
**Scope:** Full-catalogue first-pass spot-universe screening. No production changes.

## Executive result

**PARTIAL IMPLEMENTATION — NOT LIVE-READY.**

The repository already contains:
- A CoinLore Top 10,000 market-cap snapshot collector (100 pages of 100 records).
- A lightweight CoinLore global asset identity catalogue/search endpoint.
- Per-asset research profiles.
- Separate venue-specific market-data adapters and multi-timeframe technical-analysis logic.

The missing feature is a safe, auditable bridge from the broad asset catalogue to confirmed, tradable spot pairs and then to a ranked candidate list. A pure screening module, a cached full CoinLore global asset identity catalogue reader, a bounded Binance bulk-snapshot adapter, a private API route that is disabled by default, and regression tests have been added on this branch. The route is wired but has not been enabled or used for a live scan.

## Changes on this branch

### `app/analysis/universe_scanner.py`
Adds a deterministic, network-free screening function that accepts:
1. Global asset identity records with stable provider IDs and symbols; market-cap enrichment is optional.
2. One venue's spot market metadata.
3. One venue's 24-hour ticker snapshot and its collection timestamp.

It then:
- Requires a fresh, timezone-aware venue snapshot timestamp.
- Requires a fresh, timezone-aware catalogue receipt timestamp for asset identity and a fresh venue ticker snapshot.
- Matches only unique base-asset symbols to an explicitly confirmed `TRADING` spot pair and the requested quote asset.
- Excludes ambiguous asset symbols, duplicate IDs, duplicate market/ticker symbols and known stablecoin base assets.
- Rejects invalid/non-positive ticker prices and quote volumes. Market capitalization is optional unless the caller explicitly supplies a market-cap threshold.
- Applies configurable quote-volume and optional market-cap thresholds.
- Ranks eligible pairs by venue-specific quote volume, then market cap, with deterministic tie-breaking.
- Reports requested, valid, duplicate, ambiguous, stale, excluded, eligible and returned counts.
- Labels output `aggregated_screen_only`, `live_verified=false`, and `technical_analysis_status=not_run`.

It deliberately does not calculate technical indicators or issue BUY/SELL/HOLD decisions.

### `app/exchanges/coinlore.py`, `app/exchanges/binance.py` and `app/main.py`
Adds a full lightweight CoinLore `/assets/` identity catalogue reader with a 24-hour cache and no quote requests, a cached 30-second, two-request Binance Spot snapshot (`exchangeInfo` plus `ticker/24hr`), and `POST /api/v1/research/universe/scan`. The API requires `APP_ACCESS_MODE=private`, valid owner Basic authentication through the existing middleware, and both `BINANCE_DATA_ACCESS_ENABLED=true` and `UNIVERSE_SCAN_BINANCE_ENABLED=true`. It reports the actual count returned by `/assets/` (which may exceed 10,000), matches only active spot pairs, and does not run the slower 100-page Top 10,000 quote refresh. Market cap is optional; assets outside the Top 10,000 enrichment can still qualify by venue liquidity. Binance 403/418/429/451 errors are preserved and no alternate venue is attempted. The result remains first-pass screening only.

### `tests/test_universe_scanner.py`, `tests/test_coinlore_adapter.py`, `tests/test_binance_adapter.py`, and `tests/test_app_features.py`
Adds deterministic fixture coverage for:
- Liquidity ranking and exact counts.
- Ambiguous symbols and duplicate asset IDs.
- Duplicate ticker and exchange-market symbols.
- Stablecoin and inactive/non-spot exclusion.
- Missing/stale identity receipt timestamps and stale venue snapshots.
- Invalid values and market-cap/volume thresholds.
- Candidate caps and argument validation.

## Critical integration and release blockers

1. **No live scan yet.** The private route and both catalogue/snapshot adapters are wired, but the Binance route is disabled by default and no provider call or live scan has been made.
2. **Provider permission gate.** The new route requires both `BINANCE_DATA_ACCESS_ENABLED=true` and `UNIVERSE_SCAN_BINANCE_ENABLED=true` (both default false) plus private app mode. PR #121 and the provider audit record that Binance Spot/Futures, Bybit and Coinbase access should remain disabled pending written terms clarification for the hosted ChatGPT-assisted use. This branch does not enable the flag or make provider calls.
3. **Catalogue scope.** The route reads the full CoinLore `/assets/` identity catalogue rather than limiting discovery to the Top 10,000 ticker snapshot. The exact number of discovered and valid identities must be measured from the actual response; the provider documentation describes more than 15,000 assets, but this has not been verified live in this session.
4. **Venue coverage.** The current integration supports Binance Spot only, behind both explicit default-off flags and private-mode access. It preserves venue identity and never infers a tradable pair from a ticker symbol alone. Multi-venue support should follow only after each source is cleared and tested.
5. **Deep verification.** The shortlist must be passed to a bounded second stage that retrieves completed 1h, 4h and 6h candles from one venue, validates continuity/freshness, and uses a fresh same-venue trade before any conditional scenario is considered.
6. **Runtime verification.** GitHub Actions runner allocation has recently failed before job steps. The new tests are authored but are not claimed as executed or passed.

## Proposed staged delivery

- **Stage 1 — implemented on this branch:** Pure deterministic screening and exact accounting.
- **Stage 2 — implemented on this branch:** Add a cached full CoinLore `/assets/` identity catalogue reader, a provider-gated owner-only API route, and a 30-second cached two-request Binance Spot snapshot collector. It does not trigger the 100-page Top 10,000 quote refresh.
- **Stage 3:** Confirm written provider permission and enable one venue only after explicit owner configuration. The Binance bulk snapshot collector is implemented but remains disabled until this gate is resolved.
- **Stage 4:** Deep-analyse only the strongest bounded shortlist (for example, 10–20), with 1h/4h/6h same-venue completed candles and fresh event-time trade checks.
- **Stage 5:** Publish an audit report containing discovered, identity-valid, pair-matched, stale, filtered, failed, eligible, deeply analysed and final-shortlist counts. Never label partial scans complete.

## Verification record

- Source files and existing Top 10,000/global-catalogue routes were inspected on GitHub `main`.
- Pure screening implementation, full CoinLore identity-catalogue reader, Binance snapshot collector, private provider-gated API route, README contract and regression tests were committed to the feature branch.
- **Automated test execution: NOT VERIFIED.** Exact-head push run `51872355311`, PR run `51872361740`, and latest PR run `51872576649` failed before exposing any job steps (`steps=[]`); no pytest or syntax-check step ran. No test pass is claimed. The 15,000-row API fixture is synthetic test data, not a measured live catalogue count.
- **Live provider scan: NOT RUN.** The provider flag remains default-off and no exchange endpoint was called.
- **API endpoint integration: IMPLEMENTED IN THE DRAFT BRANCH; NOT LIVE-VERIFIED.**
- **Production deployment: NOT PERFORMED.**
- **Merge: NOT PERFORMED.**
- No paid service, subscription, secret, exchange account, order endpoint or automated trading capability was added.

## Safety decision

Keep this work in a draft pull request. Do not merge or deploy until exact-head tests run successfully, provider permissions are resolved, the live collector is independently audited, and the owner explicitly approves production deployment.
