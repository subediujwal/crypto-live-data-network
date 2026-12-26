# Provider data-use policy

## Default-deny rule

Public API reachability, a working API key, a connectivity flag, and an existing
cache do **not** establish permission to fetch, process, store, host, or relay provider
data. This project exposes a public cloud-hosted website/API intended to supply ChatGPT
with market research; the terms review must cover that third-party/AI relay path.
Every provider has a separate data-use clearance flag. All flags default to `false`.

| Provider | Clearance environment variable |
|---|---|
| Binance Spot | `BINANCE_SPOT_DATA_USE_CLEARED` |
| Binance USD-M Futures | `BINANCE_USDM_FUTURES_DATA_USE_CLEARED` |
| Coinbase | `COINBASE_DATA_USE_CLEARED` |
| Bybit | `BYBIT_DATA_USE_CLEARED` |
| Kraken | `KRAKEN_DATA_USE_CLEARED` |
| CoinPaprika | `COINPAPRIKA_DATA_USE_CLEARED` |
| CoinLore | `COINLORE_DATA_USE_CLEARED` |
| CoinGecko Demo | `COINGECKO_DATA_USE_CLEARED` |

## Enforcement requirements

- Check clearance immediately before every outbound provider request, including background jobs.
- Check clearance before returning provider-backed cached data.
- Multi-provider routes and shared caches require clearance for every possible contributing provider.
- Policy blocks must identify the provider and must not silently fall back to another venue.
- Report clearance independently from network connectivity and data freshness.

## Operational restrictions

Do not enable provider flags or change Render production settings as part of this code
change. A flag may be enabled only after documented provider-specific permission for
this exact hosted, ChatGPT-facing use and explicit owner approval. A public endpoint is
not, by itself, permission to redistribute or relay its data to an AI service.

## Test isolation

Automated tests may explicitly enable flags for fake transports. Policy tests must set
the relevant flags to false and assert that no outbound transport call occurs.
