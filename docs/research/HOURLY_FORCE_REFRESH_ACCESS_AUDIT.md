# Hourly Research refresh and archive access audit — 2026-12-25

## Findings in the previous implementation

- The dashboard called `/api/v1/research/hourly/latest` and `/history`, which generated/read a process-local report cache and process-local history. A Render restart or sleep could lose that history.
- The GitHub Actions publisher wrote `docs/research/latest.json` and `history.json`, but the dashboard did not consume those persistent files.
- `.github/workflows/hourly-research.yml` was manual-dispatch only; no hourly schedule was configured.
- The dashboard's “Refresh report” action bypassed only its browser-loaded flag and added a cache-busting query parameter; it did not pass `force=true`, so it could not bypass the API's report cache.
- The API's old `force=true` path triggered five upstream market requests and required private access plus a cooldown. This behavior did not match the public dashboard refresh control.
- The old card/provenance labels hardcoded Binance Spot even when the research summary used Bybit fallback.
- The repository's current archived latest attempt is `unavailable` for all five requested symbols. It must not be described as a successful scheduled report.

## Draft implementation

Branch: `fix/hourly-research-scheduled-pipeline-v2`, stacked on draft PR #115.

- The GitHub Actions workflow now declares an hourly UTC schedule (`0 * * * *`) and retains manual dispatch. It publishes the latest attempt, a last-successful report, and bounded 24-run history.
- `latest.json` records completed, partial or unavailable attempts. `last-successful.json` is updated only when at least one market succeeds, so an all-unavailable run cannot erase the last usable report. `history.json` records venue, fallback and generation mode.
- The dashboard now reads the persistent private-repository archive through same-origin API proxy endpoints. The API proxy uses a 60-second read cache and can serve a last-good stale fallback if the GitHub API is temporarily unavailable.
- `force=true` now means “bypass the archive read cache”; it does not invoke Binance or Bybit and does not trigger a report generation. The proxy reads the private repository through the server-side `GITHUB_RESEARCH_READ_TOKEN` and never exposes that token to the browser or response.
- When the latest attempt has no successful markets, the API returns the last-successful report marked stale, with latest-attempt timestamp/status/errors attached. If no successful report has ever been published, the latest unavailable status is returned honestly.
- The dashboard now labels actual per-market venue, fallback usage, latest completed candle close, source age, candle finality, schedule/manual generation mode, archive cache state and stale status. The refresh control is labelled “Check latest report”; it reloads the published archive and does not promise to trigger a new market scan.
- The per-symbol research API now verifies candle continuity and completed-candle finality against the correct venue server clock on every response, including cache hits. Binance uses inclusive close times; Bybit uses exclusive bucket boundaries. Recent trade data is fetched from the same venue as the candle window.

## Access and safety

- The dashboard same-origin report/history endpoints are read-only for website users; the backend uses a server-side read-only GitHub token to access only the approved private report archive files.
- The source repository is private. A server-side fine-grained `GITHUB_RESEARCH_READ_TOKEN` with Contents: read access to this repository is required; the value must remain in the Render environment and must never be logged, returned or placed in frontend code.
- The publisher's repository write permission is limited to the existing GitHub Actions workflow, which commits only generated report JSON files.
- The scheduled workflow is in a draft PR and will not run on the default branch until the owner approves and merges it. No manual dispatch was triggered during this audit.
- No paid runner, billing change, production deployment, trade, order or account access was used.

## Remaining verification

1. Restore an authorized GitHub Actions runner; issue #112 currently records repeated pre-runner failures. The hourly schedule has not yet been observed executing.
2. After owner-approved merge, verify a scheduled run completes, `latest.json` and `history.json` update, `last-successful.json` is preserved/updated correctly, and the dashboard reads the new archive.
3. Verify the public refresh button only bypasses the archive read cache and does not make five new market-data requests.
4. Verify stale fallback and per-market venue labels in desktop and iPhone Safari.
5. Confirm the Render API base URL and service health in the correct Render workspace before claiming end-to-end operation.

Until those checks pass, the hourly schedule is configured in draft code but is not considered live or complete.