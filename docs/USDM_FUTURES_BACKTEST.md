# USD-M Futures point-in-time backtester

## Status and scope

Experimental offline research engine for the provisional `usdm-mtf-candidate-v2` eligibility rules. It consumes caller-supplied historical candles only; it has no network client, API route, scheduler, or order execution. It is not a profitability claim or a validated trading strategy.

## Input contract

`run_usdm_futures_backtest(symbol, candles_by_interval, benchmark_candles_by_interval, ...)`

Both candle dictionaries must contain `15m`, `1h`, and `4h` lists. Each row must include:
- integer `open_time_ms` and `close_time_ms`;
- numeric positive `open`, `high`, `low`, `close`;
- numeric non-negative `volume`;
- `is_closed: true`.

The validator rejects malformed OHLC, misaligned interval boundaries, duplicate/out-of-order bars and gaps. A single incomplete final candle is excluded; an incomplete interior candle invalidates the series. Symbol and BTC benchmark timestamps must align exactly for each interval. No sorting, gap filling, or fabricated candles are performed.

At least 35 closed bars per timeframe are required for indicator initialization. Each interval is capped at 5,000 bars to bound the point-in-time recomputation cost; larger inputs return `history_limit_exceeded` rather than silently truncating. Because the 4h signal requires 35 completed 4h bars, a useful 15m backtest normally needs at least about 560 aligned 15m bars before the first possible signal.

## Point-in-time and execution rules

- Existing eligibility thresholds are reused. BTCUSDT compared with BTCUSDT skips only the mathematically zero self-relative-strength filter; all trend, RSI, volume, candle-quality and point-in-time requirements remain active. Altcoins must still pass BTC-relative strength.
- At each 15m close, 15m/1h/4h indicators use only bars whose close time is no later than that decision time.
- Higher-timeframe prefixes older than one full interval are rejected as stale.
- A decision at 15m close (t) enters no earlier than the next 15m bar open.
- Both BUY/long and SELL/short candidates are simulated.
- Default execution assumptions: 6 bps taker fee per side, 5 bps slippage per side, 1% equity risk per trade, 1x notional cap, 1.5 ATR stop, 2R target and 24-bar maximum hold. Maximum configurable leverage is 2x; the default remains 1x. Sizing includes planned exit slippage and both entry/exit fees at the stop; an adverse stop gap can still exceed the planned risk budget.
- If stop and target both touch within one OHLC candle, stop is assumed first. A stop gap fills at the worse opening price when applicable.
- The first half is the in-sample segment. The remaining chronological data is simulated as one continuous out-of-sample period. Reporting periods split by signal timestamp are summaries only; open trades carry across reporting boundaries. Rules and parameters are fixed; there is no model refit or parameter optimization.

## Report

The report includes input quality/alignment, signal observation counts, in-sample and out-of-sample trade count, long/short counts, win rate, net profit factor, expectancy, trade-close maximum drawdown, fees, estimated slippage, exposure bars and individual trades with signal evidence. Each OOS reporting period attributes trades by signal index; a trade may exit in a later period and is never force-closed solely because a reporting boundary occurred.

`strategy_validation_status` remains `insufficient_out_of_sample_trades` until at least 30 out-of-sample trades exist; even then it says `requires_independent_review`. `performance_claim_allowed` is always false.

## Explicit limitations

- Optional historical funding events are applied to positions using funding timestamp, rate and mark price. The supplied event stream's completeness and provenance are not verified, so results must still disclose that limitation.
- Liquidation, maintenance margin, partial fills, market impact, insurance fund, exchange outages and execution latency are not modeled.
- Drawdown is measured at trade-close equity points, not intrabar mark-to-market equity.
- Historical universe survivorship/delisting bias is not controlled by this single-symbol input.
- Actual provider data rights, provenance, completeness and licensing must be established separately.
- Fee and slippage assumptions may not match the user's account tier or real execution.
- OHLC candles cannot reveal the true intrabar order of stop/target touches.

Tests use deterministic synthetic fixtures solely to verify arithmetic, validation and no-lookahead behavior. Those fixtures are not market history and must never be used to claim strategy performance.


## Backtest interpretation safeguards

- This is a fixed-rules chronological train/OOS evaluation, **not** a rolling walk-forward refit. The period table is descriptive only.
- OOS execution is continuous across reporting periods. Only the train-to-OOS boundary is a separate simulation boundary; any open in-sample trade is closed at the last training candle and explicitly labelled `segment_end_exit`.
- Planned position size budgets price loss at the stop plus planned exit slippage and entry/exit fees. A real adverse gap through the stop can still produce a larger loss.
- All input candles and optional funding events are caller-supplied. Funding is included when supplied, but missing/incomplete settlement events remain a material source of uncertainty.


## Optional funding-event input

`run_usdm_futures_backtest(..., funding_events=[...])` accepts a time-ordered list of events with `symbol`, `funding_time_ms`, `funding_rate` and `mark_price` (Binance-style camelCase aliases are also accepted). Events must match the tested symbol and have strictly increasing timestamps.

- Positive funding rates are a cash outflow for longs and a cash inflow for shorts; negative rates reverse the direction.
- A settlement strictly after entry and through a time-based exit is applied.
- A settlement during the exit candle of an intrabar stop/target is omitted and counted as ambiguous because OHLC cannot establish whether the position was open at the settlement instant.
- Funding at the exact entry timestamp is not charged.
- Reports include funding paid/received, cashflow, events applied/omitted and `provided_completeness_unverified` provenance status. No source completeness is assumed.


## Legacy engine policy

`app.analysis.futures_walk_forward_backtest` is deprecated and retained only for compatibility/regression tests. New USD-M research must use `app.analysis.usdm_futures_backtest`. The legacy engine's stop-gap fill is corrected for safety, but it is not the canonical reference implementation.
