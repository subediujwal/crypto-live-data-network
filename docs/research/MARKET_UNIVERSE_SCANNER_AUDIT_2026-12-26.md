# Market-Universe Screening Audit — 2026-12-26

**Repository:** `subediujwal/crypto-live-data-network`  
**Base:** `main` at `f68c0899146cceadf22e15695b90d58fb5ed0d92`  
**Working branch:** `feat/market-universe-screening`  
**Scope:** First-pass universe-screening core only. No production changes.

## Executive result

**PARTIAL IMPLEMENTATION — NOT LIVE-READY.**

The repository already contains:
- A CoinLore Top 10,000 market-cap snapshot collector (100 pages of 100 records).
- A global CoinLore asset catalogue/search endpoint.
- Per-asset research profiles.
- Separate venue-specific market-data adapters and multi-timeframe technical-analysis logic.

The missing feature is a safe, auditable bridge from the broad asset catalogue to confirmed, tradable spot pairs and then to a ranked candidate list. A pure screening module and regression tests have been added on this branch. It is not yet wired to exchange HTTP adapters or an API route, and it has not scanned any live assets.

## Changes on this branch

### `app/analysis/universe_scanner.py`
Adds a deterministic, network-free screening function that accepts:
1. Aggregated asset records with stable provider IDs, unique symbols, market cap and source timestamps.
2. One venue's spot market metadata.
3. One venue's 24-hour ticker snapshot and its collection timestamp.

It then:
- Requires a fresh, timezone-aware venue snapshot timestamp.
- Requires fresh, timezone-aware per-asset source timestamps.
- Matches only unique base-asset symbols to an explicitly confirmed `TRADING` spot pair and the requested quote asset.
- Excludes ambiguous asset symbols, duplicate IDs, duplicate market/ticker symbols and known stablecoin base assets.
- Rejects missing/non-finite/non-positive market caps, ticker prices and quote volumes.
- Applies configurable market-cap and quote-volume thresholds.
- Ranks eligible pairs by venue-specific quote volume, then market cap, with deterministic tie-breaking.
- Reports requested, valid, duplicate, ambiguous, stale, excluded, eligible and returned counts.
- Labels output `aggregated_screen_only`, `live_verified=false`, and `technical_analysis_status=not_run`.

It deliberately does not calculate technical indicators or issue BUY/SELL/HOLD decisions.

### `tests/test_universe_scanner.py`
Adds deterministic fixture coverage for:
- Liquidity ranking and exact counts.
- Ambiguous symbols and duplicate asset IDs.
- Duplicate ticker and exchange-market symbols.
- Stablecoin and inactive/non-spot exclusion.
- Missing/stale source timestamps and stale venue snapshots.
- Invalid values and market-cap/volume thresholds.
- Candidate caps and argument validation.

## Critical integration and release blockers

1. **No live integration yet.** The module currently accepts normalized inputs; it does not fetch CoinLore, Binance, Bybit or any other provider.
2. **Provider permission gate.** PR #121 and the provider audit record that Binance Spot/Futures, Bybit and Coinbase access should remain disabled pending written terms clarification for the hosted ChatGPT-assisted use. This branch does not bypass that gate or make provider calls.
3. **Catalogue scope.** The existing Top 10,000 snapshot is not the same as all assets in the global catalogue. The exact number of discovered, uniquely identified assets must be measured from the actual catalogue response; no 10,000+ coverage claim is made here.
4. **Venue coverage.** A first integration should discover active spot markets from one permitted venue, preserve venue identity, and never infer a tradable pair from a ticker symbol alone. Multi-venue support should follow only after each source is cleared and tested.
5. **Deep verification.** The shortlist must be passed to a bounded second stage that retrieves completed 1h, 4h and 6h candles from one venue, validates continuity/freshness, and uses a fresh same-venue trade before any conditional scenario is considered.
6. **Runtime verification.** GitHub Actions runner allocation has recently failed before job steps. The new tests are authored but are not claimed as executed or passed.

## Proposed staged delivery

- **Stage 1 — implemented on this branch:** Pure deterministic screening and exact accounting.
- **Stage 2 — next:** Add a provider-gated, read-only snapshot collector and API endpoint. Use the existing cached Top 10,000 snapshot only; do not trigger the 100-page refresh implicitly. Return a clear not-ready response when the snapshot is absent or stale.
- **Stage 3:** Confirm written provider permission and enable one venue only after explicit owner configuration. Fetch exchange market metadata and 24h tickers with bounded requests, cache and exact source timestamps.
- **Stage 4:** Deep-analyse only the strongest bounded shortlist (for example, 10–20), with 1h/4h/6h same-venue completed candles and fresh event-time trade checks.
- **Stage 5:** Publish an audit report containing discovered, identity-valid, pair-matched, stale, filtered, failed, eligible, deeply analysed and final-shortlist counts. Never label partial scans complete.

## Verification record

- Source files and existing Top 10,000/global-catalogue routes were inspected on GitHub `main`.
- Pure screening implementation and regression tests were committed to the feature branch.
- **Automated test execution: NOT VERIFIED.** No pytest result is claimed.
- **Live provider scan: NOT RUN.**
- **API endpoint integration: NOT IMPLEMENTED.**
- **Production deployment: NOT PERFORMED.**
- **Merge: NOT PERFORMED.**
- No paid service, subscription, secret, exchange account, order endpoint or automated trading capability was added.

## Safety decision

Keep this work in a draft pull request. Do not merge or deploy until exact-head tests run successfully, provider permissions are resolved, the live collector is independently audited, and the owner explicitly approves production deployment.
