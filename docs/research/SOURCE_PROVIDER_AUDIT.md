# Market-data source provider audit

**Reviewed:** 2026-12-25  
**Scope:** Public market-data sources already used or considered by Crypto Live Data Network.  
**Policy:** No paid plans, subscriptions, keys, or provider changes are authorized by this review. Re-check provider terms before public/commercial release because terms and quotas can change.

## Executive decision

Do not replace the current providers solely to address the blank-directory incident. That incident was primarily a source-ingestion and frontend-state problem, not proof that CoinLore or CoinPaprika market data is inaccurate.

Keep the source roles separate:

- **Exchange-native market observations and candles:** use the exchange adapter for the venue being analyzed (Binance, Coinbase, Bybit, Kraken). Do not silently blend venues or relabel one venue's quote as another venue's price.
- **Global asset discovery and broad rankings:** use a market-data aggregator, with explicit source identity, provider timestamps, receipt timestamps, missing-field handling, and a clearly labelled fallback.
- **Research/profile sections:** retain section-level source, status, timestamp, cache metadata, and provider errors. A partially available profile must not be represented as a complete one.

## Official provider facts checked

### CoinLore

Official references:
- API v2 reference: https://api.coinlore.com/api/v2/docs/
- Provider API overview and usage guidance: https://dev.coinlore.com/cryptocurrency-data-api
- Provider public API information: https://www.coinlore.com/cryptocurrency-data-api

The current public documentation describes a keyless API with more than 15,000 assets. It says quote values are decimal strings, missing values may be null, and quote responses carry `meta.synced_at`. The provider describes no monthly request quota, asks clients to keep steady polling around one request per second and cache reused results, and asks for visible attribution. The provider also describes personal and commercial project use as permitted with attribution.

**Implication:** CoinLore is currently the best no-cost candidate in this project for broad catalogue/ranking coverage, subject to continued contract tests and fair-use pacing. Its free access is not an availability SLA. The current Top 10,000 adapter makes 100 sequential page requests per cold refresh, so a refresh takes about 100 seconds at one request per second and can span multiple provider snapshot timestamps.

### CoinPaprika

Official references:
- API pricing and plan comparison: https://coinpaprika.com/api/pricing
- API terms: https://coinpaprika.com/terms-api
- API FAQ: https://docs.coinpaprika.com/faq

The provider's current pricing page states that the keyless Free tier has 20,000 calls per month per IP, covers up to 2,000 assets, updates within 10 minutes, and is for personal use. Commercial use starts on a paid plan; customer-facing redistribution requires Enterprise licensing. The API terms require a visible “Powered by CoinPaprika” attribution.

**Implication:** The existing Top 100 adapter can remain useful for a personal/non-commercial experiment, but its licence scope must be reviewed before treating it as an acceptable source for a commercial or customer-facing public product. The previous repository documentation's “average five minutes” freshness statement is outdated against the current provider pricing page; use each response's `last_updated` and do not hard-code a freshness guarantee.

### CoinGecko (not currently wired into the main API)

Official reference:
- API pricing: https://www.coingecko.com/en/api/pricing

The current pricing page describes the Demo plan as 100 calls/minute and 10,000 calls/month. A free plan is not automatically a better fit: the project would need to validate the current licence, authentication, rate limits, freshness, asset coverage, and attribution requirements before adopting it. The existence of an adapter file alone does not mean the provider is configured or actively used by the FastAPI application.

## Current repository implementation facts

- `/api/v1/coins/top-market-cap`: CoinPaprika primary; on provider/data failure, a labelled CoinLore catalogue fallback is attempted. The fallback may return fewer than 100 rows. Both sources remain aggregated and `live_verified=false`.
- `/api/v1/coins/top-market-cap-10000`: CoinLore's v2 tickers endpoint, 100 sequential pages of 100. The complete snapshot is cached for five minutes only after validation. A background status endpoint exposes validated partial rows while loading or after a later-page failure; partial rows are never a complete 10,000-row snapshot.
- `/api/v1/coins`: CoinLore catalogue/search with batched quote lookup. Catalogue identity can remain available when quote fields are missing.
- Binance/Coinbase/Bybit/Kraken feeds are venue-specific. Aggregator values are not exchange-native trades or executable liquidity.
- `/api/v1/data-quality` describes configured sources but does not probe upstream connectivity; it must not be presented as a live health check.

