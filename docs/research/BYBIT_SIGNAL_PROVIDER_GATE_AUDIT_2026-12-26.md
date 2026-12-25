# Bybit AI Signal Provider-Permission Gate Audit — 2026-12-26

## Scope
Draft PR #123 adds the read-only /api/v1/analysis/bybit-signal/{symbol} endpoint. This audit addresses only this new endpoint and does not certify the remainder of the website.

## Terms finding
The official Bybit API Terms & Conditions, Schedule — Trading Application Programming Interface Agreement, define Service Data broadly as data or information within datasets/content given through the API (section 3). Section 6.7 states that the user or API client must not repackage or resell the services, API or Service Data. Section 6.9 also restricts commercial exploitation. The public text does not expressly resolve this project's specific non-commercial, owner-only hosted API that makes research output accessible to ChatGPT. No assumption is made that public, unauthenticated endpoints are exempt. Obtain written permission from Bybit before enabling the endpoint.

Official terms: https://www.bybitglobal.com/common-static/compliance/legal/BYBIT/df1923006718fbba8ba70d7d762b9866.pdf

## Change
- Added BYBIT_SIGNAL_DATA_ACCESS_ENABLED, default false.
- The route validates symbol shape first, then returns a structured 503 permission gate before submitting the 3 candle requests or recent-trade request.
- Production passes a callback bound to the explicit environment flag.
- Tests use explicit injected enablement only for fake adapter success/failure paths. A negative test unsets the environment flag and supplies an adapter that raises if called; response must be HTTP 503.
- README and .env.example document the restriction.

## Verification
Latest PR head: d4697c853b47dddade1bb24f8c8bf4e8e37adc93. Push run 51840122032 ended in failure; PR run 51840126839 was queued when last checked. Retrieve job records and inspect whether either obtained a runner. No actual Bybit feed was requested and no test result is claimed until the test command runs.

## Limitations
This gate protects only the newly added Bybit signal route in PR #123. Existing Bybit exchange-comparison and fallback routes on old main remain part of broader issue #114 and are not covered by this specific flag. Production still runs old commit and was not modified. The branch is draft and must not be merged/deployed until provider clearance, exact-head tests and owner approval.
