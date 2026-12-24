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

- `/api/v1/coins/top-market-cap`: CoinLore `/tickers/` first page, exactly 100 market-cap-ranked rows when the provider response passes rank/identity/timestamp validation. One page only; separate five-minute preview cache; shares the adapter's paced request lock with the optional Top 10,000 refresh. Aggregated and `live_verified=false`.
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

**Decision (2026-12-25 follow-up): CoinLore is the only active aggregated market-data provider in the FastAPI application.** The Top 100 endpoint now uses the first 100 market-cap-ranked CoinLore tickers, and the global catalogue/search and optional backend Top 10,000 snapshot also use CoinLore. CoinPaprika Free is no longer imported or called by app.main; its adapter and tests remain as inactive historical code only. This avoids exposing a personal-use-only provider feed on the publicly reachable dashboard without paying for an Enterprise licence. Continue to use exchange-native adapters for venue-specific observations.

This audit is based on the official pages linked above as reviewed on 2026-12-25. Re-check them before release.


## User's current project scope

The user confirmed on 2026-12-25 that the website is for personal research for now. The provisional no-cost source arrangement is therefore:

- Top 100: CoinLore /tickers first page (100 rows), with visible attribution and a separate five-minute preview cache.
- Top 10,000 backend snapshot and global catalogue/search: CoinLore, with fair-use pacing and attribution.
- CoinPaprika: inactive; do not reconnect it to a public route without an updated licence review.
- Venue-native trades and candles: keep Binance/Coinbase/Bybit/Kraken observations distinct from aggregated provider quotes.

No paid migration or source replacement is currently justified. Revisit CoinPaprika licensing if the product becomes public/customer-facing or commercial, and re-check current provider terms before that change.

The CoinLore catalogue/search/Top 100 adapter normalizes optional quote metrics to finite numbers or null, rejects malformed timestamps/ranks, uses a separate Top 100 cache, and preserves one-request-per-second pacing through the same adapter lock. CoinPaprika remains only as an unused adapter/test module.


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

This summary is not legal advice. Recheck the provider terms before release or any change in usage. The CoinPaprika Top 100 redistribution gate was resolved in source by removing CoinPaprika from the active API and switching the public Top 100 route to CoinLore. Binance-derived research remains non-commercial, share-alike and visibly attributed; re-check its current terms before any monetization or change in distribution.


## CoinLore-only public Top 100 decision — 2026-12-25

- CoinPaprika's published Free plan is personal-use only and customer-facing redistribution requires Enterprise. Because the Render API is publicly reachable, personal intent alone was not sufficient assurance for the Top 100 feed.
- The active FastAPI Top 100 route now calls coinlore_adapter.get_top_market_cap(limit=100). This uses one CoinLore /tickers/ page, validates the 100-row market-cap rank sequence, caches separately for five minutes, and shares the same paced adapter/request lock as the optional 10,000-row snapshot.
- CoinPaprika imports, active adapter instance, fallback route and data-quality source entry have been removed from app.main. The old adapter/test module remains dormant and is not exposed through the application.
- The visible Top 100 attribution now reads “Data provided by CoinLore” and links the provider. The optional Top 10,000 API/cache remains backend-only; the website does not load it.
- No paid plan, subscription, secret, or provider credential was added. CoinLore is documented as free for personal/commercial use with attribution and fair-use pacing; confirm its terms again before release.
