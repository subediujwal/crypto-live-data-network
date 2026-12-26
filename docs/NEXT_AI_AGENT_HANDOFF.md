# Private AI memory blockers — current handoff

- PR #116 is a useful but stale draft; branch is 133 ahead / 260 behind current main. It is not merge-ready and must be reconciled after the current #235/#236 stack.
- The memory store correctly fails closed when the configured GitHub repository is public. The current project repo is intentionally public; create/approve a separate private repo before any token/key configuration or live persistence test.
- PR #116 weakens the current auth throttle from 5 failed attempts/60s to 8/60s. Preserve 5/60s when reapplying. Do not merge its security.py wholesale.
- The memory API/UI is not yet connected to ChatGPT through a verified MCP server or GPT Action. CoinLore's MCP adapter is an outbound client with 900s cache, not the ChatGPT integration.
- APP_ACCESS_MODE=private locks the whole website/API and needs explicit owner approval. No secrets, settings or memory writes were performed.

---

# Final PR #236 verification — 2026-12-26

- PR #236 is open, draft and mergeable against the PR #235 feature branch: https://github.com/subediujwal/crypto-live-data-network/pull/236. It depends on #235; merge/review #235 first only with explicit owner approval.
- Exact code head before this documentation-only sync: `641cbecc561eae5089eb913f15edfdd526aa9274`.
- Tests run `51964547424`: 663 backend passed, 6 skipped, 5 warnings; 53 coin-comparison passed; 46 frontend passed; JS syntax passed.
- Futures integration run `51964547391`: 54 focused tests passed plus complete 663 backend suite.
- PostgreSQL migration run `51964547501`: passed, including migration, SQLite/PostgreSQL outage/concurrency, schema and idempotency checks.
- No merge, deployment, provider flag change or live request. Browser loop requires tab open; Render Free local SQLite is ephemeral.

---