## Risks and gaps to close before release

1. **Licence fit:** confirm whether the intended website remains a personal, non-commercial project. If it becomes commercial or redistributes CoinPaprika data to end users, the Free tier is not sufficient under the provider's published terms.
2. **Snapshot coherence:** a 100-page sequential CoinLore collection may cross provider update boundaries. The code change in PR #39 exposes page timestamps, collection bounds, and a consistency label; consumers must not treat a mixed-page result as one instant-in-time snapshot.
3. **Provider schema drift:** keep fixture tests for nulls, malformed rows, changed pagination metadata, invalid numeric values, missing timestamps, and HTTP 429/5xx responses.
4. **Freshness semantics:** compare source event/update time to service receipt time. Receipt time alone is never proof of current market data.
5. **Cross-source mismatch:** compare equivalent assets and quote currencies only after resolving stable provider asset IDs and mapping conventions. Never use symbol alone as a unique identity.
6. **Operational resilience:** in-process caches and background refreshes disappear on process restart/sleep. Do not claim durable history or continuous ingestion without persistent storage and an explicitly designed collector.
7. **Attribution:** confirm that the visible website includes the required provider credits for every source actually used.

## Recommended provider evaluation before any source replacement

Run a reproducible, no-cost comparison over a bounded sample (e.g. BTC, ETH, and a representative mix of mid/low-cap assets):

- Asset identity and stable-ID match rate.
- Ranking order and market-cap divergence at comparable timestamps.
- Quote completeness (price, market cap, volume, 24-hour change).
- Source timestamp age and cross-page timestamp spread.
- Pagination completeness, duplicates, missing IDs, and rank discontinuities.
- HTTP error/429 behavior and recovery after cooldown.
- Terms, attribution, and intended-use compatibility.
- Actual refresh cost under the provider's documented fair-use rules.

Record raw response metadata and test outcomes; do not save secrets or assume that one provider's ranking is ground truth.

## Decision

**No provider replacement is justified yet.** Keep CoinLore for the global catalogue/Top 10,000 role while strengthening provenance and regression tests. Keep CoinPaprika as a provisional Top 100 source only while the project use remains compatible with its Free-tier personal-use terms and attribution requirements. Before a customer-facing/commercial launch, resolve licensing first or select a provider whose terms explicitly fit the distribution model. Use exchange-native adapters for venue-specific trading observations.

This audit is based on the official pages linked above as reviewed on 2026-12-25. Re-check them before release.


## User's current project scope

The user confirmed on 2026-12-25 that the website is for personal research for now. The provisional no-cost source arrangement is therefore:

- Top 100: CoinPaprika Free as primary, with visible CoinLore fallback and provider-specific attribution.
- Top 10,000 and global catalogue/search: CoinLore, with fair-use pacing and attribution.
- Venue-native trades and candles: keep Binance/Coinbase/Bybit/Kraken observations distinct from aggregated provider quotes.

No paid migration or source replacement is currently justified. Revisit CoinPaprika licensing if the product becomes public/customer-facing or commercial, and re-check current provider terms before that change.

The CoinLore catalogue/search/fallback adapter has also been hardened to normalize optional quote metrics to finite numbers or null and to reject malformed timestamps/ranks without fabricating values. Latest changes are in draft PR #39; check the current branch-head CI before merge.


## Important deployment caveat — personal use vs public access

The user has confirmed that the project is for personal research, not a commercial product. That addresses the commercial-use question but does not, by itself, settle whether a publicly reachable Render website/API that displays CoinPaprika data to arbitrary visitors is within the Free licence. The current Render service has an allowlist of `0.0.0.0/0` (public internet access). CoinPaprika's current API terms grant a licence to develop/support a website or app, restrict further distribution of data, and its current licensing page says customer-facing redistribution requires Enterprise. The exact boundary between a personal project hosted publicly and redistribution to visitors should be confirmed with CoinPaprika before exposing its data publicly. Until clarified, do not describe personal-use intent as proof that unrestricted public display is licensed. Possible compliant paths to evaluate (no changes made): restrict the site/API to the owner for personal research, obtain written provider clarification, or use a source whose terms permit the intended public display.

