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
3. [ ] Trigger one bounded read-only scan; record response and scan ID. Use the actual implemented endpoint—do not assume the proposed `/api/v1/scanner/scan` job endpoints exist.
4. [ ] Poll the scan using the implemented status API; record state transitions and timestamps. If durable jobs have not been implemented, explicitly record that this test is not applicable and that requests are synchronous.
5. [ ] Capture the full measured coverage JSON; verify all nine stages, provenance, and monotonicity.
6. [ ] Verify each directional candidate has fresh, completed, same-venue evidence and passes every actual eligibility gate. If no candidate qualifies, a truthful HOLD/no-setup result is acceptable.
7. [ ] Verify at least one unavailable/insufficient-data case is represented honestly, or record why the bounded scan did not produce one.
8. [ ] Test request-budget behavior only against the documented configured limits. Do not assume "first two succeed" unless the live rule is exactly two requests in that window.
9. [ ] Test restart recovery only if durable scan jobs have been implemented and enabled; record checkpoint and resume evidence.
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
