# Market-Universe Scanner Hardening Audit — 2026-12-26

**Repository:** `subediujwal/crypto-live-data-network`  
**Base implementation:** `feat/market-universe-screening` (parent PR #132)  
**Hardening branch:** `feat/market-universe-hardening`  
**Production state:** unchanged; no merge or deployment  
**Scope:** harden asset accounting, cap the selected universe at 10,000, and tighten venue identity eligibility.

## Executive result

**PARTIAL IMPLEMENTATION — NOT A COMPLETE SCANNER AND NOT LIVE-READY.**

This change builds on the existing first-pass spot-universe screening work in draft PR #132. It does not claim that 10,000 assets have been scanned, that market data is live-verified, or that a BUY/SELL signal has been generated.

The current code path consists of:
1. CoinLore's lightweight global asset identity catalogue (`/assets/`) with provider-ID de-duplication and identity-only metadata.
2. Deterministic selection of no more than 10,000 entries, ordered by provider rank and stable provider ID.
3. One Binance Spot market catalogue and one bulk 24-hour ticker response, behind private-mode and two disabled-by-default provider gates.
4. Deterministic first-pass liquidity screening that requires a unique asset symbol, a confirmed `TRADING` market, explicit `isSpotTradingAllowed=true`, a fresh service-receipt timestamp, and valid venue-specific ticker fields.

The result remains a **liquidity shortlist only**. Binance's bulk 24-hour ticker does not provide a latest-trade event timestamp for each asset, so it is not a final-verified observation and cannot authorize a signal.

## Changes in this hardening slice

### Catalogue accounting and cache correctness

- Preserve raw row count, invalid identity row count, and duplicate provider-ID count beside the cached CoinLore catalogue.
- Return the same quality counts on cache hits instead of silently resetting invalid/duplicate counts to zero.
- Preserve the count metadata when the existing directory endpoint populates the shared catalogue cache.
- Refuse a scan when complete quality-count metadata is unavailable rather than fabricate zero counts.

### Universe limit and identity quality

- Add a configurable `universe_limit` query parameter constrained to 1–10,000.
- Select ranked assets by ascending provider rank, with provider ID as deterministic tie-breaker; unranked assets follow ranked assets and are ordered by provider ID.
- Report discovered, selected, screened, truncated, ranked-selected and unranked-selected counts separately.
- Count malformed identity rows in the pure screening function.
- Require explicit `isSpotTradingAllowed=true`; missing or ambiguous permission metadata is excluded.
- Remove the incorrect hard-coded claim that every market-cap observation originated from the CoinLore Top 10,000 feed. Market-cap provenance is now emitted only when the input asset record supplies provenance.

### Tests authored

Regression tests were added for:
- CoinLore raw/valid/invalid/duplicate counts on fresh and cached catalogue reads.
- Cache metadata preservation when the existing directory API populates the shared cache.
- The 10,000-asset universe cap and deterministic provider-rank ordering.
- Stable tie-breaking and ordering of unranked assets.
- Invalid universe-limit values.
- Missing Spot permission being excluded.
- Market-cap provenance not being invented.
- Invalid asset identity rows being counted.
- Route-level truncation/accounting for a catalogue containing 10,002 identities.

**These tests are authored but have not been executed in this environment.** No passing test result is claimed.

## Actual coverage and scan accounting

| Acceptance measure | Verified result in this audit |
|---|---:|
| Live CoinLore assets discovered | **Not run** |
| Live Binance markets retrieved | **Not run** |
| Live ticker rows retrieved | **Not run** |
| Live assets screened | **Not run** |
| Live data-validated assets | **0 verified** |
| Technical-analysis candidates | **0 verified** |
| Deeply analysed candidates | **0 verified** |
| Final independently verified candidates | **0 verified** |
| BUY / SELL / HOLD signals from this scanner | **0** |

The test fixture includes 10,002 synthetic catalogue identities to verify that the selection helper truncates to 10,000. This is a mocked regression scenario, **not evidence of 10,002 real assets being discovered or scanned**.

The scanner route has not been called against live providers during this work. Both `BINANCE_DATA_ACCESS_ENABLED` and `UNIVERSE_SCAN_BINANCE_ENABLED` remain false by default; private mode is also required. No provider credentials or trading endpoints were added.

## Provider permission and free-source review

### CoinLore

- API FAQ: https://dev.coinlore.com/cryptocurrency-data-api
- Terms of Use: https://www.coinlore.com/terms-of-use
- API v2 documentation: https://dev.coinlore.com/cryptocurrency-data-api

The API FAQ describes free personal and commercial API use with attribution. CoinLore's current website Terms of Use say commercial use of site content is prohibited without express written consent. This discrepancy is unresolved. The code therefore preserves CoinLore attribution and does not treat public availability as legal clearance for every hosted, commercial, redistribution, or derived-data use. Obtain written clarification before widening public/commercial usage.

### Binance

- Official Market Data Terms (last updated December 4, 2026): https://www.binance.com/en/terms-market-data

The official terms were last updated December 4, 2026. They permit specified non-commercial research and personal own-funds use, but do not grant a general right to host a commercial customer-facing service or distribute datasets, derived feeds, research outputs or signals to third parties. Whether this hosted scanner's use is permitted must be confirmed directly with Binance. Until that is resolved, the two Binance scanner flags remain disabled. No attempt is made to bypass HTTP 403/418/429/451 access or rate restrictions.

### Source semantics

- CoinLore `/assets/` supplies identity metadata; its catalogue receipt time is not a price-event timestamp.
- Binance `exchangeInfo` establishes exchange-reported market status and permissions, not market freshness.
- Binance bulk `ticker/24hr` provides rolling 24-hour statistics, not a per-asset latest-trade event time.
- Aggregated market cap, where present, is separate from exchange-specific quote volume.
- A future deep-analysis stage must obtain complete, closed 1h, 4h and daily candles and a fresh event-time observation from the same venue before signal eligibility.

## Remaining requirements — not implemented by this slice

1. A persistent scan-job and scan-history model containing scan ID, timestamps, provider counts, progress, failures, retries, completion status and exact observation references.
2. A durable asynchronous worker/job queue, bounded concurrency, interruption recovery and cross-process duplicate-job protection. Current in-process caches/locks do not provide multi-instance coordination.
3. A verified-observation store with source timestamp, receipt timestamp, data age, market identity, validation status, missing fields and immutable evidence references.
4. A technical-analysis stage for shortlisted assets: RSI, MACD, EMA 20/50/200, ATR, volume context, support/resistance, trend, momentum and volatility.
5. Separate 1h, 4h and daily completeness/finality/continuity checks and agreement scoring.
6. A transparent multi-factor ranking stage including data-quality weighting; the current ranking is venue 24-hour quote volume, then market cap, then symbol.
7. Deep analysis of only the strongest 10–20 candidates and independent final verification of 3–5 candidates with same-venue latest-trade observations.
8. Evidence-linked BUY/SELL/HOLD signal records, reproducible confidence calibration, justified entry/risk levels, invalidation and expiry rules. Until this exists and data passes final checks, this scanner emits no signal.
9. Persistent dashboard integration for scan progress, exact counts, health, filters, candidate evidence and signal history. This hardening slice changes the existing API contract and README only; it does not add a scanner dashboard.
10. Provider permission confirmation, live read-only verification, load testing and a full security/performance review.

## Verification and release gate

- Source review was performed against the parent scanner branch and the child hardening branch.
- New tests are present in `tests/test_coinlore_adapter.py`, `tests/test_universe_scanner.py` and `tests/test_app_features.py`.
- GitHub Actions on the parent implementation SHA `c6b5976e3f64ac782c3a3c7e6591107c725b1e72` failed before runner allocation: jobs reported `runner_id=0`, no runner name and `steps=[]`. That is a CI runner failure, not a code-test failure; tests did not execute.
- The hardening branch's exact-head CI status must be checked after this branch is pushed / the draft PR is created. No local pytest execution is claimed.
- No live provider scan, merge, production deployment, paid service, subscription, secret, exchange account, order endpoint or automated trading was used or added.

## Decision

Keep the changes in a draft pull request stacked on PR #132. Do not merge or deploy. The full master mission remains **incomplete** until the missing asynchronous persistence, technical-analysis, multi-timeframe verification, ranking, deep analysis, signal evidence, dashboard, test execution and provider permission gates are implemented and independently verified.
