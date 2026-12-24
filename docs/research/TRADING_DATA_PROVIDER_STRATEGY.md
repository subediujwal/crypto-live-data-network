# Trading research data-provider strategy

**Reviewed:** 2026-12-25  
**Target:** personal-use trading intelligence, research-only  
**Policy:** Free/public endpoints and existing free services only. No paid plans, API subscriptions, credentials, order endpoints, or automated trading.

## Decision

Use exchange-native public market data as the evidence base for trading research. Keep aggregated market-cap providers for discovery and asset metadata only. Do not add Glassnode, CryptoQuant, CoinGecko paid tiers, or another paid data product at this stage.

The current repository already contains a read-only Binance USD-M Futures adapter and UI workspace. The immediate gap is production parity: Render is still serving commit `b59541ace443f72e92504773c18f96427c7bc421`, while GitHub main is newer (reviewed at `12dad983748c83e2d5898c518ce332f35c5dac67`). Render auto-deploy is disabled. The newer Futures research UI is therefore not in the live deployment. Do not deploy without explicit user approval and resolution of the release gates below.

## Provider roles

| Research domain | Current primary | Secondary / fallback | Rule |
|---|---|---|---|
| Spot trades and candles | Binance Spot | Bybit Spot candles; Coinbase/Kraken for separately labelled venue comparisons | Never merge candles or latest trades across venues. |
| USD-M Futures mark/index and funding | Binance USD-M Futures public REST | Bybit V5 public derivatives API is a future candidate, not implemented | Keep venue, contract type, quote asset, event time and receipt time on every observation. |
| Funding history | Binance USD-M Futures | Bybit public funding history after a separately tested adapter | Historical funding is not current funding; display both timestamps. |
| Open interest | Binance USD-M Futures current and historical endpoints | Bybit public open-interest endpoint after validation | Distinguish contracts/base quantity from quote-notional value. |
| Taker buy/sell flow | Binance Futures taker long/short ratio endpoint | Future Bybit equivalent | Treat provider period timestamps as bucket times, not latest trades. |
| Positioning | Binance global long/short account ratio | Future Bybit equivalent | This is account-ratio data, not a measure of total position size or a guaranteed directional signal. |
| Order-book depth | Binance USD-M Futures depth snapshot | Future Bybit order-book snapshot | Snapshot only; do not imply a complete order-book history or executable liquidity. |
| Technical indicators | Project-owned deterministic calculations over completed venue candles | Independent recomputation in tests | Preserve timeframe, venue, quote asset, candle completion and source provenance. |
| Global asset discovery | CoinLore | CoinPaprika only within its current licence scope | Aggregated rankings/quotes must not drive venue-specific futures scenarios. |

## Existing Binance Futures coverage

The current adapter `app/exchanges/binance_futures_research.py` requests read-only public market data for:

- Mark price, index price and latest funding information.
- Funding-rate history.
- Current open interest and historical open-interest statistics.
- Taker buy/sell volume ratio.
- Global long/short account ratio.
- Order-book depth snapshot.
- Completed Futures OHLCV candles.

The API route is `GET /api/v1/research/binance-futures/{symbol}`. The UI is the **Futures derivatives research** workspace, which explicitly requests data only after the user presses **Load Futures research**. The adapter has section-level caching and source timestamps. Missing/stale sections remain unavailable; they are not filled with estimates.

Known omissions are deliberate:
- No account, wallet, position, order, or trading endpoints.
- No top-trader endpoints that require credentials.
- No liquidation-event stream or historical liquidation archive.
- No Bybit derivatives adapter yet.
- No automatic buy/sell signal or trade execution.

## Official Binance data-contract constraints

The Binance USD-M Futures market-data documentation describes the following relevant public endpoints and constraints (re-check before release because exchange contracts can change):

- `GET /fapi/v1/premiumIndex`: mark/index prices and latest funding fields.
- `GET /fapi/v1/fundingRate`: funding history; maximum 1,000 rows per request.
- `GET /fapi/v1/openInterest`: current open interest.
- `GET /futures/data/openInterestHist`: historical open-interest statistics; documentation limits history to the latest 30 days and maximum 500 rows.
- `GET /futures/data/takerlongshortRatio` and `GET /futures/data/globalLongShortAccountRatio`: period-bucketed derivatives sentiment/flow observations; documented history is limited to the latest 30 days and maximum 500 rows.
- `GET /fapi/v1/depth`: order-book snapshot; request weight increases with depth limit.
- `GET /fapi/v1/klines`: Futures candles; request weight increases with requested row count.

