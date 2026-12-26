# Research summary candle-integrity hardening

Date: 2026-12-26  
Branch: `fix/research-summary-candle-integrity-20261226`

## Scope

Port the tested research-summary integrity work from the older reliability branch onto current main without replacing the newer Futures scanner implementation.

## Changes

- Add reusable UTC timestamp parsing, OHLCV consistency validation, and candle-interval continuity validation.
- Validate candles against exchange server time and exclude the still-forming candle from indicators.
- Reject missing intervals, duplicate/non-monotonic timestamps, future-dated candles, invalid OHLC values, and incomplete windows before building a research summary.
- Preserve Binance Spot server-time semantics and Bybit bucket-time semantics separately.
- Do not fall back to Bybit after Binance 403, 418, 429, or 451 responses. A transient failure may use Bybit only when the separate BYBIT_DATA_ACCESS_ENABLED flag is explicitly enabled.
- Keep candle cache and recent-trade observations separate: candles may be cached briefly, but trade data is refreshed each request and must come from the same exchange as the candle series.
- Invalidate only the affected cached candle window when validation detects stale or malformed data.
- Require BINANCE_DATA_ACCESS_ENABLED for the research-summary endpoint; the default remains false until provider terms and hosted/AI-assisted use are reviewed.

## Safety and limitations

- This is research-data validation only. It does not place orders or enable automated trading.
- The change does not grant provider permission. Both Binance and Bybit access remain disabled by default in the example environment.
- This branch does not replace the broader provider-data-use gate work in PR #240. Direct endpoints for other providers still need the global policy gate before release.
- No Render environment variables, secrets, provider flags, production settings, or deployments were changed.

## Verification plan

- Unit tests cover candle timestamp parsing, continuity, OHLCV integrity, incomplete/future candles, explicit provider gating, and no-fallback behavior for restriction/rate-limit statuses.
- Existing app-feature tests use exchange-time-aligned completed candle fixtures and a mocked exchange server clock.
- GitHub Actions backend, frontend market-data, JavaScript syntax, and coin-comparison suites passed on commit d5a1b14698bcf06ac3371371f9d5188414c288ac (run 51984738802).
- PostgreSQL migrations, outage/concurrency tests, schema checks, and idempotent rerun passed on the same commit (run 51984738845).
- No production verification is claimed.
