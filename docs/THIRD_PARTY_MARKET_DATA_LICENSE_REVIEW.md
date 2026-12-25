# Third-Party Market-Data Provider Licence Review

**Review date:** 2026-12-25  
**Scope:** Data providers currently referenced by the main website/API and the AI research pipeline.  
**Status:** This is a source review, not legal advice. Provider access and public API availability do not by themselves establish rights to display, redistribute, host or process data through an AI service.

## Executive decision

**Public redistribution and AI-processing rights are not cleared for the current multi-provider network.** Keep the project non-commercial and read-only, but do not infer that this removes provider restrictions. No paid plan or licence purchase is authorized. Obtain written provider clarification or remove the affected provider from the public/AI-facing path.

## Provider-by-provider findings

### Binance — public Spot/Futures REST market data

- Source: [Binance API Market Data Terms v1.0](https://bin.bnbstatic.com/static/cms/cg08ou2ak0tn7mcplvfg/file/357e770240217327e18cb0709bffb5012253c00efaa7b52eb96add4d2fdb99c9.pdf), last updated 4 December 2026.
- The terms cover datasets made available through Binance developer documentation, derived analytics, and public market data. Clauses 4.1–4.5 distinguish permitted non-commercial research from hosting/redistribution of raw or derivative real-time/historical feeds. Technical rate limits and no-endorsement requirements also apply.
- The separate Binance Vision Dataset Terms v1.1 (21 December 2026) contain an AI-processor provision, but do not assume that this archive licence applies to the live REST API.
- **Status: NOT CLEARED for unrestricted public hosting/redistribution or ChatGPT processing.** Obtain written clarification for the exact public website/API and AI-processor use. See docs/BINANCE_MARKET_DATA_LICENSE_REVIEW.md.

### Coinbase — public Exchange market data

- Sources: [Coinbase Exchange API documentation](https://docs.cdp.coinbase.com/exchange/introduction/welcome) and [Coinbase Market Data Terms of Use](https://www.coinbase.com/legal/market_data), last updated 7 August 2026.
- The documentation states that Exchange Market Data APIs are public, but accessing them binds the user to the Market Data Terms.
- Clause 2 limits the licence to the user/entity's personal or research purposes and says it may not be used to build an application for end users other than the user or the entity's officers/employees.
- Clause 3.2 prohibits redistribution, display or dissemination of Market Data or Derived Works to third parties outside the organization without prior express written consent.
- Clause 3.5 prohibits use of Market Data to develop, train, fine-tune, teach, validate, benchmark or otherwise improve AI/ML models, algorithms, chatbots, agents or other automated systems, or for other purposes related to AI technology research, development or operation.
- **Status: NOT CLEARED for public website display, third-party API access, or use in the ChatGPT-facing research pipeline.** This directly conflicts with the project's intended AI data-bridge purpose. Stop using Coinbase observations in public/AI-facing responses unless Coinbase gives written permission covering those exact uses. Do not assume that an endpoint being unauthenticated makes the data freely redistributable.

### CoinPaprika — Free aggregated market data

- Sources: [CoinPaprika API Terms](https://coinpaprika.com/terms-api), [API pricing](https://coinpaprika.com/api/pricing), [API licensing](https://coinpaprika.com/api/licensing).
- The Free plan is described as personal use. CoinPaprika's published licensing guidance says customer-facing display or redistribution requires Enterprise rights. API terms require prominent “Powered by CoinPaprika” attribution and restrict copying/distribution beyond the licensed application use.
- **Status: NOT CLEARED for the public Top 100 market-cap page or redistribution through the project API on the Free plan.** Do not purchase a paid plan. Obtain free written permission if available or replace/disable the affected public data path using a source whose permissions are clear.

### CoinLore — REST API v2 and hosted MCP

- Sources: [CoinLore API v2 documentation and FAQ](https://dev.coinlore.com/cryptocurrency-data-api), [CoinLore Terms of Use](https://dev.coinlore.com/terms-of-use), [CoinLore API methodology](https://dev.coinlore.com/methodology).
- The API v2 documentation/FAQ says the API is free for personal and commercial projects, including websites, mobile apps, trading tools and research, and asks for a visible link back to CoinLore (“Data provided by CoinLore”). It also says AI assistants can use the CoinLore MCP server.
- However, CoinLore's generic Terms of Use prohibit copying, redistributing or commercially using CoinLore content without express written consent, and also prohibit automated bots, data mining or scraping of its website. The API v2 documentation/FAQ appears to grant separate API-use permissions, including websites and AI assistants, but the relationship between those API-specific statements and the generic Terms of Use is not sufficiently clear for this public website/API use. This creates an unresolved ambiguity about public display/redistribution of the project's own API responses and derived reports.
- **Status: PARTIALLY DOCUMENTED, NOT CLEARED for public redistribution.** The existing attribution is good practice but does not settle the conflicting terms. Ask CoinLore to confirm in writing that this exact non-monetized public website/API and ChatGPT research processing are permitted under the current API v2 plan/terms.

### Bybit — public Spot market data and candle fallback

- Source: [Bybit API Terms & Conditions](https://www.bybit.com/common-static/compliance/legal/BYBIT/df1923006718fbba8ba70d7d762b9866.pdf).
- The terms define Service Data broadly. Clause 6.5 restricts replicating Bybit products/services; clause 6.7 prohibits repackaging or reselling services, APIs or Service Data; clause 6.9 prohibits commercial exploitation. Clause 9.1 includes indemnity exposure for third-party use of API clients or derived analyses/applications supplied by the user.
- **Status: NOT CLEARED for public redistribution or third-party display.** Obtain written clarification for the current public exchange-comparison page, any fallback candle use and AI research processing. Continue to preserve venue attribution and never use Bybit data to silently replace a Binance observation.

### Kraken — public Spot market data

- Sources: [Kraken Global Terms of Service](https://www.kraken.com/legal/global-terms), last updated 2 December 2026; [Kraken public endpoint examples](https://support.kraken.com/in/articles/360000919986-public-endpoint-examples-you-can-try-them-directly-in-a-web-browser-); [Kraken API key guidance](https://support.kraken.com/articles/how-to-create-an-api-key-on-kraken-pro).
- Kraken confirms that public REST market-data endpoints do not require an API key. That establishes technical accessibility, not a redistribution licence.
- Global Terms section 8 defines “Our Content” to include Kraken services/platforms and content/materials on them, and grants permission only for the user's own benefit unless Kraken gives prior permission for another purpose. Section 9 restricts distributing or making Our Content available to third parties, developing third-party applications that interact with it without written consent, and using bots/scripts/automation on Our Content.
- The terms do not clearly state in the reviewed text whether every unauthenticated public REST market-data response is covered as “Our Content” for this use case. No API-specific public redistribution grant was located in this review.
- **Status: NOT CLEARED pending written clarification** for public display, third-party API access and ChatGPT processing. Do not treat unauthenticated endpoints as unrestricted redistribution permission.

## Current code paths identified on main

- app/main.py serves CoinPaprika Top 100 with CoinLore fallback and CoinLore global directory/research routes.
- app/web/app.js displays Coinbase latest-trade overview cards and Coinbase chart candles; it also labels CoinPaprika/CoinLore Top 100 provenance and attribution.
- app/web/index.html describes Coinbase homepage prices/charts, CoinPaprika Top 100, CoinLore directory, and Bybit/Kraken exchange comparison.
- app/main.py documents a private-mode analyst endpoint combining Binance, Bybit and Coinbase observations. Private-mode access control does not itself grant a provider licence or override AI-processing restrictions.

## Required actions before release

1. Do not use Coinbase market data or derived work in the ChatGPT-facing pipeline or public website until Coinbase gives written permission covering both display/redistribution and AI processing.
2. Do not expose CoinPaprika Free data as a public customer-facing feed unless CoinPaprika gives written permission; no Enterprise plan purchase is authorized.
3. Obtain CoinLore's written clarification reconciling its API v2 FAQ with its API Terms and general Terms of Use, including use by ChatGPT as a processing service and public display of derived reports.
4. Obtain Bybit's written clarification for any public display, third-party access or derived analysis distribution.
5. Review Kraken terms for the exact market-data endpoint and display path.
6. If a provider does not permit the intended use, disable/remove that provider from the affected public or AI-facing path; do not attempt to evade restrictions by proxying, relabelling, caching or hiding the source.
7. Retain the written permission and exact terms version in the repository before marking the provider cleared.

## Decision

The current site and assistant-facing data network are not cleared for unrestricted public display/redistribution across all providers. This is a release blocker, not a reason to buy a licence or weaken access controls. No production settings, provider credentials, billing, paid resources, trading or deployments were changed during this review.
