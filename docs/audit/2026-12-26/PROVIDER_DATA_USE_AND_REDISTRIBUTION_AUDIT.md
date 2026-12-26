# Provider-use and redistribution audit — 2026-12-26

## Scope

This is a technical product-risk review of the project's intended architecture: collect exchange market data on a cloud-hosted API, persist/cache some observations, expose research endpoints to the owner's website and potentially ChatGPT, and use those results for the owner's personal trading research. It is not legal advice.

## Binance API Market Data Terms

Official terms: https://bin.bnbstatic.com/static/cms/cg08ou2ak0tn7mcplvfg/file/357e770240217327e18cb0709bffb5012253c00efaa7b52eb96add4d2fdb99c9.pdf

Version 1.0, last updated 4 December 2026.

Material points:
- Scope includes public trading records, market data and datasets made available through Binance developer docs/endpoints.
- The terms govern data derived from, calculated with or extracted from those datasets, including charts, models and derivative indicators.
- Data is under CC BY-NC-SA 4.0 except where designated otherwise.
- Non-commercial research uses are listed, but terms prohibit hosting, repackaging, reselling or commercially exploiting datasets or derivative real-time/historical feeds.
- Redistributed derivative works must provide attribution and remain under identical CC BY-NC-SA 4.0 terms.
- Users must follow posted rate limits and automated access guidelines; scraping/continuous automated queries intended to circumvent restrictions or impair service are prohibited.
- Binance disclaims guarantees of accuracy, completeness, timeliness and uninterrupted availability.

## Binance Vision Dataset Terms are separate

Official terms: https://github.com/binance/binance-public-data/blob/master/TERMS_AND_CONDITIONS.md

Version 1.1, last updated 21 December 2026. These terms apply to Binance Vision datasets. They separately clarify own-account personal trading permissions and restrictions on providing datasets/research results to third parties. Do not assume the Vision dataset terms and API Market Data Terms are interchangeable or that a clause in one automatically grants rights under the other.

## Bybit API Terms

Official terms: https://www.bybit.com/common-static/compliance/legal/BYBIT/df1923006718fbba8ba70d7d762b9866.pdf

The API Terms define Service Data and prohibit repackaging/reselling API or Service Data, as well as commercial exploitation. API use is licensed on a limited, revocable, non-exclusive, non-transferable basis. A public unauthenticated endpoint is not by itself a grant to host or relay the resulting data to other services.

## Impact on this project

The project's non-commercial and personal purpose is relevant but does not, by itself, resolve whether the cloud-hosted service may:
1. fetch and cache exchange data server-side;
2. expose raw candles/trades or derived real-time indicators through its own API;
3. pass those results to a separate ChatGPT workspace/service for analysis; and
4. retain scan results or historical snapshots.

The current architecture may look like hosting or redistribution even if access is private and no money changes hands. Exact scope may depend on the specific endpoint/product, provider entity, user jurisdiction, access pattern and whether the external AI is acting solely as the owner's processor. Obtain provider clarification or legal review before enabling data-use gates. Do not claim the terms definitively prohibit this personal setup; they create a material ambiguity.

## Safe engineering posture

- Keep BINANCE_DATA_ACCESS_ENABLED, UNIVERSE_SCAN_BINANCE_ENABLED, BINANCE_USDM_FUTURES_SCAN_ENABLED, BINANCE_USDM_FUTURES_DATA_USE_CLEARED and Bybit provider gates disabled until permission is established.
- Do not make live exchange requests for this audit.
- Do not build an anonymous/public data relay.
- Prefer an owner-controlled client-side connection or user-supplied data flow if that avoids server-side hosting/redistribution and is permitted by the provider.
- If permission is confirmed, record provider, product/endpoint, permitted purpose, retention/cache limits, attribution, rate limits and downstream processing restrictions in an explicit provider policy manifest and enforce it in code.
- Preserve source timestamp, received timestamp, age, staleness, quality and provenance on every result.

## Verification

No provider requests were made. No environment values or provider flags were changed. No production deployment occurred.


## Additional provider terms — Coinbase, CoinPaprika and CoinLore (checked 2026-12-26)

