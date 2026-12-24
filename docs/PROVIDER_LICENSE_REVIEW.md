# Third-party data-provider licensing review

Last reviewed: 2026-12-24

## Decision

Do not integrate or republish DEX Screener, GeckoTerminal, DexPaprika or DefiLlama data into the public Crypto Live Data Network website until the provider grants written permission or a suitable redistribution licence is confirmed. The application is a public-facing crypto market-data/analytics service; simply having a free API or no-key endpoint does not grant a right to republish its data.

## Provider findings

| Provider | Free access / technical facts | Material terms concern | Project decision |
|---|---|---|---|
| DEX Screener | Public API documentation and free API access. | Its API terms prohibit using the API to build, enhance or market a product whose primary purpose is to compete directly with DEX Screener. The project's proposed DEX scanner could fall within that restriction. | BLOCKED pending written permission. |
| GeckoTerminal | Public API is beta, cached for one minute, and currently limited to approximately 10 calls/minute. | Website terms state personal, non-commercial use for Site Content and require separate API Terms of Service. The current public documentation does not establish a clear public-site redistribution licence. | BLOCKED pending confirmation of API-specific redistribution rights. |
| DexPaprika | Free tier advertises 100,000 credits/month with a free key, no credit card, and 30 requests/minute. | Terms prohibit copying, manipulating or aggregating content to make it available to a third party, as well as storing content and excessive automated requests. | BLOCKED for public website data. |
| DefiLlama | Free public endpoints require no API key and are rate-limited; paid API endpoints are separate and must not be used. | Terms license access for personal, non-commercial purposes and prohibit republishing data without permission. | BLOCKED for public website data pending written permission. |

## Sources

- DEX Screener API Terms: https://docs.dexscreener.com/api/api-terms-and-conditions
- GeckoTerminal Public API documentation: https://api.geckoterminal.com/docs/index.html
- GeckoTerminal Terms: https://www.geckoterminal.com/terms-conditions
- DexPaprika pricing: https://dexpaprika.com/api/pricing
- DexPaprika Terms: https://dexpaprika.com/terms
- DefiLlama free API documentation: https://api-docs.defillama.com/
- DefiLlama Terms: https://defillama.com/terms

## Safe next step

Continue using Binance public Spot/Futures market data for volatility, breakout, funding, open-interest and basis analytics. For DEX/DeFi workspaces, either obtain written redistribution permission from the provider or select a genuinely open on-chain data source with a licence that explicitly permits public redistribution. Do not create a paid plan, enter payment details, or assume a no-key endpoint is licensed for republishing.
