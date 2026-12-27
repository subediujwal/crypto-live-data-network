# Provider data-use policy

## Default-deny rule

Public API reachability, a working API key, a connectivity flag, and an existing
cache do **not** establish permission to fetch, process, store, host, or relay provider
data. This project exposes a public cloud-hosted website/API intended to supply ChatGPT
with market research; the terms review must cover that third-party/AI relay path. Every provider has a separate data-use clearance flag. All flags default
to `false` and must remain false until the owner records the provider's actual
terms/permission for this specific public cloud-hosted website/API and ChatGPT-processing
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
| CoinGecko Demo | `COINGECKO_DATA_USE_CLEARED` |

## Enforcement

- The guarded HTTP transport checks clearance immediately before every outbound
  provider request. This also covers adapter calls made by background workers.
- Cache-bearing adapters check clearance before returning cached data, including
  CoinPaprika, CoinLore, CoinLore MCP, CoinGecko Demo and Binance USD-M Futures.
- API middleware blocks provider-specific routes before route handlers can
  return cached provider payloads.
- Multi-provider routes and shared caches require clearance for every provider
  that may contribute to the response. One cleared provider must not authorize a
  cache entry that may contain another provider's data.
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


## Source capability and rights review — 2026-12-26

This review is an engineering release gate, not legal advice. Public endpoints and
API documentation do not by themselves grant permission to host, relay, cache,
or expose data to ChatGPT. Until contradictory or incomplete terms are clarified
in writing, the provider flag remains false.

| Provider | Documented capability relevant to this project | Rights / deployment finding | Decision |
|---|---|---|---|
| Binance Spot / USD-M Futures | Exchange-specific market data and candles; the 418 incident is specific to Binance Spot. | Binance API Market Data Terms v1.0 (4 Dec 2026) grant a non-commercial licence, but section 4.3 restricts hosting Datasets or derivative real-time/historical feeds. Section 4.5 separately addresses redistributed derivative works. Whether this public cloud API and ChatGPT relay fit the permitted scope is unresolved. | Keep both flags false until written clarification for this exact hosting and AI-processing path. |
| Bybit | Exchange-specific Spot candles and recent trades are implemented in the branch. | Bybit's current excluded-jurisdictions page lists Singapore. The Render service has previously been reported as deployed in Singapore; a Bybit request from that runtime is therefore not approved. | Keep access and clearance flags false until the runtime is independently confirmed eligible. A Bybit feed is a separate venue, never Binance data or a Binance proxy. |
| Coinbase | Public candles and recent trades exist in the adapter. | Coinbase Market Data Terms restrict third-party distribution and AI-related use absent written approval, as recorded in the project issue audit. | Keep access and clearance flags false. |
| CoinPaprika Free | Aggregated market overview and daily OHLCV; Free plan is personal-use only. | CoinPaprika's pricing/licensing page says Enterprise is required to redistribute or share data through a product/API. Not a substitute for exchange-specific intraday futures candles. | Keep clearance false for this hosted ChatGPT-facing API. |
| CoinGecko Demo | Aggregated market data with a free demo quota. | Demo is for testing/exploration; its published licensing guidance distinguishes paid public display from separately licensed redistribution and AI uses. No suitable free redistribution right is established. | Not enabled or used as a fallback. |
| CoinLore | Aggregated prices, market rankings, daily OHLCV, and hourly/30-minute price observations (not intraday OHLCV candles). API page states free website/trading-tool/research use with attribution and documents AI/MCP integrations. | Its general Terms of Use section 6 separately prohibits copying/redistributing content without express written consent. The API-specific page and general terms are not sufficiently aligned to conclude that this project's public API may relay the data to ChatGPT. | Keep clearance false pending written clarification. If clarified, use only for labelled aggregate context, never as exchange-native futures candles/trades. |
| Kraken | Existing adapter is not currently a verified source for the complete candle + recent-trade contract required by the signal engine. | Rights and the full technical capability set have not been established in this review. | Keep clearance false. |

### CoinLore data-shape constraint

CoinLore documents daily OHLCV candles, plus hourly or 30-minute USD price observations
for the most recent 24 hours. Those intraday observations are individual prices, not
OHLCV candles. The scanner must not manufacture open/high/low/close/volume candles from
those points, combine them with another venue, or label aggregate USD observations as
Binance USD-M Futures data. They can only be considered separately labelled context
after the rights question is resolved.

### Binance 418 and cooldown disposition

- HTTP 418 is a Binance-specific IP restriction. Stop Binance requests and respect the
  applied cooldown; do not rotate IPs, proxy Binance through another provider, or retry
  Binance while the cooldown is active.
