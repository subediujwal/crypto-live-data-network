# Homepage Research Scheduling UI Audit — 2026-12-26

## Verified main-branch behavior

- The production/main `.github/workflows/hourly-research.yml` currently has only `workflow_dispatch`; it has no `schedule` trigger.
- `GET /api/v1/research/hourly/latest` is implemented by `get_hourly_research_report()`. It generates research on demand when no valid cached result exists; complete reports are cached in process for up to one hour, partial/unavailable retry windows are shorter.
- `GET /api/v1/research/hourly/history` returns a process-local history list with up to 24 items. The API identifies its storage as `process_local` and states it is cleared when the free service restarts or sleeps.
- The dashboard calls these API routes only when the Market Research workspace is opened or Refresh report is pressed. It does not fetch a static public GitHub JSON archive for this path.

## Change in PR #128

- Changed the workspace eyebrow from "AUTOMATIC RESEARCH · HOURLY TARGET" to "ON-DEMAND RESEARCH".
- Changed the title to "Market research"; empty/loading labels no longer imply scheduled reports.
- Removed the "Next scheduled check · approximate" value and its JS calculation (which previously fabricated a next-run time from `generated_at + 1 hour` despite no main cron).
- Removed "SCHEDULE DELAYED" and "hourly schedule appears overdue" messaging.
- Replaced "Latest scheduled research completed" with "Latest research report loaded".
- Updated resource navigation label to "Market Research" and updated provenance disclaimer.
- Updated README to accurately document main's manual-only workflow and process-local cache/history, and clearly state that the 1h/4h/6h change on PR #121 is not merged.
- Added a frontend regression that asserts the homepage cannot reintroduce the scheduled labels or next-check logic.

## Verification

PR #128 branch: `fix/homepage-market-leaders`; tested head before documentation-only commits: `fc8c3aafa0286500b4092df30f62519186880395`.

- Push Actions run `51840533916`, job `160270016398`: failure before steps; `steps=null`, no logs.
- PR Actions run `51840524848`, job `160269986783`: failure before steps; `steps=null`, no logs.
- No JS syntax check, Node test, backend suite, browser check, live API check, or production deployment verification executed in this session.
- PR #128's prior author report says 28/28 frontend tests and syntax check passed locally, but this new test was added afterwards and the full suite was not run on current head.

## Production guardrails

- Main is unchanged; Render remains on deployment `dep-dcn6puks728c73dd8d2g`, commit `f36c456d9daba2ee373a981953fba6f6c0f85a5e`.
- PR #128 remains draft; do not merge or deploy without successful CI, browser check, provider terms clearance for data displayed on homepage, and explicit owner approval.
