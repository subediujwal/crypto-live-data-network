# Provider data-use policy

## Default-deny rule

Public API reachability, a working API key, a connectivity flag, and an existing
cache do **not** establish permission to fetch, process, store, or relay provider
data. Every provider has a separate data-use clearance flag. All flags default
to `false` and must remain false until the owner records the provider's actual
terms/permission for this specific private cloud-hosted and ChatGPT-processing
use case.

| Provider | Clearance environment variable |
|---|---|
| Binance Spot | `BINANCE_SPOT_DATA_USE_CLEARED` |
| Binance USD-M Futures | `BINANCE_USDM_FUTURES_DATA_USE_CLEARED` |
| Coinbase | `COINBASE_DATA_USE_CLEARED` |
| Bybit | `BYBIT_DATA_USE_CLEARED` |
| Kraken | `KRAKEN_DATA_USE_CLEARED` |
| CoinPaprika | `COINPAPRIKA_DATA_USE_CLEARED` |
| CoinLore | `COINLORE_DATA_USE_CLEARED` |

## Enforcement

- The guarded HTTP transport checks clearance immediately before every outbound
  provider request. This also covers adapter calls made by background workers.
- API middleware blocks provider-specific routes before route handlers can
  return cached provider payloads.
- Multi-provider research routes are allowed only when at least one eligible
  provider is cleared; each adapter independently blocks uncleared sources.
- Policy blocks return HTTP 451 with `data_status=blocked_by_policy` and
  `upstream_request_made=false`.
- `GET /api/v1/data-quality` reports the enforcement status and each flag
  separately from connectivity status.
- Binance USD-M Futures retains its existing clearance requirement and now
  also checks the guarded transport.

## Operational restrictions

Do not enable any provider flag or change Render production settings as part of
this code change. A flag may be enabled only after a documented provider-terms
review and explicit owner approval. Never treat the fact that an endpoint is
public as permission to redistribute or provide data to an AI service.

## Tests

The shared test fixture enables provider flags only for legacy fake-transport
tests. Policy tests explicitly set flags to false and verify zero outbound
transport calls and blocked cache/API responses.
