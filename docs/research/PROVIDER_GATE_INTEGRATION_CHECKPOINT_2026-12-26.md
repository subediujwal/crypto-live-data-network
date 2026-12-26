# Provider gate integration checkpoint — 2026-12-26

## Branch

`integration/main-preserving-provider-gates`, based on current production `main`
commit `bebb6355be0e75ca32a111a3af92e9c910934be9`. Draft PR: #241.

The branch preserves the existing one-tap continuous scanner, stop control, cooldown UI,
failed-cycle pause, cooldown buffer, scan-job worker/store, and futures scan/backtest APIs.
No production deployment or Render configuration changes were made.

## Implemented on the integration branch

- Added `app/provider_data_use.py`; eight provider flags default to false and remain
  separate from network-connectivity flags.
- Guarded outbound HTTP transports for Binance Spot, Binance USD-M Futures, Bybit,
  Coinbase, Kraken, CoinLore, CoinGecko and CoinPaprika.
- Added adapter-entry clearance checks before cached returns as well as network calls.
- Guarded CoinLore MCP research before returning cached reports or making requests.
- Added API middleware for provider-backed endpoints and shared-cache routes. Multi-source
  routes require clearance for every possible provider. Stored scanner results require
  both Spot and Futures clearance because a scan result can belong to either scanner.
- Exposed provider clearance state separately from connectivity in
  `GET /api/v1/data-quality`.
- Added tests for default-deny behavior, zero outbound calls, cached-data blocking,
  multi-provider cache blocking, scanner-result blocking, and data-quality disclosure.
- Added `tests/conftest.py` so legacy tests explicitly use fake transports with clearance
  enabled; individual policy tests override the relevant flags to false.

## CI evidence

The earlier exact integration commit `fd1c956755d598b34f70356d59200703e161801b`
passed GitHub Actions:
- Backend: 657 passed, 6 skipped, 5 warnings.
- Coin-comparison regression suite: 53 passed.
- Frontend market-data suite and JavaScript syntax checks passed.
- Database migration workflow passed.

That CI run preceded the final route-map tightening and two additional policy tests. The
latest branch head must pass its own full CI before this work is considered verified.
Latest recorded head at this checkpoint: `06070a0770f261de3333dff99724e21d62bbccd8`.

## Still incomplete

- Confirm latest-head CI, not just earlier intermediate commits.
- Continue auditing all cached response paths and route-provider mappings.
- Reconcile hourly publisher retry/freshness changes against current main.
- Provider-specific written permission for this hosted ChatGPT-facing relay remains
  unresolved; all provider flags stay false. No provider endpoint was probed.
- Live production scanner remains unverified; prior Render evidence showed Binance 418
  and zero completed candles.

## Release status

Draft only. Do not merge or deploy until current-head CI is green, review is complete,
provider rights are resolved, and a permitted fresh market-data source can be verified.
