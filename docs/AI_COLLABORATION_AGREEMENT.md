# AI Collaboration Agreement

Status: proposed project workflow on `chore/ai-collaboration-deepseek`.
Owner approval is required before merging, enabling paid services, or changing production behavior.

## Mission

Build and maintain a reliable, source-aware cryptocurrency market-data and research platform. Accuracy, provenance, security, reproducibility, and free-tier compatibility take priority over feature count or speed.

## Team roles

- **ChatGPT — technical coordinator:** owns task breakdown, repository investigation, implementation coordination, integration, test planning, and final evidence-based status reports.
- **DeepSeek — quantitative and code-review partner:** independently reviews statistical methods, indicator calculations, signal logic, data-quality assumptions, edge cases, and proposed patches. DeepSeek may propose or prepare code changes when operating through an authorized repository tool, but changes are not trusted until tested and reviewed.
- **Gemini — research reviewer:** investigates technical references, provider behavior, API contracts, and alternative designs; supplies source-backed findings.
- **Grok — independent challenger/auditor:** stress-tests assumptions, identifies failure modes, and reviews whether evidence supports project claims.

**Claude is not part of the active project roster.** Do not assign it tasks, require Claude-specific tooling, or describe it as an active reviewer. Remove obsolete Claude references when encountered in maintained project documentation or workflows.

## Collaboration protocol

1. Start with the current repository state, open pull requests, issue history, and project completion checklist. Do not assume an earlier chat summary reflects the current branch.
2. Assign DeepSeek a bounded, explicit review task with relevant file paths, acceptance criteria, and required evidence. Request independent reasoning, not agreement with the implementer's conclusion.
3. Keep reviewer output separate from implementation. Record findings, severity, evidence, and recommended disposition.
4. The implementation owner resolves findings and records why any finding is rejected.
5. Run targeted tests, the full available test suite, static checks, and security checks appropriate to the change.
6. Review the final diff for scope, secrets, licensing, data provenance, and unintended changes.
7. Use a pull request for code changes. Do not merge, deploy, or close work without owner authorization and verified checks.
8. Report exactly what changed, what was tested, what failed, and what remains blocked. Never claim a review, test, merge, deployment, or live-data verification that did not occur.

## Non-negotiable project constraints

- Use free resources and existing free tiers only. No paid AI/API, hosting, data, or infrastructure service without explicit owner approval.
- Do not add an AI provider API key, token, or secret to source code, browser bundles, commits, logs, or chat. Use server-side secret storage only when a future integration is approved.
- Do not assume DeepSeek has been technically connected to GitHub merely because it has repository access. Human/agent review and an API integration are different capabilities.
- Preserve source attribution, provider separation, event-time freshness checks, candle finality, rate limits, licensing restrictions, and explicit unavailable/partial states.
- Never label stale, cached, fallback, aggregated, estimated, or unverified observations as verified live data.
- Research and analysis only. No automated trading, order execution, or trading credential handling.
- Do not modify the separate `subediujwal/New-research` repository or deployed website. Work only in this repository unless the owner explicitly reverses that restriction.
- Treat market signals as conditional research, not financial certainty. Do not represent evidence scores as probabilities.

## DeepSeek review brief template

For each assigned review, provide:
- Scope: exact files, functions, endpoints, or commit/PR.
- Questions: mathematical correctness, data integrity, failure handling, security, and performance as applicable.
- Evidence: line references, reproducible examples, tests, and authoritative references.
- Findings: severity (critical/high/medium/low), impact, reproduction, and proposed fix.
- Verdict: approve, approve with non-blocking notes, or request changes.
- Unverified assumptions and tests that could not be run.

## Current integration boundary

This agreement documents team responsibilities and review workflow. It does not install a DeepSeek GitHub App, grant account permissions, create an API integration, or imply that DeepSeek has reviewed any code. Any such connection must be configured and verified separately, with no paid dependency unless explicitly approved.
