# USD-M Futures scan-to-signal pipeline

## Status

This is a pure, synchronous composition layer with no network access. It is now invoked by the explicitly gated private USD-M Futures scan job route and existing background job worker. It does not enable public display, redistribution or AI processing without separate written data-use clearance.

## Composition

`build_usdm_futures_signal_report` accepts the output shape from `BinanceFuturesCandleScanner.scan()` and composes:

1. USD-M Futures scan-envelope checks.
2. Independent 15m, 1h and 4h candle-quality validation for every symbol.
3. Independent BTCUSDT benchmark quality validation on every interval.
4. EMA12/26, RSI14, MACD12/26/9, ATR14, relative volume and BTC-relative strength from the validated indicator module.
5. The versioned `usdm-mtf-candidate-v1` BUY/SELL/WAIT eligibility rules.

A directional signal requires all three asset timeframes to be quality-valid and indicator-available, and the BTC benchmark to be independently quality-valid and timestamp-aligned. Missing BTC, stale candles, partial intervals, invalid finality or insufficient history fail closed.

## Output

The report contains per-symbol research label, ruleset version, reasons, evidence, timeframe freshness and coverage counts. Raw candle arrays are not copied into the output. `live_verified` remains false because this pure function cannot prove that the input scan made a real provider request.

## Safety and release gates

- No account or order endpoints; no execution, leverage, sizing, entry or target instructions.
- No Spot/Futures mixing or alternate-provider fallback.
- Not connected to the public website/API.
- Binance public redistribution and AI-processing permission remains NOT CLEARED under issue #113. This module does not grant permission.
- Provisional thresholds are not a validated strategy; fee/funding-aware historical testing remains required.