Attribution is also a formal requirement: the current terms specify a prominently displayed, legible “Powered by CoinPaprika” credit, no smaller than font size 10, in a distinct color and fully visible. Verify the rendered CSS size/contrast and keep the link visible after data loads and during fallback.

Official terms reviewed 2026-12-25:
- https://coinpaprika.com/terms-api (license, limits, redistribution restrictions, attribution)
- https://coinpaprika.com/api/licensing (personal use vs customer-facing redistribution)
- https://coinpaprika.com/api/pricing (Free tier limits and update interval)


## Binance Spot market data — license and attribution review (2026-12-25)

The conditional signal endpoint and the Market Research & Signals page use Binance Spot public OHLCV and public recent-trade data. The Binance API Market Data Terms, version 1.0 updated 4 December 2026, state that covered datasets are provided under CC BY-NC-SA 4.0 for non-commercial use and that redistributed derivative work must credit Binance and retain the same license. Commercial use requires a separate written enterprise data license.

The signal workspace therefore now shows a visible attribution, links the official terms and CC BY-NC-SA 4.0, states that the project is not endorsed by Binance, and prohibits commercial/monetized use until written licensing permission is obtained. This attribution applies to the Binance market data and derived signal research, not automatically to website source code.

Official references:
- https://bin.bnbstatic.com/static/cms/cg08ou2ak0tn7mcplvfg/file/357e770240217327e18cb0709bffb5012253c00efaa7b52eb96add4d2fdb99c9.pdf
- https://creativecommons.org/licenses/by-nc-sa/4.0/

This summary is not legal advice. Recheck the provider terms before release or any change in usage. The website also uses CoinPaprika Free data for the Top 100 snapshot; its customer-facing redistribution scope remains a separate P0 release gate in the completion checklist.


## Global Coin Search browser integration and CORS — 2026-12-25

- API PR #85 merged as 094985a14ff4256ab362757a46ea6ae0f69b70df. CORS allows only the production static website origin and local Vite origin, GET/OPTIONS, no credentials, and exposes Retry-After. This is source-code state only; Render API has not yet been deployed with the change.
- API PR #86 merged as dd95723f86477ec732d48e53777a7cb34afffdb1. CoinLore numeric search uses exact /price/?ids=... lookup, checks that the returned object ID matches the requested ID, and keeps text search for names, symbols, slugs and contract addresses. Ambiguous ticker matches remain in provider order; unknown IDs/text return empty results.
- The separate New Research static website repository has Global Coin Search integration in PR #4. It queries GET /api/v1/coins on explicit search/browse actions and opens /asset/{coin_id} in a separate tab. The website PR exact-head CI passed npm test and npm run build.
- The website's compact Top 10 Futures overview is not a Top 10,000 directory. The Top 10,000 browser directory is retired in the API dashboard; the backend snapshot endpoint remains optional.
- API PR #85/#86 exact-head Actions attempts failed before runner allocation (runner_id=0, no steps). These are not passing tests and not evidence of a code-test failure. The API changes were manually reviewed; live API smoke tests remain required after deployment.
- Current Render API deployment remains on older commit b59541ace443f72e92504773c18f96427c7bc421, auto-deploy is disabled, and no production deploy has occurred. Confirm the Render workspace before operating on resources.


## CoinLore public-display terms reconciliation — 2026-12-25

A fresh review found a material ambiguity that must not be simplified to “free for commercial use”:

- CoinLore's current API page says its API is free for personal and commercial projects, explicitly including websites and research projects, and asks for visible attribution (“Data provided by CoinLore”).
- CoinLore's separate Terms of Service say copying, redistributing, or commercial use of CoinLore content is prohibited without express written consent.
- The API page does not clearly explain whether its API-specific website-use permission overrides or narrows the general Terms of Service restriction for public display of raw/derived market data.

**Decision:** keep CoinLore as a candidate for internal non-commercial research, but do not claim the public-facing Global Coin Search or public redistribution rights are fully cleared until CoinLore confirms in writing that the specific API fields and website display model are permitted under the API terms. Attribution alone does not resolve a conflicting redistribution restriction. Keep New-research PR #5 draft; do not merge/deploy the CoinLore-backed public search feature until the permission question is resolved or the public data exposure is removed.

