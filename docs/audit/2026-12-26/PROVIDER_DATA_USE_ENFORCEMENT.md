# Provider data-use enforcement implementation audit

Date: 2026-12-26
Branch: fix/provider-data-use-enforcement-20261226
Verified code head: dffd61c84c3be329e2ad25a1662009bb33b8728e

## Finding

The data-quality endpoint disclosed provider-use statuses, but the status was not a technical block. Static review found provider adapters could still make requests and serve cached payloads for providers whose cloud/ChatGPT processing rights were not verified.

## Fix

- Added centralized `app/provider_data_use.py` with explicit per-provider environment flags, all default false.
- Added adapter-level guards for Binance Spot, Binance USD-M Futures, Coinbase, Bybit, Kraken, CoinPaprika, CoinLore, CoinLore MCP, and the optional CoinGecko adapter.
- Gates execute before network requests and before cached provider data is returned. CoinLore refresh-status responses suppress partial payloads when clearance is absent.
- Added `provider_data_use_gates` to `/api/v1/data-quality`, including flag names, enabled state, default, and owner-attestation caveat.
- Local policy blocks return HTTP 451 with `data_use_gate=blocked`, `provider_request_made=false`, and no upstream status. Genuine upstream HTTP 451 remains distinguishable and preserves the original upstream status.
- CoinPaprika policy blocks do not fall back to CoinLore, preventing one uncleared provider from being bypassed by another.
- Added global provider-specific exception handlers for CoinLore and CoinPaprika policy failures.

## Regression coverage

- All eight providers are default-deny and invoke no fake HTTP transport while uncleared.
- Cached CoinPaprika, CoinLore and CoinGecko data are not served.
- CoinLore partial refresh data is not returned while uncleared.
- Data-quality reports every gate and distinguishes connectivity from data-use clearance.
- Bybit and CoinLore API routes return 451 with no provider call.
- CoinPaprika returns 451 without querying the CoinLore fallback.
- Existing genuine upstream HTTP 451 tests continue to pass after distinguishing local policy blocks from upstream restrictions.

## Verification

Exact code head `dffd61c84c3be329e2ad25a1662009bb33b8728e`:
- GitHub Actions Tests run `51971934422`: 678 backend passed, 6 skipped, 5 warnings; 53 coin-comparison tests passed; 47 frontend tests passed; JavaScript syntax passed.
- PostgreSQL scan-job migrations run `51971934209`: passed migration application, SQLite/PostgreSQL outage and concurrency tests, schema constraints and idempotent rerun.

Initial test attempts exposed two genuine integration issues:
1. Test fixture omitted the optional CoinGecko flag from the default-deny reset, so one test inherited the test-only enabled value. Added it to the explicit reset.
2. A first implementation classified every HTTP 451 as a local policy block, breaking existing tests that preserve genuine upstream Binance 451 provenance. The policy exception now carries an explicit `data_use_gate_blocked` marker; genuine upstream 451 remains reported as upstream.

## Limits

- Flags are owner attestations, not legal verification.
- All new flags remain false by default; no Render values were changed.
- No live provider request was made to verify these flags.
- Provider terms must still be reviewed for personal cloud use and third-party ChatGPT/OpenAI processing.
- No merge or production deployment was performed.


## Latest exact-head verification update

Added cached Binance Spot universe and Futures research denial tests. Exact code head `be6b21cd92efb3360132bfd787506a92a19ab5be`: 679 backend passed, 6 skipped, 5 warnings; 53 coin-comparison; 47 frontend; JS syntax passed. PostgreSQL migrations/outage/concurrency workflow passed on prior code head; no schema code changed in this test-only follow-up.
