# AI Market Analyst API

## Purpose

The deterministic analyst endpoint provides a source-aware, machine-readable market research snapshot for ChatGPT and Claude. It does not call a paid LLM API and does not place trades or orders.

## Endpoint

`GET /api/v1/analyst/{symbol}`

Example:

```bash
curl https://crypto-live-data-network-api.onrender.com/api/v1/analyst/BTCUSDT
```

The endpoint is cached in process memory for up to 30 seconds. A cached report with a verified current-market reference is reused only while its source event timestamp remains within the 30-second freshness window and no more than five seconds in the future. Stale, missing, invalid or timezone-naive verified timestamps force a fresh provider fetch. Reports already marked unverified may be briefly cached because they do not claim event-time verification. It independently requests Binance Spot candles for 15m, 1h, 4h, 6h and 1d, then collects available recent-trade observations from Binance and Coinbase plus ticker snapshots from Bybit and Kraken. Provider failures are retained as per-timeframe or per-exchange unavailable states rather than silently replaced with data from another venue.

## Response contract

Important top-level fields:

- `report_type`: `deterministic_ai_ready_market_research`.
- `research_status`: `conditional_scenarios` or `no_opportunity`.
- `research_bias`: bullish, bearish, neutral or insufficient-data research bias.
- `current_market`: selected fresh verified recent-trade reference, quote currency, venue and timestamp.
- `timeframes`: independent trend, RSI, MACD histogram, breakout, structure, completed-candle count, source and failure state for each requested interval.
- `exchange_comparison`: venue-specific price, quote currency, timestamp, verification status and error.
- `scenarios`: bullish and bearish conditional reference scenarios, or null when data is inadequate.
- `data_quality`: successful timeframe count, required windows, verified recent-trade venue count, comparable quote count, spread where currencies match, and reasons.
- `confidence_methodology`: evidence-weight weights and score labels.
- `is_trading_signal` and `execution_enabled`: always false.

### Scenario fields

Each available scenario contains:

- `entry_reference_range`: low, high and trigger reference.
- `invalidation_level`.
- `targets`: two ATR-derived reference levels.
- `risk_reward`: target-1 and target-2 reward/risk ratios.
- `activation_condition`.
- `confidence`: score, label and component points.
- `methodology`: explanation of the calculation.

The current reference price must come from a fresh verified Binance or Coinbase recent trade. If neither is available, or fewer than three required timeframes succeed, or a positive ATR is unavailable, the API withholds both scenarios and returns explicit no-opportunity reasons.

## Confidence methodology

The evidence score is not a probability and is not calibrated against historical outcomes. Its weights are:

| Evidence component | Weight |
|---|---:|
| Multi-timeframe trend alignment | 30 |
| RSI and MACD momentum confirmation | 20 |
| Market-structure confirmation | 15 |
| Verified exchange agreement | 15 |
| Data completeness | 20 |

Exchange spread is calculated only between verified observations with the same quote currency. USD and USDT prices are not treated as directly interchangeable.

Labels: high 75–100, moderate 50–74, low 0–49. These labels describe the amount of rule-based evidence, not expected returns or win probability.

## Data and safety limitations

- The analysis is deterministic and rule-based. It is an AI-ready input contract, not a generated natural-language prediction from an LLM.
- Binance candles are historical OHLCV; indicators use completed candles only when candle-finality metadata is available.
- Binance and Coinbase recent trades are the only observations eligible as the current verified reference. Bybit and Kraken ticker snapshots remain explicitly unverified in this report.
- Provider outages, stale trades, missing candles and unsupported pairs remain visible as unavailable/degraded states.
- The endpoint is for research only. It is not investment advice, does not submit orders, and has no trading execution capability.
- The 30-second cache is process-local and resets when the service restarts.


## Four-hour research signals
The analyst report feeds a separate four-hour signal engine. Signal generation is performed by `scripts/run_signal_cycle.py` and the guarded workflow `.github/workflows/four-hour-signals.yml`. The engine records neutral/no-opportunity outcomes rather than forcing a direction. Historical records and performance summaries are committed to the private `signals/archive` branch. See the README for required repository variable and Render read-only token configuration.
