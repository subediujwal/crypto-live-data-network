# Production scanner verification checklist

Status: **not executed**. This checklist applies only after explicit owner authorization and a CI-verified release.

## Pre-deployment gates

- [ ] Exact-head CI green on the merge commit; record run ID and SHA.
- [ ] Provider-specific permission and display/redistribution review is documented for every enabled source.
- [ ] Owner explicitly authorizes the production deployment.
- [ ] Provider flags are configured in Render environment variables, never hard-coded.
- [ ] `APP_ACCESS_MODE=private` for endpoints that trigger provider work.
- [ ] Previous known-good Render deployment ID/SHA is recorded for rollback.
- [ ] A bounded request/cost budget and abort threshold are approved.

## Post-deployment verification sequence

1. [ ] Call the documented health endpoint; record response body and UTC timestamp.
2. [ ] Verify deployed SHA equals the CI-verified merge SHA using Render deploy metadata.
3. [ ] Trigger one bounded read-only scan with `POST /api/v1/scanner/scan`; cap `max_deep_candidates` at 1,000 and record response and scan ID.
4. [ ] Poll `GET /api/v1/scanner/scans/{scan_id}` and retrieve `GET /api/v1/scanner/scans/{scan_id}/result`; record state transitions and timestamps. The current SQLite file is ephemeral on Render Free unless an authorized persistent path is configured.
5. [ ] Capture the full measured Binance-native nine-stage coverage JSON; verify eligible pair counts, four-timeframe candle coverage, provenance, and monotonicity. Do not confuse discovered pairs with pairs having complete candles.
6. [ ] Verify each directional candidate has fresh, completed, same-venue evidence and passes every actual eligibility gate. If no candidate qualifies, a truthful HOLD/no-setup result is acceptable.
7. [ ] Verify at least one unavailable/insufficient-data case is represented honestly, or record why the bounded scan did not produce one.
8. [ ] Test request-budget behavior only against the documented configured limits. Do not assume "first two succeed" unless the live rule is exactly two requests in that window.
9. [ ] Test restart recovery only after an authorized persistent SQLite path is configured; verify completed-candidate checkpoint reuse and in-flight candidate retry.
10. [ ] Inspect the current website in a browser; record console errors and a screenshot.
11. [ ] Compare API latest-scan data with what the frontend displays.
12. [ ] Inspect provider logs/headers for rate-limit or ban responses and record measured request weight where the provider exposes it.

## Hard-stop conditions

- Deployed SHA differs from the CI-verified SHA.
- Any required coverage count is missing, unmeasured but represented as zero, or non-monotonic.
- A directional result has zero data quality, stale evidence, incomplete candles, or no verified exchange market.
- A provider returns HTTP 418, unexpected 429s, or other policy/rate-limit errors.
- Provider request weight exceeds the approved safety threshold.
- Frontend shows a signal not present in the authoritative API response.
- A public route exposes private scanner state or provider data contrary to the approved access/licensing model.

If a hard stop occurs, stop further scanning and ask the owner to authorize rollback to the recorded previous deployment. Do not perform a production rollback without the required authority.

## Evidence record

Record:

- Deployed service, deployment ID, SHA, and verification timestamp (UTC).
- CI run ID and tested commit SHA.
- Provider permission references and environment flag state (never record secrets).
- Full coverage JSON and request-budget evidence.
- State transitions/restart evidence if durable jobs exist.
- Hard-stop events, remediation, and owner-approved rollback decision.
- Person or agent that executed each verification step.

## Issue #139 handoff

Attach the evidence record to issue #139 only after a real deployment verification has been executed. A checklist template without execution evidence must not be posted as a completed production report.


Current implementation note: the scanner job discovers pairs directly from Binance exchangeInfo + 24h ticker metadata, processes up to 1,000 pairs per job in sequential 500-pair batches, and stops upstream requests after HTTP 403/418/429/451. No live scan has been executed; provider flags remain disabled and this checklist is still unexecuted.

10. [ ] For a candidate with at least 250 completed candles, call `GET /api/v1/scanner/backtest/{symbol}?interval=1h&limit=500`; record in-sample and out-of-sample metrics, fees, slippage, drawdown, trade count, and the stated survivorship limitations. Do not describe the baseline as profitable without broader out-of-sample evidence.
