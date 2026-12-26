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
