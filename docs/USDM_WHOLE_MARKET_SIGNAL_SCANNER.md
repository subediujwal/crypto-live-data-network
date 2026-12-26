# Binance USD-M Whole-Market Signal Scanner

Status: implementation planned; not yet live or deployed.
Tracking issue: https://github.com/subediujwal/crypto-live-data-network/issues/154
Branch: feat/usdm-whole-market-signal-scanner

## Product contract
The scanner is a read-only research system for Binance USD-M USDT perpetual contracts. It must not place orders, access account endpoints, require credentials, or make paid-provider calls.

A scan must report the actual eligible universe, requested batch size, completed count, failures, coverage and source timestamps. The eligible exchange universe is discovered, then a bounded batch is scanned and coverage is stated honestly.

## Data flow
1. Read Binance USD-M exchange metadata and select only TRADING, PERPETUAL, USDT-quoted contracts.
2. Read 24-hour ticker statistics and rank eligible contracts by quote volume. Exclude zero/invalid volume and malformed symbols.
3. Select at most 50 symbols by default; enforce a hard maximum of 100.
4. Obtain exchange server time once for candle finality.
5. Fetch completed 15m, 1h and 4h klines with bounded concurrency, a strict request/deadline budget and shared provider cooldown.
6. Reject malformed, stale, incomplete or still-open candle series. A 403/418/429/451 response stops the run; it must not be bypassed by another venue.
7. Compute deterministic indicators and explainable evidence components. A directional result requires all required timeframe evidence to be valid and aligned.
8. Publish BUY, SELL, WAIT, INSUFFICIENT_DATA or UNAVAILABLE per symbol. Only BUY/SELL with signal_eligible=true may be ranked as actionable research candidates.
9. Render progress, coverage, failures, timestamp/freshness, score breakdown and scenario levels in the dashboard. Scenarios remain conditional and never execute.

## Initial methodology (to be implemented and tested)
- Trend: EMA 20/50 alignment and slope on 1h and 4h.
- Momentum: RSI(14) and MACD histogram direction on 15m/1h/4h.
- Participation: relative quote volume against a rolling baseline.
- Volatility: ATR(14), normalized ATR and volatility sanity limits.
- Structure: completed-candle swing highs/lows and breakout/retest context.
- Futures context: funding and open-interest/taker-flow enrichment only for shortlisted symbols, not every symbol in the first-pass scan.
- Score: weighted evidence points with visible component contributions. The score is not a probability, expected return or win rate.

Thresholds must be versioned, unit-tested and evaluated out-of-sample before being described as validated.

## Safety gates
- Any required timeframe missing, stale, mixed-source, malformed or not exchange-time-finalized => no BUY/SELL.
- A provider restriction or rate-limit response => stop further requests and publish UNAVAILABLE/partial coverage with retry guidance.
- Never silently use Spot data as Futures data.
- Never use receipt time as a substitute for source event time.
- Do not invent entry/stop/targets. Omit a scenario if valid structure/ATR levels cannot be derived.
- No automatic trading, order execution, leverage recommendation or guaranteed-return language.

## Operational limits
- Default batch: 50 symbols; hard cap: 100.
- Bounded concurrency and a strict total request/deadline budget.
- Cache universe/ticker metadata briefly; re-evaluate freshness on cache reads.
- No uncontrolled per-symbol full research bundle. Enrich only shortlisted candidates.
- Render Free sleep/restart can clear in-memory scan state. API responses must expose that limitation; no paid persistence is assumed.

## Verification checklist
- [ ] Universe filters and quote-volume ordering.
- [ ] Batch default and hard cap.
- [ ] Binance server-time candle finality.
- [ ] Invalid OHLCV and missing sample handling.
- [ ] Freshness and cache-age handling.
- [ ] 403/418/429/451 cooldown and no fallback bypass.
- [ ] Bounded concurrency, deadlines and partial failures.
- [ ] Deterministic BUY/SELL/WAIT eligibility and score explanations.
- [ ] Scenario levels and invalidation sanity.
- [ ] OpenAPI response schema.
- [ ] Frontend progress, results, empty/error/stale states and mobile layout.
- [ ] Focused tests, full test suite, frontend tests.
- [ ] Production deployment and live endpoint verification (separate release gate).

Current status: this document records the intended contract only. No scanner implementation, tests, merge, or deployment is claimed by this commit.
