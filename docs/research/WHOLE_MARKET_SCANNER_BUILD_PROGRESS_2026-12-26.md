# Whole-market scanner engineering progress — 2026-12-26

## Implemented in the current PR branch

- Extended strict candidate analysis to completed 15m, 1h, 4h and 1d candles.
- Extended independent final-verification refetch to the same four intervals.
- Added a pure BTC-relative-strength module that intersects exact close timestamps from completed candles. It reports per-interval coin return, BTC return, relative performance, latest-bar differential and strengthening/weakening/mixed trend.
- Added strict Binance validation of the BTC benchmark bundle before relative-strength values enter the ranking.
- Replaced the prior score factors with the requested 100-point weights:
  - Higher-timeframe trend: 20
  - Momentum: 15
  - Relative strength versus BTC: 20
  - Volume confirmation: 15
  - Market structure: 15
  - Volatility and risk quality: 10
  - Candle-data quality: 5
- Added deterministic relative-strength unit tests and updated four-timeframe API/technical tests.
- Skips redundant benchmark requests when a resumed checkpoint already contains every candidate result.

## Explicitly not complete

- Candle data is still retrieved only for a bounded liquidity shortlist (max 10) rather than all eligible Binance Spot USDT pairs.
- Current first-stage asset identity catalogue and Binance pair mapping remain distinct from exchange candle coverage.
- Full scanner frontend/dashboard, historical backtesting, per-coin scenario generation, and a production-safe durable job store remain outstanding.
- No live provider scan was performed. Provider access flags remain disabled.
- Binance hosted-use permissions and CoinLore data collection/redistribution terms remain unresolved.
- SQLite on Render Free's ephemeral filesystem is not durable across restart.

## Verification

- Code and tests are committed to the scanner PR branch.
- Exact-head CI has not yet been observed for this update; no test pass is claimed.
- No merge, production deploy, or live market coverage claim is made.

## Direct Binance pair-universe integration

- Added independent discovery from Binance Spot exchangeInfo + 24h ticker rows. The eligible pair denominator no longer depends on a CoinLore symbol match.
- Active TRADING Spot USDT pairs are checked for exact base+quote symbol identity; stablecoin bases, identifiable UP/DOWN/BULL/BEAR leveraged tokens, inactive/non-spot pairs and duplicate symbols are excluded.
- Pairs without a matching usable ticker remain visible with explicit unavailable liquidity metadata; they are not silently deleted from discovery.
- The analysis pipeline now consumes the direct Binance pair list rather than only the CoinLore-enriched shortlist.
- Deep candle analysis is bounded at 500 pairs per job with two workers. A larger discovered universe is explicitly reported as partial, with discovered, attempted, complete-candle and not-scanned counts. This is not yet proof of full coverage; actual pair count and candle coverage require a permitted live scan.

## Full-universe batch orchestration

- Deep analysis now processes the discovered Binance pair universe in sequential chunks of at most 500 pairs, with two concurrent workers per chunk and per-candidate checkpoint updates.
- The configured job cap is 10,000 pairs. If the exchange reports more than the cap, the response remains partial and reports unscanned pairs.
- The provider circuit breaker halts all further Binance calls after HTTP 403/418/429/451, including later timeframe requests and final trade verification. Remaining pairs receive explicit unavailable/partial data outcomes rather than repeated retries.
- Pair coverage now uses a Binance-native funnel: raw market rows, structurally valid rows, active Spot quote markets, eligible unique pairs, pairs included in the scan, complete four-timeframe candles, successful analysis, final verification, and eligible research setups.
