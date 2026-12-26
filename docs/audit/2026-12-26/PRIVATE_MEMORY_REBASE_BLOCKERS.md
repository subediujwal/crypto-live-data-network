# Private AI memory workspace — rebase blockers and security review

Date: 2026-12-26

## Current state

Draft PR #116 (feat/private-ai-memory-workspace-20261225) contains a useful implementation but is not merge-ready. It is 133 commits ahead and 260 commits behind current main. Do not merge or rebase blindly.

## Controls already present in the draft

- Fernet authenticated encryption of a bounded snapshot before GitHub Contents API writes.
- Runtime repository metadata check requires private=true; the current public project repository is rejected before Contents access.
- No plaintext disk cache or local unencrypted fallback.
- Owner-only REST API with private-mode guard, Basic authentication, mutation custom header, request budgets and no-store middleware.
- GitHub blob SHA optimistic concurrency; stale writes return conflict.
- UI supports create/list/search/edit/delete and avoids localStorage/sessionStorage for memory content.
- Tests use a fake GitHub transport and verify ciphertext, CRUD, conflicts, wrong-key failure and API auth/CSRF behavior. These do not prove real GitHub persistence.

## Blockers and findings

1. Private repository prerequisite: current project repository is intentionally public. The draft's default AI_MEMORY_GITHUB_REPOSITORY points to the public project repo, but its runtime guard correctly rejects it. A separate owner-created private repository is required. No token/key is configured and no memory has been written.
2. Stale branch: 133 commits ahead / 260 behind current main. Reconcile after the current #235/#236 stack; do not merge the draft wholesale.
3. Authentication regression: current main enforces 5 failed Basic-auth attempts per 60 seconds. PR #116 changes this to 8 per 60 seconds. This weakens the existing control. Preserve the stricter 5/60s threshold.
4. Global access impact: APP_ACCESS_MODE=private protects the entire dashboard and API, not only the memory workspace. Enabling it is a production-wide change requiring explicit owner approval.
5. No ChatGPT integration: PR #116 adds a REST API and website UI, not a verified ChatGPT-facing MCP server or GPT Action. The existing coinlore_mcp.py is an outbound client to CoinLore's MCP server and uses a 900-second cache; it is not the ChatGPT connector and is too stale to be treated as scalping live data.
6. No live persistence verification: fake-transport tests do not verify actual private-repository permissions, token scope, Render environment variables or remote writes. A real test requires the owner's separate private repository and secrets configured through the hosting dashboard, not chat.

## Safe next steps

- Owner creates or approves the name of a separate private GitHub repository.
- Reconcile only the memory files/routes/UI/tests onto latest main after PR #235/#236 review; retain main's 5/60s auth throttle.
- Keep APP_ACCESS_MODE=private and memory credentials unset until the owner explicitly approves production configuration.
- Add and test a supported ChatGPT-facing read-only integration separately. Do not claim it is connected until the owner configures and verifies it.

No secrets, settings, repo visibility or deployment were changed.
