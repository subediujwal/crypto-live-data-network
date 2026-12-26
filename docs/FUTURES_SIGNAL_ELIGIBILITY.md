# USD-M Futures multi-timeframe research eligibility

## Status and intended use
This is a deterministic research-candidate filter, not a validated trading strategy. It consumes already computed indicators and independent valid candle-quality reports for 15m, 1h and 4h. It emits BUY, SELL or WAIT as a research label only. No orders, entry prices, stops, targets, leverage or sizing are produced.

## Provisional ruleset: usdm-mtf-candidate-v2

BUY requires all of:
- 1h and 4h EMA12 > EMA26 and MACD histogram > 0.
- 1h and 4h RSI14 between 50 and 70 inclusive.
- 15m EMA12 > EMA26, MACD histogram > 0, RSI14 between 50 and 75 inclusive.
- 15m relative volume >= 1.2, measured against the preceding 20 completed candles.
- BTC-relative return strength positive on both 1h and 4h for altcoins. For BTCUSDT itself, the self-relative filter is skipped because BTC-versus-BTC relative return is necessarily zero; the 1h/4h trend, RSI and 15m conditions remain mandatory.

SELL is the mirrored bearish condition:
- 1h and 4h EMA12 < EMA26 and MACD histogram < 0.
- 1h and 4h RSI14 between 30 and 50 inclusive.
- 15m EMA12 < EMA26, MACD histogram < 0, RSI14 between 25 and 50 inclusive.
- 15m relative volume >= 1.2.
- BTC-relative return strength negative on both 1h and 4h for altcoins. For BTCUSDT itself, the self-relative filter is skipped for the same mathematical reason; all other bearish conditions remain mandatory.

Anything incomplete, stale, unaligned, invalid, missing required evidence, or directionally mixed returns WAIT or unavailable. It does not relax quality requirements or substitute another provider.

## Critical limitations
Thresholds are transparent starting hypotheses, not empirically optimized or validated. A candidate is not a probability estimate or proof of positive expectancy. The rules must be evaluated with point-in-time, fee/slippage-aware out-of-sample backtests before being described as reliable. This module does not generate entries/exits. It is now invoked by the explicitly gated private USD-M Futures scan job API; that integration does not make the ruleset live-verified or empirically validated.


The evaluator receives the symbol and benchmark explicitly. It records whether the comparison is a self-comparison and whether the relative-strength filter was applied. Other symbols continue to require directional BTC-relative strength. This is a ruleset behavior correction, not evidence of strategy performance.
