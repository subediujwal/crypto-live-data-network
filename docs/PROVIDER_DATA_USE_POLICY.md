# Provider data-use enforcement policy

**Default:** deny all provider data access and cached provider payloads until an explicit per-provider owner-attestation flag is enabled. This is a technical guard, not legal advice or proof of permission.

## Why this exists

The `/api/v1/data-quality` endpoint previously disclosed that provider data-use clearance was not verified, but the adapters could still make requests or serve cached data. A disclosure field is not an enforcement control. The default-deny policy now runs at adapter boundaries and blocks both network requests and cached provider payloads.

## Required environment flags

All flags default to `false`. Connectivity flags (for example `BINANCE_DATA_ACCESS_ENABLED`) are separate and cannot override these data-use gates.

| Provider | Required flag |
|---|---|
| Binance Spot | `BINANCE_SPOT_DATA_USE_CLEARED` |
| Binance USD-M Futures | `BINANCE_USDM_FUTURES_DATA_USE_CLEARED` |
| Coinbase | `COINBASE_DATA_USE_CLEARED` |
| Bybit | `BYBIT_DATA_USE_CLEARED` |
| Kraken | `KRAKEN_DATA_USE_CLEARED` |
| CoinPaprika | `COINPAPRIKA_DATA_USE_CLEARED` |
| CoinLore / CoinLore MCP | `COINLORE_DATA_USE_CLEARED` |
| CoinGecko adapter (not currently wired into dashboard routes) | `COINGECKO_DATA_USE_CLEARED` |

## Enforcement behavior

- Adapter methods check the relevant flag before any upstream request.
- Methods that can return cached provider content check the flag before cache access.
- CoinLore partial-refresh status hides partial provider payloads when clearance is disabled.
- CoinLore MCP calls use the same CoinLore gate.
- An uncleared provider produces HTTP 451 with `data_use_gate=blocked`, `provider_request_made=false`, and `upstream_status=null`.
- A genuine upstream HTTP 451 remains distinguishable: `data_use_gate=passed` and `upstream_status=451`. Do not conflate a local policy block with an exchange's actual regional restriction.
- `GET /api/v1/data-quality` reports each gate, its environment flag, whether it is enabled, and that the setting is only an owner attestation.

## Owner attestation and deployment

Setting a flag to `true` is an owner attestation that the precise provider terms permit the intended use. The application does not verify a contract, license, written permission, jurisdiction, or third-party processing rights. Public endpoint availability is not permission.

Before enabling any flag, document the provider's current terms for:
1. private personal use;
2. cloud hosting and storage;
3. sharing the resulting data with ChatGPT/OpenAI for analysis;
4. caching and retention;
5. any display or redistribution to another person.

Do not set production flags or change Render settings without explicit owner approval. Never put secrets or access tokens in chat or Git.

## Verification

- Default-deny tests cover all providers, including optional CoinGecko.
- Tests verify that no fake HTTP transport is called while clearance is absent.
- Tests verify cached CoinPaprika, CoinLore and CoinGecko payloads are not returned.
- Tests verify CoinLore partial-refresh data is not leaked.
- API tests verify HTTP 451 policy responses and that fallback providers are not queried to bypass an uncleared provider.
- Real upstream HTTP 451 tests continue to preserve upstream provenance.
- CI on code head `dffd61c84c3be329e2ad25a1662009bb33b8728e`: 678 backend passed, 6 skipped, 5 warnings; 53 coin-comparison regressions passed; 47 frontend tests passed; JS syntax passed. PostgreSQL migration/outage/concurrency workflow passed.

No production environment variable, provider flag, secret, deployment, or live exchange request was changed/performed.


## Latest verification update

- Cached Binance Spot universe and USD-M Futures research payloads are now explicitly covered by default-deny tests, in addition to CoinPaprika, CoinLore and CoinGecko caches.
- Exact code head `be6b21cd92efb3360132bfd787506a92a19ab5be`: 679 backend passed, 6 skipped, 5 warnings; 53 coin-comparison; 47 frontend; JS syntax passed.