Official references reviewed 2026-12-25:
- API use and website attribution: https://www.coinlore.com/cryptocurrency-data-api
- General Terms of Service, especially section 6: https://www.coinlore.com/terms-of-use

This is a conservative release gate, not a conclusion that the provider has denied the project permission. Request a written clarification from contact@coinlore.com before public launch.


## Binance API Market Data Terms — public hosting scope review (2026-12-25)

The current official Binance API Market Data Terms (version 1.0, updated 4 December 2026) describe Datasets made available through Binance developer documentation, including but not limited to Spot REST market-data endpoints, and explicitly include derived charts, models and analytical indicators. They grant a CC BY-NC-SA 4.0 non-commercial licence, require attribution and identical share-alike terms for redistributed derivative work, and exclude commercial use without a separate written enterprise licence.

The same terms expressly prohibit (among other things) compensated third-party signal distribution, commercial order generation, and licensing/selling/renting/leasing/hosting the Datasets or derivative real-time/historical data feeds. The terms' broad dataset scope appears relevant to Binance Futures research, but the document's example names Spot endpoints and does not expressly enumerate every USD-M Futures endpoint.

**Decision:** the project's non-commercial purpose aligns with the licence's non-commercial direction, but a publicly accessible website that hosts live market observations or derived feeds may raise a separate question under clause 4.3. Do not treat public hosting of the Futures dashboard/feed as fully cleared solely because it is non-monetized. Keep no-trading/no-third-party-order/no-compensation safeguards. Obtain written clarification from Binance data.licensing@binance.com on whether the project's specific public, non-commercial, read-only website and USD-M Futures REST datasets are permitted, and whether its displayed analysis must carry CC BY-NC-SA 4.0. Until clarified, treat public distribution as a release gate; internal non-commercial research remains the intended use.

Official source:
- Binance API Market Data Terms, version 1.0, updated 4 December 2026: https://bin.bnbstatic.com/static/cms/cg08ou2ak0tn7mcplvfg/file/357e770240217327e18cb0709bffb5012253c00efaa7b52eb96add4d2fdb99c9.pdf

This is a conservative interpretation note, not legal advice or a conclusion that Binance has denied permission.


## Additional provider-terms screening — 2026-12-25

Additional official terms were screened to avoid treating an unauthenticated or free endpoint as permission to host a public feed:

- **Coinbase Exchange Market Data:** the Market Data Terms limit use to the user/entity's personal or research purposes and say the data may not be used to build an application for other end users. The restrictions also prohibit redistribution/display/dissemination of market data and derived works to third parties outside the user's organization without express written consent. This is not cleared for the current public dashboard/API. Source: https://www.coinbase.com/legal/market_data (terms last updated 7 August 2026).
- **DefiLlama:** its Terms of Use prohibit mirroring materials on another server, reselling data/access without permission, and republishing data in any form without permission. The existence of an official public API is not itself a grant to mirror or republish its data. Do not use as a public-feed source without written permission. Source: https://defillama.com/terms (effective 24 June 2025).
- **CoinGecko:** its support article (updated 23 November 2026) says website/research-report display with attribution is permitted and describes free public API rate limits (30 requests/minute; 10/minute for /coins/list). However, its API Terms prohibit redistribution/syndication of API access, and its licensing guidance says reusable data/API access requires separately agreed redistribution rights; it also says free Demo/keyless use does not grant those custom rights. This may be suitable for attributed, display-only use within the applicable plan terms, but not a reusable public API feed or unrestricted AI data handoff without written confirmation. Sources: https://support.coingecko.com/articles/4315804955-can-i-use-coingecko-data-and-screenshots-for-your-website-book-etc ; https://www.coingecko.com/en/api_terms ; https://support.coingecko.com/articles/1043089972-what-are-the-differences-between-commercial-and-custom-licenses
- **CoinCap API v3:** current docs show a free tier of 500 credits/month and 5 requests/minute, require a bearer API key, and provide no websocket access on the free tier. Its Terms describe the no-subscription trial as limited and not intended for long-term use. No clear free, durable public redistribution grant was found in the reviewed documents. Do not migrate on this evidence alone. Sources: https://pro.coincap.io/api-docs ; https://coincap.io/terms-of-service?tab=terms
- **Kraken:** official docs confirm unauthenticated public market-data REST endpoints and historical OHLC/trade/book data, but this search did not establish a sufficiently clear redistribution licence. Treat as technically promising but licensing-unverified; do not infer rights from public endpoint availability. Sources: https://docs.kraken.com/exchange/guides/general/historical-data ; https://support.kraken.com/articles/360047543791-downloadable-historical-market-data-time-and-sales-

