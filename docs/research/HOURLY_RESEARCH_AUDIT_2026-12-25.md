# Hourly Research — Provider Provenance and Refresh Audit

**Date:** 2026-12-25  
**Repository:** `subediujwal/crypto-live-data-network`  
**Feature branch:** `feat/hourly-research-refresh-provenance-20261225`  
**Base:** `main`  
**Status:** Source fixes and regression tests added; full repository and live-provider verification NOT VERIFIED.

## Actual operating model

The hourly research workspace is an on-demand, process-local API snapshot cache, not a continuously running scheduler.

- `GET /api/v1/research/hourly/latest` builds a report for BTCUSDT, ETHUSDT, BNBUSDT, XRPUSDT and SOLUSDT, sequentially, using 100 1-hour candles per symbol. A complete report has a 3,600-second cache TTL, partial report 300 seconds and unavailable report 60 seconds.
- `GET /api/v1/research/hourly/history` retains up to 24 process-local run summaries. Render Free sleep/restart clears both the report cache and history.
- The optional GitHub Actions archival publisher is manual-only (`workflow_dispatch`). The workflow has no cron schedule. It is not the API's live refresh mechanism.
- The browser requests the latest snapshot when the Hourly Research view is opened. It schedules a single recheck at the API cache expiry using the returned `cache_ttl_seconds` and `cache_age_seconds`, and only while that view is open and the browser is visible. If the tab is hidden or the user navigates away, it does not keep polling in the background; the next open/visible event checks again.
- The “Check latest report” button checks the current API snapshot. It does not bypass the server cache or invoke the private-only `force=true` path. A fresh API report is generated when the cache expires; private force-refresh remains rate-limited and is not exposed in the public UI.

This avoids promising a scheduled hourly run or implying that a browser timer continues after the user closes the page.

## Provider and candle integrity

- Binance Spot is the primary candle source. Its server time is fetched before the candle request and passed to the adapter's completed-candle calculation. The response includes `completion_time_reference=exchange_server_time` and `completion_time_timestamp`.
- The shared adapter preserves HTTP 403, 418, 429 and 451 restrictions. The hourly summary does **not** call Bybit to bypass one of these Binance access/rate restrictions.
- For other Binance candle/server-time availability failures, Bybit Spot may be used as a separate fallback. Bybit must return its own exchange response timestamp; completed candles are classified using that Bybit server time. The summary records `completion_time_reference=bybit_response_server_time`.
- If Bybit itself responds with 403/418/429/451, its corresponding restriction status and Retry-After are surfaced. The API does not silently collapse the restriction into generic HTTP 503.
- Each summary preserves candle `exchange`, `source`, `source_url`, source/receipt/finality times and fallback state. A Binance trade observation is never combined with Bybit candles; for a Bybit candle fallback, `market_observation` remains null.
- The hourly report's `sources` and `fallback_used` fields are computed from the actual successful reports. The dashboard labels every card by its actual candle venue, and only uses a trade observation when both its venue and symbol match the candle window. Otherwise it displays the latest candle close and marks the trade unverified.
- Candle data remains historical OHLCV context and `live_verified=false`; a recent trade observation does not make the candle window live-verified.

## Changes made in this branch

- Pass Binance exchange server time into the single-symbol research request used by hourly reports.
- Stop Bybit fallback when Binance reports HTTP 403/418/429/451, preserving the upstream status and Retry-After.
- Preserve Bybit fallback restrictions (including source and primary source error) when the fallback itself is blocked.
- Include candle finality reference and timestamp in the hourly summary response.
- Preserve per-symbol venue, source URL, source timestamp, completion reference/time, receipt time, fallback flag and cache metadata in the 24-run history summaries.
- Correct the dashboard to display Binance Spot vs Bybit Spot accurately and suppress cross-venue trade/candle combinations.
- Replace obsolete “scheduled report” and “automatic hourly run” copy with on-demand cache semantics; update the menu description.
- Add a browser cache-TTL recheck, paused when the view is not active or the browser is hidden. This is a foreground browser recheck, not a persistent server scheduler.

## Regression coverage added

- Backend research-summary tests pass server time to Binance candle requests and assert completion provenance.
- Parametrized Binance restriction regression: 403, 418, 429 and 451 do not trigger Bybit fallback; status and Retry-After are preserved.
- Bybit fallback restriction regression: a Bybit 451 after a non-restriction Binance 503 is returned as 451 with Bybit source and the primary Binance failure retained in the details.
- Hourly proxy tests cover mixed Binance/Bybit sources and per-symbol history provenance.
- Frontend tests cover actual venue/fallback labels, refusing a deliberately injected Binance trade beside Bybit candles, TTL scheduling, visibility gating, on-demand labels and the manual-only GitHub workflow.

## Verification and limitations

- **NOT VERIFIED:** No full backend pytest, adapter/API integration, JavaScript syntax or Node frontend suite was executed on this branch. The repository's GitHub Actions jobs have repeatedly failed before runner allocation (`runner_id=0`, `steps=[]`); no test step ran. Do not claim these new tests pass.
- **NOT VERIFIED:** No direct live Binance/Bybit request or production browser/device check was performed for this branch.
- **NOT VERIFIED:** The hourly cache and history remain process-local and can disappear on Render Free sleep/restart. There is no background collector or guaranteed hourly job.
- Provider public-display/AI processing licensing remains a separate release blocker. This code does not change provider permissions.
- No production merge, deployment, Render environment change, paid service, secret or automated trading capability was added.

## Next steps

1. Run focused tests and then the complete backend/frontend suites on the exact branch head using a functioning no-cost runner or authorized local checkout.
2. Verify timestamp semantics against live public endpoints only where permitted; do not bypass 403/418/429/451.
3. Review the Hourly Research section on desktop and iPhone Safari, including mixed-source, stale, partial, unavailable and timeout states.
4. Keep this branch/PR draft until exact-head tests, independent review, provider licensing and live verification are complete. Production deployment requires separate owner authorization.