- The multi-timeframe route can request independently attributed Bybit Spot candles for
  remaining timeframes after a Binance 418 only when the Bybit access flag is enabled.
  The research-summary route is fail-closed after 418. Bybit is not approved from the
  reported Singapore Render runtime; the separate-provider fallback must remain disabled
  until both jurisdiction and provider data-use clearance are independently established.
- The Spot adapter maintains an in-process request gate and, when configured by the app,
  also reads/writes cooldown state in the SQLite scan-job store. The default store path is
  `data/scan_jobs.sqlite3`; this survives an application-process restart only if that file
  remains intact. Render Free's default filesystem is ephemeral, so cooldown state is not
  guaranteed across instance restart, spin-down, or redeploy. If an attached store cannot be
  read or is malformed, the adapter fails closed with HTTP 503; if the ephemeral database is
  recreated empty, a prior provider ban may no longer be represented. Do not claim durable
  platform-level persistence or add a paid dependency.
- Keep provider calls conservative and respect the current recorded cooldown. Do not weaken
  ban handling to improve apparent availability. A durable cross-instance cooldown store
  remains a release limitation until an owner-approved free-compatible storage design is
  available.

### Official references reviewed

- Binance API Market Data Terms (Version 1.0, last updated 4 December 2026):
  https://bin.bnbstatic.com/static/cms/cg08ou2ak0tn7mcplvfg/file/357e770240217327e18cb0709bffb5012253c00efaa7b52eb96add4d2fdb99c9.pdf
- Bybit Service Restricted Countries (last updated 16 October 2026):
  https://www.bybit.com/en/help-center/article/Service-Restricted-Countries
- CoinPaprika API pricing and licensing:
  https://coinpaprika.com/api
  https://coinpaprika.com/api/licensing
- CoinGecko API Terms and licensing guidance:
  https://www.coingecko.com/en/api_terms
  https://support.coingecko.com/articles/1043089972-what-are-the-differences-between-commercial-and-custom-licenses
- CoinLore API documentation and general Terms of Use:
  https://www.coinlore.com/cryptocurrency-data-api
  https://www.coinlore.com/terms-of-use

**Release decision:** no provider is presently approved by this review for a public,
ChatGPT-facing exchange-specific intraday trading feed. The scanner must return
unavailable / WAIT when it cannot obtain legally cleared, same-venue, fresh and complete
data. No source substitution is allowed merely to make a scan appear successful.


## Alternative exchange review — 2026-12-27

This is a source-selection and engineering review, not legal advice. It applies to the current hosted, ChatGPT-facing service and does not authorize provider access.

| Provider | Technical capability | Hosted-use / deployment finding | Decision |
|---|---|---|---|
| Bybit | Existing `app/exchanges/bybit.py` supports V5 Spot and linear/inverse ticker and candle categories; recent-trade freshness is currently implemented for Spot only. | The existing project review records Singapore as a restricted jurisdiction for Bybit and the Render service region as Singapore. A successful public endpoint response elsewhere would not prove that this Render runtime is eligible. | Keep both Bybit access and data-use clearance disabled pending independently verified runtime eligibility and written-use review. |
| OKX | Official API docs describe public Spot and derivatives tickers, trades, OHLCV candles, funding, open interest and instrument metadata. No OKX adapter or clearance flag currently exists in this repository. | OKX API Agreement §§1.8 and 9.4 defines publicly accessible endpoint responses as Market Data and restricts use to personal non-commercial trading/account management; publishing, displaying, redistributing or making data available to third parties requires prior written consent. Public unauthenticated endpoints are subject to the same restrictions. | Do not implement or enable an OKX hosted-feed adapter without written consent covering this project's hosted ChatGPT-facing use. |
| Kraken | Official documentation confirms public unauthenticated Spot and Derivatives market-data APIs, including Futures market-data endpoints. The repository currently has only a limited Spot ticker adapter, not a complete same-venue OHLCV + fresh-trade signal path. | Hosted redistribution/AI-processing rights have not been established. Kraken's public API documentation and endpoint reachability do not grant redistribution rights. The project's runtime/jurisdiction eligibility also requires review. | Retain as a research candidate only; no provider flag or production use until rights and technical completeness are verified. |