Official reference: https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api

The adapter currently uses bounded request parameters and per-section cache TTLs. Do not add broad-universe scans or frequent refresh loops until a shared request budget and provider pacing tests are in place. Respect HTTP 429/418 and Retry-After; never retry aggressively.

## Evidence and signal-quality rules

1. **Venue identity:** each value carries exchange, product type (Spot or USD-M Futures), symbol and source URL.
2. **Quote alignment:** do not compare USD and USDT values or derive levels from a different quote currency without an explicit, timestamped conversion.
3. **Event-time alignment:** compare observations only within a documented maximum event-time skew. Receipt time is not a substitute for provider event time.
4. **Candle finality:** only completed candles enter closed-candle indicators. The current candle can be shown separately as provisional.
5. **Freshness by section:** funding, mark price, open interest, order book and historical ratios have different update cadences. Use section-specific freshness rules; never give a whole report one misleading `verified` label.
6. **Missing-aware analysis:** unavailable data is unknown, not bearish or bullish evidence. Report coverage and denominators.
7. **No false precision:** evidence scores are not probabilities. Do not label descriptive analysis as a validated trading signal without out-of-sample evaluation.
8. **Provenance in the UI:** show source, venue, contract, timeframe/period, provider timestamp, received timestamp, age, cache state and any fallback.
9. **No hidden blending:** if Bybit is used after a Binance failure, show it as a separate venue result and do not combine it with Binance trade observations.
10. **No automatic trading:** all endpoints remain public read-only market-data requests.

## Free-tier and operating policy

- Binance public market-data endpoints are the current primary derivatives source; they do not require the user's trading credentials. They remain subject to exchange IP request weights, fair-use controls and regional/network availability.
- Existing Render Free and GitHub Actions free allowances are best-effort, not an uptime or continuous-ingestion guarantee.
- Process-local caches and refresh state can be lost on Render sleep/restart. Do not promise durable historical collection.
- Do not add a paid database, Redis instance, proxy, market-data subscription, or paid analytics service.
- Avoid an always-on collector on Render Free. Prefer manual/on-demand retrieval and bounded caching until a durable no-cost archival design is verified.

## Prioritized implementation sequence

1. [x] Preserve current Binance USD-M Futures public data adapter and manual research UI in GitHub main.
2. [x] Maintain explicit source/receipt timestamps, section-level availability and a read-only boundary in the Futures response.
3. [ ] Finish shared process-local upstream request budgeting and observability before exposing additional expensive analyst/scanner routes.
4. [ ] Integrate the pure analyst contract only after request budgets, access-control decision and data provenance checks are complete.
5. [ ] Add Bybit derivatives as a separately attributed secondary source only after endpoint schema, rate limits, timestamp semantics, cache TTLs and failure tests are documented.
6. [ ] Add selected-symbol multi-timeframe research UI with separate Spot and Futures product context.
7. [ ] Add order-book change/depth comparison only if snapshots can be time-aligned and collection cost remains bounded.
8. [ ] Add historical signal outcome evaluation before any feature is called a signal or assigned predictive performance.
9. [ ] Verify public-provider licensing and the intended access model before release.
10. [ ] Obtain explicit user approval before deploying to production.

## Current production visibility finding

As checked on 2026-12-25:
- Render service `crypto-live-data-network-api` is on the Free plan and points to GitHub `main`, but `autoDeploy=no`.
- Its latest live deployment is `dep-dcmlj7flot8c73a79us0`, commit `b59541ace443f72e92504773c18f96427c7bc421`.
- GitHub main is at `12dad983748c83e2d5898c518ce332f35c5dac67`.
- The live deployment predates the current Binance Futures research UI (added in PR #34). Therefore, the Futures workspace being present in source code does not mean it is visible in production.
- The current hourly report is on-demand and process-cached; the former scheduled publisher is disabled. An empty hourly report is expected until an on-demand request succeeds; it must not be described as a running hourly schedule.

Do not trigger a production deployment as part of this strategy review. Resolve the access/licensing release gate and obtain explicit deployment approval first.

## Audit conclusion

No new paid provider is justified. The best immediate trading-research foundation is the existing Binance USD-M Futures adapter plus venue-native Spot candle/trade feeds and project-owned technical analysis. The highest-priority blocker to user-visible Futures research is production deployment parity, not provider scarcity. The next engineering foundation is a bounded shared upstream request budget; Bybit derivatives and the analyst UI follow after that foundation.
