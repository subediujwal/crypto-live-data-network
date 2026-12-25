# Hourly Research — Schedule and Freshness Audit

**Date:** 2026-12-25  
**Repository:** subediujwal/crypto-live-data-network  
**Branch:** fix/hourly-research-transparency-20261225  
**Status:** Flow traced; misleading UI wording corrected on this branch. Actual hourly scheduling remains unconfigured.

## Findings

1. The Hourly Research UI opens `GET /api/v1/research/hourly/latest` on demand when the user opens the section. It loads recent history from `GET /api/v1/research/hourly/history`.
2. The API reports `generation_mode: on_demand_hourly_cache`. A successful report is cached for 3,600 seconds; partial and unavailable results use shorter cache TTLs (300 and 60 seconds). Forced regeneration is restricted to private application access and a cooldown.
3. The history endpoint returns up to 24 process-local reports. The API explicitly warns that Render sleep/restart clears the cache and history.
4. `.github/workflows/hourly-research.yml` contains only `workflow_dispatch`; it has no `schedule` trigger. It manually runs the publisher and commits latest/history JSON files to the private repository.
5. The UI previously said “Automatic Research · Hourly Target”, “Waiting for scheduled report”, “Next scheduled check” and “scheduled GitHub Actions workflow”. Those claims were inaccurate. The refresh button also only reloaded the latest API response; it did not request a forced regeneration.
6. The UI already displays report generation time, next-time estimate, per-market evidence, source, 1h candle window, trade timestamp, successful/unavailable counts and limitations. The next-time estimate was incorrectly hard-coded to one hour even when partial/unavailable reports had shorter cache TTLs.

## Changes on this branch

- Reworded the UI as “On-demand research · 1h cache”.
- Changed “Refresh report” to “Reload latest report” to avoid implying that the public UI forces regeneration.
- Changed the next-time label to “Next eligible refresh” and calculate the estimate from returned `cache_ttl_seconds` and `cache_age_seconds`, not a hard-coded one-hour interval.
- Replaced scheduled-run status messages with on-demand/cache wording.
- Updated the provenance disclosure to state that the separate GitHub Actions archive publisher is manual-only, not an hourly scheduler.
- Added a frontend regression preventing the old scheduled/automatic wording from returning.

## Still required

- Do not add an hourly cron schedule until GitHub Actions runner allocation works reliably and free-tier usage/storage implications are verified. No paid resources are authorized.
- Decide whether the report should remain on-demand cached or become truly scheduled. If scheduled, use a durable report store; the current API history/cache is process-local and lost on Render sleep/restart.
- Verify candle completion, timezone boundaries, provider errors and report-generation tests. Keep partial/unavailable market states explicit.
- Run exact-head backend/frontend CI and runtime checks before merge. Current Actions runner failures with no job steps do not count as passing tests.
- No production deployment was performed.