Official references reviewed:
- OKX API Agreement (Singapore): https://www.okx.com/en-sg/help/okx-api-agreement — §§1.8, 3.2(a), 9.2–9.4.
- Kraken Exchange API overview: https://docs.kraken.com/exchange/guides/overview — Spot and Derivatives public market-data surfaces.
- Kraken Derivatives REST reference: https://docs.kraken.com/exchange/api-reference/futures-rest — public market-data endpoints and Futures API surface.
- Bybit Service Restricted Countries: https://www.bybit.com/en/help-center/article/Service-Restricted-Countries — verify current list and runtime eligibility before any request.

No live API probe was performed from Render in this review. The web retrieval client could not directly retrieve the three raw exchange API URLs, which is not evidence that the APIs themselves are down. Render application logs showed scanner POST requests rejected with HTTP 451 after owner authentication; the application's default-deny policy prevents those requests from reaching upstream providers. Therefore none of Bybit, OKX, or Kraken is currently confirmed as a working source from this production runtime.

Do not add a provider merely to route around a Binance 403/418/429/451 response. Do not change provider clearance flags, connectivity switches, Render configuration, or production deployment to force a probe. If no provider is both technically reachable and explicitly cleared for this exact use, the scanner must return WAIT / UNAVAILABLE.


## Kraken terms follow-up — 2026-12-27

Official Kraken API documentation was reviewed after the initial alternative-provider inventory:

- Kraken's API introduction describes direct Spot and Futures market-data APIs and states that prior permission is required for certain uses, including non-personal commercial use of data from publicly accessible endpoints. It directs permission requests to `marketdata@kraken.com`: https://docs-legacy.kraken.com/api/docs/guides/global-intro/.
- Kraken's Global Terms §8 limits use of Kraken services and content to the user's own benefit and says prior permission is required for other purposes: https://www.kraken.com/legal/global-terms.
- Kraken's current Exchange API overview confirms distinct Spot and Derivatives engines and their public REST/WebSocket endpoints: https://docs.kraken.com/exchange/guides/overview.
- Kraken's protocol comparison recommends WebSocket for systematic low-latency market data and REST for snapshots / occasional updates: https://docs.kraken.com/exchange/guides/general/api-comparison.
- Kraken's WebSocket FAQ says public market-data feeds do not require authentication and documents heartbeats and subscription behavior: https://support.kraken.com/articles/360022326871-kraken-websocket-api-frequently-asked-questions.

**Interpretation for this project:** public unauthenticated endpoints are technically available, but that does not itself grant permission for this hosted, ChatGPT-facing application to collect, transform, display, or make market data available through the service. The exact proposed non-commercial use, hosting arrangement, audience/access model, derived analytics, and any data supplied to ChatGPT should be described to Kraken and clarified in writing before enabling the source. The docs do not establish that this particular use is automatically prohibited or automatically permitted; do not overstate either conclusion.

**Engineering decision:** Kraken remains the leading technical candidate because it exposes both Spot and Derivatives data. Do not make live requests from Render, add/enable an adapter, or change provider flags until the owner has written confirmation or an applicable license. No request was made to Kraken and no production setting changed in this review.


## Free aggregator licensing review — 2026-12-27

Two additional candidates were checked because the owner requires a free-only solution:

### CoinPaprika
- Official licensing page distinguishes personal Keyless use, internal company use on Starter–Ultimate plans, and customer-facing redistribution under Enterprise only: https://coinpaprika.com/api/licensing.
- Its API Terms §3.6 grants a royalty-free Free-plan license to develop, test, support and integrate an application, but §3.7 restricts copying/derivative works/further distribution beyond the permitted scope; §3.9 requires prominent “Powered by CoinPaprika” attribution: https://coinpaprika.com/terms-api.
- Decision: not approved as a public/customer-facing feed on the free plan. A private, owner-only internal integration may be within a different scope, but obtain written confirmation before treating it as cleared for the hosted ChatGPT-facing deployment.

### CoinGecko
- Its current licensing guidance says the free Demo/keyless API does not include commercial rights for a product; public display with attribution is included in paid self-serve plans. Redistribution/syndication requires a custom license, and AI integrations do not change underlying license rights: https://support.coingecko.com/articles/1043089972-what-are-the-differences-between-commercial-and-custom-licenses.
- Decision: not compatible with the project's free-only requirement for public product display or reusable data distribution. Do not add or enable it as a workaround.

### Result
No newly reviewed aggregator supplies a clearly compatible, free, public hosted redistribution license for this project's intended use. Do not confuse permission to call an API for personal exploration or development with permission to publish its data through a hosted application or expose it to downstream AI consumers. Continue to prefer written provider clarification or a genuinely permissive source whose license explicitly covers the exact delivery model. No code, provider flag, live request, or deployment was changed.