### Coinbase Exchange Market Data
- Official developer docs say Exchange market-data APIs are public, but API access is subject to Coinbase Market Data Terms: https://docs.cdp.coinbase.com/exchange/introduction/welcome
- Official terms currently served at https://www.coinbase.com/en-nl/legal/market_data (the page displayed a last-updated date of 6 February 2023 during this check). Sections 2-3 limit use to the user's personal/research purposes and prohibit redistribution, display or dissemination of Market Data or derived works to third parties outside the user's organization without prior express written consent. Section 5 allows Coinbase to withdraw/suspend access; Section 8 disclaims accuracy/timeliness/availability guarantees.
- Consequence: Coinbase being a public endpoint does not itself authorize forwarding its candles/trades/derived reports through a public API or to third-party services. Keep Coinbase data inside a genuinely single-user private workflow unless Coinbase confirms the ChatGPT-processing path is allowed.

### CoinPaprika
- Current official licensing page: https://coinpaprika.com/api/licensing . It distinguishes Keyless Free as personal use, paid tiers as internal commercial use, and Enterprise as the only plan allowing redistribution/sharing with a dedicated contract. Current official API page also says Free is personal use and data shown to customers or streamed requires Enterprise: https://coinpaprika.com/api .
- Consequence: do not use CoinPaprika Free as a hosted customer/third-party feed. The existing project currently describes CoinPaprika as its Top 100 aggregator; that use must remain personal/internal and not be exposed as a public redistribution feature unless the applicable terms expressly permit it.

### CoinLore
- Current API product page: https://www.coinlore.com/cryptocurrency-data-api says free API may be used for personal and commercial projects, including websites, trading tools and research, with visible attribution and steady polling around one request per second.
- General Terms of Use: https://www.coinlore.com/terms-of-use (last updated 21 December 2025) separately state that copying/redistributing content is prohibited without express written consent and prohibit automated bots, data mining or scraping.
- Consequence: the API product page and broad website terms appear to leave an unresolved scope conflict about programmatic caching/relaying API data and automated cloud polling. Ask CoinLore for written clarification for this exact API + private ChatGPT research workflow; do not assume the marketing FAQ overrides general terms.

### Cross-provider conclusion
- No provider reviewed so far grants a clearly unambiguous blanket right for a cloud-hosted API to relay raw market data and derived research to ChatGPT or other third parties under a free personal tier.
- A defensible architecture should be single-owner/private, avoid public endpoints for raw provider data, avoid third-party distribution, preserve required attribution, obey request budgets and retention/cache rules, and keep provider-specific flags disabled until the exact processing path is confirmed. This is a conservative engineering control, not a legal conclusion.
- No provider requests or environment changes were made in this terms review.


## Application-level enforcement visibility

The feature branch now makes data-use clearance a separate first-class API field rather than inferring permission from connectivity:
- Root data_use_status=not_cleared and data_use_message state that cloud hosting/relaying and ChatGPT/third-party processing have not been verified.
- Per-provider values: Binance Spot/Futures, Coinbase and Bybit not_cleared; CoinPaprika personal_use_only_no_redistribution; CoinLore clarification_required; Kraken not_reviewed.
- Homepage platform status card displays both the data-use message and provider connectivity note.
- This is disclosure, not an enforcement bypass. Provider-specific request flags remain separately gated; no provider flags were changed; deployed values were not read or verified.

Verification on exact branch head a1bf4df97344da02e97d6b25d226d8039c7438e7: Actions Tests 51969452732 passed (669 backend tests, 6 skipped; 53 coin-comparison; frontend regression and JS syntax steps); Futures integration 51969452676 passed (57 focused tests plus full backend); PostgreSQL migration 51969452686 passed (51 checks). No live provider requests or deployment.


## Addendum — application enforcement gap (2026-12-26)

The newly added `/api/v1/data-quality` data-use statuses are informational only. A static route audit found direct adapter calls remain reachable for CoinLore directory/profile/refresh, CoinPaprika Top 100, Bybit ticker, Kraken ticker, Coinbase trade/candles and Binance Spot price/candles. The Binance connectivity flags do not constitute a complete legal/data-use gate. The reviewed Futures scan route is the only path with a separate `BINANCE_USDM_FUTURES_DATA_USE_CLEARED` clearance check.

This means `data_use_status=not_cleared` must not be interpreted as a technical block. An endpoint can still attempt an upstream call when invoked, and a cache may still serve previously obtained provider content. No live requests were made during this audit. Follow-up issue #239 tracks default-deny per-provider enforcement at both network and API/cache response boundaries, separate from connectivity controls. Until that is implemented, keep the application private and do not expose these provider-backed endpoints as a public data relay.
