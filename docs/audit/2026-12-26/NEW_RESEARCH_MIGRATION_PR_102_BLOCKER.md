# Migrated frontend PR #102 blocker — 2026-12-26

## Recheck — 2026-12-26

This migration PR remains a preservation-only draft and is not ready to merge or deploy.

- Compared `main` (currently `bebb6355be0e75ca32a111a3af92e9c910934be9`) with head `df574d66c7b2e01e6e38467d5f295d0fff3349ea`: branch is diverged, 48 commits ahead and 270 commits behind; GitHub reports mergeable=false.
- Exact-head Actions runs `51775670732` (hourly archive tests), `51775670720` (root tests), and `51775670716` (migrated website build) all failed before runner allocation. Their jobs report runner_id=0, empty runner_name and steps=[]. No test or build command executed; this is infrastructure/setup failure, not evidence of source test failures and not a pass.
- This branch contains a copy of the old website source under `apps/new-research-futures-website/`; it is not production. The currently connected Render static site still points to the excluded repository/branch, and its source has not been inspected or changed.
- Do not rebase this 270-commit-behind branch blindly. First extract only the needed migration files into a fresh branch based on current main, run the migrated website build/tests, review its provider data rights, then request explicit owner approval before changing Render's connected repository or deploying.
- The current root app is the canonical site/API. This PR must not cause us to switch production to a second, divergent frontend without an approved cutover plan.

No merge, deploy, repository deletion, secret change, or paid resource was made.
