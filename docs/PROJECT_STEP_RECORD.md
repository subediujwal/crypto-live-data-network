# Project Step Record — Futures Scanner

## 2026-12-26 implementation checkpoint
- Created `feat/usdm-futures-signal-scanner` from main `802f50e5923f5882a9568757e773f29e1a519a8c`.
- Added a USD-M market scanner module, scan API route, strict request budget and bounded-concurrency support in the existing Futures adapter.
- Added scanner and API regression tests.
- Homepage integration and exact-head CI verification remain outstanding.
- No merge, production deployment, visibility change or provider-permission change was performed.

## 2026-12-26 — API integration and CI correction
- Registered `GET /api/v1/signals/binance-futures/scan` after the first CI run found the route insertion had not matched.
- Split trend, momentum and relative-volume score components to avoid double-counting one direction field.
- Distinguished provider-level UNAVAILABLE from candle-validation INSUFFICIENT_DATA.
- Scoped cached responses to the requested scan limit and exposed ticker timestamp age in the homepage.
- Commit `b024367db51e1fadbfcc92c4cd3cfa74424fd413` passed CI: 362 backend tests, frontend syntax and frontend market-data regressions.
- Additional end-to-end mocked scan, cache and restriction tests are being added; no real Binance scan or production deployment has been verified.
