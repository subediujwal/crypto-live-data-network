# Provider licensing and attribution review — 2026-12-25

## Project use

The Crypto Live Data Network is a non-commercial research tool. It is not a paid feed, reseller, exchange account integration, or automated trading system. Public display and reuse rights are separate questions: non-commercial intent does not automatically grant redistribution permission.

## Current provider policy

### CoinGecko — global asset catalogue and aggregated profile data

- Use the public API for a limited, attributed website display and non-commercial research only.
- The provider's support article says its data may be used on websites and research reports without prior permission when the source is credited and branding guidance is followed. It also states the free public API is rate-limited to 30 requests/minute and `/coins/list` to 10 requests/minute.
- The provider's licensing FAQ distinguishes commercial display rights (paid plans) from redistribution/resale/API sublicensing (separate rights). The project therefore does not sell, export, bulk-download, sublicense or provide a reusable data feed.
- Attribution must be prominent: “Data provided by CoinGecko” with a link to https://www.coingecko.com/.
- No raw provider response is persisted to disk. Runtime cache limits: coin catalogue 24 hours, directory and market responses 60 seconds, profile 15 minutes, OHLC 1 hour.
- The public API may be called keyless under its shared IP rate limits; an optional free Demo key may be configured for more reliable access. No paid plan is authorized.
- Aggregated USD prices, ranks and OHLC are not exchange-specific trades, executable liquidity or live trade verification. OHLC volume is not supplied and must not be invented.
- If the site adds data downloads, reusable API feeds, onward-sharing, AI model training, monetization or commercial use, stop and obtain written confirmation/appropriate rights first.

Provider references:
- Website/research display guidance: https://support.coingecko.com/articles/4315804955-can-i-use-coingecko-data-and-screenshots-for-my-website-book-etc
- API licensing FAQ: https://support.coingecko.com/articles/1043089972-what-are-the-differences-between-commercial-and-custom-licenses
- API terms: https://www.coingecko.com/en/terms

### CoinLore — disabled from public runtime

- Public API and CoinLore MCP are no longer used by the public global directory or coin profile routes.
- Legacy Top 10,000 endpoints return HTTP 410.
- The provider's Terms of Service and API documentation appear to describe different scopes of use; no written public-display/redistribution permission has been obtained. Do not reactivate without written clarification.

### CoinPaprika — disabled from public runtime

- The public Top 100 route no longer uses CoinPaprika.
- CoinPaprika free-tier rights are not assumed to permit public customer-facing redistribution. Do not reactivate without a licence or written permission.

### Binance, Coinbase, Bybit and Kraken

- Use venue-native public endpoints for their own market data and label each venue separately.
- Do not merge a trade from one venue with candles from another venue.
- Hourly public archive is Binance Spot-only and excludes fallback rows from other venues.
- Review each provider's current API terms and public-display rights before expanding stored history, redistribution or commercial use.

## Runtime changes in PR #91

- `GET /api/v1/coins` uses the attributed CoinGecko catalogue, matches by name/symbol/slug, paginates and returns at most 20 ambiguous search matches.
- `GET /api/v1/coins/top-market-cap` uses CoinGecko aggregated USD market data, limited to 100 rows.
- `GET /api/v1/coin-research/{coin_id}` accepts CoinGecko slugs and returns project profile, aggregated quote, daily USD OHLC and links.
- CoinGecko responses include source/receipt timestamps, missing fields, limitations and `live_verified=false`.
- The legacy CoinLore Top 10,000 routes return HTTP 410; CoinLore/CoinPaprika are removed from runtime provider status.
- No live provider request has been made in this audit. Exact-head backend tests and live rate-limit verification remain outstanding.

