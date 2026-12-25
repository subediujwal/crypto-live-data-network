## Summary
The archived hourly research report at `docs/research/latest.json` is unavailable: all five configured pairs (BTCUSDT, ETHUSDT, BNBUSDT, XRPUSDT, SOLUSDT) failed with HTTP 503. The report was generated at 2026-12-24T17:52:54Z.

## Evidence inspected
- The saved report is from 2026-12-24, so it predates the later successful Render deployment on 2026-12-25T13:18:26Z.
- Render service `crypto-live-data-network-api` is active and its recent `/api/v1/health` checks returned HTTP 200. Health only establishes process health, not provider availability.
- Current `GET /api/v1/research/summary/{symbol}` attempts Binance Spot candles, then Bybit Spot candles; if both fail, it intentionally returns HTTP 503 with both upstream error details in the response body.
- `scripts/publish_hourly_research.py` currently retries once after a fixed 8-second delay, but catches HTTPError as a string and discards the response body and Retry-After header. This loses the evidence needed to identify the actual upstream failure.
- The workflow `.github/workflows/hourly-research.yml` is `workflow_dispatch` only. The script's `scheduled_interval_hours: 1` field is descriptive metadata and does not itself schedule a run.
- A live API request could not be executed from the available read-only tooling in this session; the web retrieval path reported the Render API URL inaccessible. No current failure has been reproduced, and no current successful research response has been verified.

## Required next steps
1. Run a fresh read-only request to `/api/v1/research/summary/BTCUSDT?interval=1h&limit=100` and capture HTTP status, response body, and Retry-After.
2. Repeat for the other four pairs only if the first request succeeds or indicates a symbol-specific issue; record exactly how many symbols return usable data.
3. If the API returns 503, use the returned `detail.binance` and `detail.bybit` fields to isolate provider status/error. Do not bypass 403/451 or regional restrictions.
4. Improve the publisher to preserve HTTP error response JSON and Retry-After in `errors[]`, and use bounded retry/backoff for transient 503/429 responses.
5. Add tests for 503 body parsing, Retry-After handling, and partial/unavailable report status.
6. Re-run the workflow and verify a fresh report before marking the incident resolved.

## Safety / deployment
No code, service configuration, secrets, or production deployment were changed as part of this diagnosis. No paid services or trading actions were used. Do not mark the scan as fixed until a fresh API request and report are verified.