**Decision:** no provider in this screen is yet established as a free, long-term, public, reusable market-data feed for the current ChatGPT-facing website. CoinGecko may be a candidate for attributed display-only use, subject to its current plan terms, but the requested reusable AI/API feed is a different permission question. Keep public feed deployment blocked pending written rights or a deliberately private/internal architecture that is confirmed to comply with each provider's terms. Non-commercial intent does not override explicit no-redistribution/no-hosting restrictions.


## 2026-12-25 — CoinGecko adapter activation status

- The repository contains `app/exchanges/coingecko.py` and adapter tests, but active `app/main.py` does not import or instantiate `CoinGeckoAdapter`; the `GET /api/v1/coins` and asset profile routes remain backed by `CoinLoreAdapter`.
- The existing CoinGecko adapter requires `COINGECKO_DEMO_API_KEY` and raises an explicit configuration error if it is absent. No key has been supplied or added to Render, and no paid plan is authorized.
- Therefore the frontend must continue to label current global catalogue responses as CoinLore until a deliberate backend migration, free-key configuration with user authorization, provider-rights review, and exact-head tests are completed. Do not relabel the current CoinLore response as CoinGecko.
- CoinGecko's website-display guidance does not automatically authorize re-serving its API as a public JSON or ChatGPT feed; confirm the exact intended inference/data redistribution use before migration.

## 2026-12-25 — Current CoinGecko/CoinMarketCap rights clarification

A follow-up check of current official provider guidance confirms that a free endpoint or attribution is not equivalent to a reusable third-party AI data-feed licence:

- **CoinGecko:** its current licensing FAQ says public display with prominent attribution is distinct from redistribution. The standard commercial licence does not include redistribution/syndication, and free Demo/keyless API use does not grant the custom redistribution rights. Its AI guidance says the available AI integrations do not change the licensing rights and that current licences do not permit AI model training or public dataset creation. Do not assume that ChatGPT can receive the site's re-hosted API payload under a standard/free plan. Sources: https://support.coingecko.com/articles/1043089972-what-are-the-differences-between-commercial-and-custom-licenses ; https://www.coingecko.com/en/api_terms
- **CoinMarketCap Basic:** the current pricing FAQ advertises Basic as free and says its commercial licence covers data integrated into one product, provided the product's end users use it for personal, non-commercial purposes. The same page says the licence does not permit redistribution/resale as a standalone service or data-distribution product. The commercial terms likewise limit distribution to data embedded in the product and prohibit providing access to the content outside the licence. This may be relevant to an attributed website UI, but it does not establish permission to expose a reusable public JSON feed or supply a third-party AI service. Sources: https://coinmarketcap.com/api/pricing/ ; https://coinmarketcap.com/legal/pro-api-terms-commercial/
- **CoinMarketCap keyless public API:** official FAQ and guidance describe keyless endpoints as evaluation/prototyping access; production use should use an authenticated plan. The free Basic API key is owner-created and must be kept server-side. Sources: https://coinmarketcap.com/api/faq/ ; https://coinmarketcap.com/academy/article/coinmarketcap-api-no-api-key-first-request
- **Project implementation status:** the active feature branch feat/technical-hourly-data-integrity has migrated the website directory/profile routes to the CoinGecko adapter and removed automated CoinLore/CoinPaprika directory fallback. This is a code migration only, not a rights clearance or production deployment. The earlier note above stating the adapter was not active described the pre-migration state and is superseded by the branch changes recorded in docs/PROJECT_STEP_RECORD.md.
- **Decision:** do not promise that the current website provides ChatGPT with a legally cleared reusable live data feed. The website can be evaluated for attributed display under the applicable provider plan, but ChatGPT/third-party AI access requires explicit redistribution/inference rights or a private/internal architecture confirmed by the provider. No free provider reviewed so far clearly grants unrestricted public redistribution plus third-party AI feed rights. Do not add paid resources or silently bypass this restriction.

