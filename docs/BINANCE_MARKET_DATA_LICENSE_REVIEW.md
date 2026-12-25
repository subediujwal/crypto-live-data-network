# Binance Market-Data Licence Review

**Review date:** 2026-12-25  
**Scope:** Public Binance USD-M Futures REST market-data endpoints used by the website/API, including klines, recent trades, mark/funding, open interest, order-book depth, exchange metadata, 24-hour tickers and server time.

## Executive status

**Release gate: NOT CLEARED.** The project is intended to be non-commercial, but non-commercial intent alone does not establish permission to expose Binance data or derived real-time feeds through a public website/API. This document is a source review, not legal advice or a definitive interpretation of the agreement.

## Primary source located

Binance's **API Market Data Terms**, Version 1.0, last updated 4 December 2026:

- https://bin.bnbstatic.com/static/cms/cg08ou2ak0tn7mcplvfg/file/357e770240217327e18cb0709bffb5012253c00efaa7b52eb96add4d2fdb99c9.pdf

Relevant provisions:

- **2.1:** Describes datasets made available through Binance developer documentation, including the Spot REST market-data endpoint and associated endpoints.
- **2.4:** Extends the terms to data derived from, calculated with, or extracted from the datasets, including charts, models and derivative analytical indicators.
- **3.1–3.3:** Grants a CC BY-NC-SA 4.0 non-commercial licence subject to the additional API Market Data Terms.
- **4.1:** Lists permitted non-commercial uses such as academic research, non-monetized open educational projects, purely personal non-production historical backtesting and non-commercial open-source data-science evaluations.
- **4.3:** Prohibits licensing, sublicensing, selling, renting, leasing, hosting or commercially exploiting the datasets or derivative real-time/historical data feeds.
- **4.5:** Requires attribution and identical CC BY-NC-SA 4.0 licensing for redistributed derivative work.
- **7.1–7.3:** Requires compliance with posted rate limits and prohibits automated queries designed to circumvent restrictions or impair Binance systems.
- **8.2:** Prohibits implying Binance sponsorship, endorsement, approval or partnership without written consent.

The terms' scope expressly includes data made available through the developer documentation. The current project consumes public REST endpoints documented by Binance. The website also exposes project API responses and derived analysis. Whether this particular public, non-monetized, owner-operated research use falls within permitted sharing/redistribution must be confirmed rather than assumed.

## Important distinction: Binance Vision archive terms

Binance's separate **Vision Dataset Terms**, Version 1.1, last updated 21 December 2026, are published in the Binance Public Data repository:

- https://github.com/binance/binance-public-data/blob/master/TERMS_AND_CONDITIONS.md

Those terms include a specific provision (4.6) allowing a storage, computing or AI service provider to process data on the user's behalf, subject to strict processor-only, no-retention, no-training and no-third-party-access conditions. They also include FAQ guidance about non-commercial publication of aggregate statistics and charts.

**Do not assume that Vision archive permissions or its AI-processor clause automatically apply to the live REST API endpoints.** The live REST API has its own API Market Data Terms document, and the text reviewed here does not contain the same express AI-processor provision.

## Project-specific implications

- The project is non-commercial and research-oriented. This is relevant, but not by itself a complete permission basis for public data hosting or public API access.
- The current backend serves public website/API routes. The Binance-derived responses include source observations and derived indicators. Public access could raise the hosting/redistribution question in clause 4.3.
- The AI Future Trade interface and research outputs are derived analytics; clause 2.4 says derived data remains within the terms' scope.
- The project does not use Binance account, order, margin, position or execution endpoints. This is a useful safety boundary but does not resolve data licensing.
- The project must continue respecting Binance rate limits, avoid retry loops/circumvention, preserve access restrictions (403/418/429/451), and stop making requests after a provider restriction.
- Attribute Binance accurately and do not imply sponsorship, endorsement or partnership.
- Other data providers (Coinbase, CoinPaprika, CoinLore and any future provider) require their own terms and redistribution review; Binance's licence does not cover them.

## Required clearance before public release

1. Obtain written clarification from Binance at **data.licensing@binance.com** (or qualified legal counsel) addressing this exact use case:
   - A free, non-monetized, open-source research website operated for the owner's personal research.
   - Live public Binance USD-M Futures REST market data requested on demand by the backend.
   - Public API responses and website display of selected raw observations, market summaries, charts and derived rule-based research.
   - Whether public users may view the website/API, or whether access must be private and limited to the owner and an AI service acting solely as the owner's processor.
   - Whether any attribution, caching, retention, request-rate, display-delay or derived-output restrictions apply.
2. Keep a copy of the written answer and the exact terms version it addresses in the repository.
3. If public hosting is not permitted, do not attempt to evade the restriction. Design a compliant private/owner-only processing architecture or disable the affected public data routes until an authorized alternative source is approved.
4. Perform the same provider-specific review for the other data sources before describing the whole network as redistribution-cleared.

## Decision

**Not cleared for unrestricted public redistribution or third-party data-feed access.** Continue non-production source review and development only. Do not merge/deploy a new feature or widen public access on the assumption that non-commercial intent alone grants redistribution rights. No production settings were changed during this review.
