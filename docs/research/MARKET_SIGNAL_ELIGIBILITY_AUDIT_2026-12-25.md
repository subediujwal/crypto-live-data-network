# Binance Spot Market Signal Eligibility and HOLD Audit

**Date:** 2026-12-25  
**Route:** `GET /api/v1/analysis/signal/{symbol}`  
**Implementation:** `app/analysis/market_signal.py` and the Binance Spot multi-timeframe loader in `app/main.py`  
**Purpose:** Conditional research scenarios only. This report is not an executable trading signal and cannot place orders.

## Eligibility contract

A directional BUY or SELL scenario is eligible only when every gate below passes.

### Candle evidence

- The symbol must be a supported Binance Spot pair with a compatible base/quote identity.
- All three Binance Spot timeframes are required: 1h, 4h and 1d.
- Each timeframe must contain at least 34 completed candles.
- Candle finality must be verified against Binance server time. If the exchange server-time endpoint is unavailable, the adapter labels its local receipt-time fallback, but the signal engine rejects that fallback for directional scenarios.
- The latest completed candle must have a valid source timestamp within two intervals of report time, a recent service receipt (no more than 30 seconds old), and consistent event/receipt timing.
- Mixed-venue fallback is ineligible. The signal engine requires Binance Spot for all three timeframes.

### Recent trade evidence

- A separate public Binance Spot recent-trade observation is required for the exact same symbol.
- It must have `data_status=verified_recent_trade`, `live_verified=true`, a finite positive price, provider event timestamp and service receipt timestamp.
- Event age and receipt age must each be within 30 seconds, and event-to-receipt timing must be consistent.
- Ticker snapshots, candle close prices, another venue, stale trades or a trade for another symbol are not substitutes.

### Directional confirmation

- Trend alignment: 3 of 3 timeframes must agree.
- Momentum: at least 5 of 6 checks (RSI and MACD histogram across 1h/4h/1d) must agree with the candidate direction.
- Structural confirmation is required from the higher timeframes, with no opposing structural evidence.
- A finite positive 4h ATR and valid positive scenario levels are required.
- Evidence scores are deterministic bounded weights, not probabilities, win rates or predicted success percentages.
- Long and short scenarios include a reference price, entry range, trigger, invalidation, ATR-based targets and risk/reward. If a valid scenario cannot be constructed, it is withheld.

## HOLD/no-opportunity behavior

The report returns `signal=HOLD` and no directional scenario when required evidence is missing or invalid, including:
- one or more missing/unavailable timeframe windows;
- insufficient completed candle sample;
- stale candle source timestamp or stale response receipt;
- local-clock candle finality fallback;
- mixed-venue fallback;
- unsupported/incompatible quote currency or mismatched symbol;
- missing, stale, malformed or non-finite recent-trade observation;
- event/receipt timestamp inconsistency;
- malformed candle timestamp or non-finite momentum indicators;
- insufficient trend, momentum or structure confirmation;
- invalid/zero/negative ATR or scenario levels;
- Binance HTTP 403/418/429/451 access/rate restriction.

## Restricted upstream behavior

- Binance Spot access/rate restrictions are handled by a shared cooldown. Further Binance requests are stopped during the cooldown; provider Retry-After is respected where supplied.
- The multi-timeframe loader does not attempt Bybit fallback after Binance HTTP 403/418/429/451. It returns explicit unavailable timeframe rows and the signal API returns HOLD/no-opportunity diagnostics.
- No proxy, region rotation, alternate egress or other restriction bypass is attempted.
- Aggregate candle bundle work is bounded by one deadline; per-request timeouts use only the remaining budget. Expired work is marked unavailable rather than being accepted late.

## Request cost and caching

- Public signal endpoint budget: 6 requests per 60 seconds shared across visitors on one process. It is not a per-user/distributed quota.
- Historical candle bundle cache: 15 seconds.
- The separate recent trade is fetched for every report and is not cached with candle history.
- No scheduled scanner or automatic 10,000-coin evaluation is implemented. The UI is user-triggered for one selected symbol.
- The API explicitly reports `is_trading_signal=false` and `execution_enabled=false`. No private account, balance, position or order endpoints are used.

## Regression coverage

The deterministic unit suite covers bullish and bearish candidate construction, level math, missing timeframe, stale trade, mixed venue, local-clock fallback rejection, stale candles, quote mismatch, insufficient momentum/structure, stale receipt, event/receipt consistency, invalid entry range, malformed candle timestamps, non-finite momentum, malformed trade price and insufficient candle sample.

The API/adapter suite covers unsupported quote rejection before provider fetch, server-time requirements, local-clock HOLD, aggregate deadline expiry, HOLD on HTTP 451, no Bybit fallback after Binance 403/418/429/451, and no unnecessary trade request when candles are unavailable. Handler-level tests cover HOLD on malformed candle provenance and stale trade.

The frontend regression checks conditional BUY/SELL/HOLD rendering, no order execution code, no automatic scanning, and visibility of restricted upstream status.

## Verification and release status

The new malformed/insufficient-sample and handler-level HOLD regressions have been added to main. The latest main-branch exact-head CI has not completed because GitHub Actions jobs are failing before runner assignment (`runner_id=0`, no steps/logs); this is not a test assertion result. Do not claim the new tests passed until a runner executes them.

The live Render API service still runs older commit `b59541ace443f72e92504773c18f96427c7bc421`; auto-deploy is disabled. Direct endpoint inspection from the current environment was unavailable, so live provider verification remains open.

Public deployment remains gated by provider licensing and the public/private access model. CoinPaprika Free customer-facing redistribution and CoinLore redistribution require written permission or a clearly licensed replacement. Binance-derived public feed/signal distribution also requires written licensing clarification before release.
