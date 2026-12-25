# Signal rejection audit (2026-12-25)

## BUY/SELL conditions (all must hold, otherwise HOLD)

Candles, for each of 1h, 4h, 1d:
- Binance, matching symbol, exactly one row, completion checked against Binance server time, completed candles only.
- Integer sample size of at least 34; support and resistance levels are lists.
- Last close no older than one interval plus 60 s; receipt no older than 30 s.

Trade: same venue and pair, event-time verified, positive finite price, event and receipt within 30 s.

Report: no fallback venue and no provider restriction.

Direction: trend 3/3, momentum votes at least 5/6 (BUY: 50<RSI<75, MACD histogram>0; SELL: 25<RSI<50, histogram<0), structure or breakout support on 4h or 1d, no opposing 4h/1d evidence, positive 4h ATR, all scenario levels positive.

## Defects fixed
- A candle window missing the newest completed candle was accepted (limit was two intervals).
- A string in place of a level list was read character by character and could still give BUY; an integer raised an error.
- Fractional sample sizes were accepted.
- Some malformed kline fields surfaced as a client error (422) or an unhandled error instead of a source failure.
- A connection reset or truncated read was not converted to a source error.
- Too few completed candles returned 422 instead of HOLD on the signal route.

## Second pass (independent review findings)
- Every timeframe must be gap-free; every support/resistance entry must be a positive finite number.
- Fractional integers and inconsistent OHLC are rejected; Bybit parsing was tightened.
- Candle rows now carry `symbol`. Without it every row was rejected and the route could only return HOLD.

## Third pass
- Unfetched windows report their own error instead of a server-time failure.
- Prices that cannot be used as floats are rejected.

## Open
- FastAPI tests and CI have not run.
- The private analyst route builds conditional scenarios (not BUY/SELL) without gap or server-time checks.
- Continuity is checked only for signal requests (`require_server_time`), not chart or analyst routes.
- Kline close times are not validated against open time plus interval.
- Bybit has no rate-limit cooldown; kline responses omitting symbol/category are accepted. Bybit fallback cannot authorize a signal.
- Provider timeouts apply per socket operation, so a slow response can outlast the 12-second bundle deadline (its window is then discarded).
- No live provider or browser checks were made.


## Fourth pass — follow-up risk remediation (PR #88)

The earlier “Open” list above is historical. The following code changes are now present on the PR branch, but are not yet verified by the complete repository test suite:

- Added a shared candle continuity validator that checks ordered, gap-free opens, exact interval alignment, timezone-aware timestamps, and provider-specific close-time conventions (Binance inclusive millisecond close; Bybit exclusive interval boundary).
- Strict three-timeframe signal requests now share one 12-second deadline across server-time lookup, cache single-flight wait, candle requests, fallback requests, and the fresh trade observation. Binance and Bybit request-gate waiting is charged against the remaining budget.
- Private five-timeframe analyst requests now fetch Binance server time, recompute candle completion from that server time, validate the complete candle window, reject stale or gapped data, and withhold scenarios unless a verified 4h timeframe is present.
- Bybit cooldown is shared across ticker, trade and kline endpoints. It handles HTTP 403/418/429/451 and API retCodes 10006/10018.
- Bybit and Binance kline metadata now distinguish the exchange clock from the last completed candle close. Multi-timeframe responses report the close time of the last completed candle rather than using Bybit server time as the candle timestamp.
- Added regression tests for Bybit cooldown, bounded request locks, cache single-flight timeout, Binance/Bybit close conventions, interval alignment, private analyst server-time failure, wrong-symbol data, gapped 4h history, and the fresh-trade aggregate deadline.
- A test fixture issue was found during isolated checking and corrected: the hourly candle fixture now uses open plus one interval minus one millisecond for Binance close time.

## Current verification state

- Latest code changes were made at `d1e227647eef6f624214990586078b652911afb9`; latest branch head `c93de4d82fe1b007f13796d46f327e0b05fa2960` adds the current-main documentation sync.
- GitHub REST reports the PR structurally mergeable, but its mergeable state is `unstable` and no exact-head Actions run is available.
- Earlier Claude-reported 291-test subset and 22/22 frontend results apply to an earlier head; they are not current-head verification.
- Isolated logic checks passed for candle interval/continuity, analyst evidence eligibility, and TTL-cache single-flight timeout. These are not repository pytest results.
- Full pytest, FastAPI route integration (including actual BUY/SELL/HOLD), frontend tests and compile checks remain outstanding. Keep PR #88 draft and do not merge or deploy.

## Remaining scope outside PR #88

The public technical-analysis route `/api/v1/analysis/binance/{symbol}` and hourly research route `/api/v1/research/summary/{symbol}` still need their own server-time, completed-candle, interval and continuity hardening. They are separate follow-up workstreams; do not assume the PR #88 signal and private analyst fixes automatically cover those routes.

No live exchange or browser verification has been performed.


- Final fail-closed guard: `build_market_signal_report` now refuses a directional signal whenever the aggregate request deadline flag is true, even if a caller supplies otherwise-valid cached evidence. A regression test verifies HOLD plus a clear deadline reason.


## Fifth pass — deadline coverage completion

- Binance server-time cache lock acquisition now consumes the caller's remaining timeout budget; the upstream server-time HTTP request receives only the remaining budget after that lock wait.
- Added a regression test that holds the server-time cache lock and verifies the request fails within the caller's timeout without starting HTTP.
- Latest code branch head: `91e08d081a9ba730de340be1b5a63d6d76bd5d07`.
- Exact-head Actions run `51710218500` failed with zero executed steps and no retrievable logs. No repository test results are available from this run.
