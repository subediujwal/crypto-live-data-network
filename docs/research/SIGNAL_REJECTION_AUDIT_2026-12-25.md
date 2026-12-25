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

## Open
- Gaps inside a candle series are not detected.
- The `/multi-timeframe` route still returns 422 for too few candles (unchanged).
- Bybit adapter parsing was not audited here.
- No live endpoint checks were made.
