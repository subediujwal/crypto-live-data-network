# Claude Project Instructions

You are working in the Crypto Live Data Network repository.

## Start here
1. Read `README.md`.
2. Read `docs/PROJECT_STEP_RECORD.md` before making changes.
3. Read the relevant architecture, data-contract, frontend, and roadmap documents linked from the README.
4. Inspect the current source code and tests. Do not assume older review notes still describe the current implementation.

## Required engineering rules
- Accuracy, provenance, and verifiable freshness take priority over speed or presentation.
- Keep exchange/venue data separate. Never merge values from different venues without explicitly labelling the calculation and its inputs.
- Every API response must have a documented, stable, machine-readable schema. Include source/venue, symbol, timeframe where relevant, observation/event timestamps, retrieval timestamp, freshness/verification status, and explicit error/degraded states where applicable.
- Never describe cached, stale, estimated, fallback, or unavailable data as live or verified.
- A healthy API process does not prove that market feeds are healthy.
- Do not invent unsupported market statistics or silently fill missing values.
- Technical analysis is descriptive decision support, not a guaranteed prediction or trading instruction.
- No automatic trading, order placement, or execution.
- Never request, expose, commit, or log exchange API secrets. Public market-data endpoints should be preferred.
- Use genuinely free resources and free tiers only. Do not create paid resources, subscriptions, upgrades, purchases, or recurring costs unless the owner explicitly authorizes them.
- Preserve existing working functionality. Make focused, reviewable changes.
- Run relevant tests and report exact results. Do not claim a test, live-feed check, or deployment verification that was not performed.
- Do not deploy or alter production infrastructure unless the owner explicitly asks for that operation.

## Foundation-first requirement

Before implementing any feature, bug fix, or structural change, audit whether the current architecture, data contracts, dependencies, security model, storage, observability, and tests can safely support it. If the foundation is missing or weak, strengthen that foundation first and verify it before layering the requested change on top. Do not add duplicate modules or repeat work already present on the current target branch. Re-check current source and merged history rather than trusting stale PRs or handoff notes.

## Required workflow for every task
1. **Record baseline:** inspect git status, current branch, latest commit, relevant files, and existing tests.
2. **Define scope:** state the problem, expected behaviour, affected files, and acceptance checks.
3. **Trace before editing:** follow the full data path from provider/source through parsing, validation, API schema, and dashboard/consumer.
4. **Implement minimally:** preserve source separation and explicit uncertainty/failure states.
5. **Test:** run focused tests, then the full test suite when practical. Add regression tests for every bug fix.
6. **Review:** inspect the final diff for secrets, accidental deletions, unrelated changes, schema inconsistencies, and unsupported claims.
7. **Update records:** append a dated entry to `docs/PROJECT_STEP_RECORD.md` with files changed, checks run, outcomes, limitations, and next steps.
8. **Handoff:** summarize what changed, commit/PR reference, test evidence, unresolved issues, and whether deployment was actually verified.

## Reporting discipline
Use these labels accurately: VERIFIED, NOT VERIFIED, BLOCKED, DEGRADED, and NOT STARTED. Distinguish repository inspection from live production testing. If a repository, endpoint, credential, or test is inaccessible, say so and do not infer its state.

## Safety boundaries
No automatic trading or order execution. No handling of exchange secrets. No paid services or costs without explicit owner approval. Do not weaken freshness checks, provenance, rate-limit handling, or failure reporting merely to make the dashboard appear healthy.
