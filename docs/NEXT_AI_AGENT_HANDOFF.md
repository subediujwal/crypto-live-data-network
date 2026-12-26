
## MCP authentication requirement

OpenAI's current developer guide expects OAuth 2.1 for authenticated MCP servers (protected-resource metadata, OAuth discovery, resource echo, PKCE S256, and token issuer/audience/expiry/scope validation). Use an established identity provider; do not roll a custom OAuth server or reuse website Basic Auth without review. Public remote MCP submissions do not accept fixed API keys/bearer tokens. No MCP endpoint/auth implementation has been created.

# ChatGPT integration blocker — current handoff

- Do not build a new GPT Action: OpenAI's current Help Center says custom GPT Actions retired 2026-12-11 across plans.
- Direct custom MCP server connections are currently documented for Business and Enterprise/Edu workspaces on ChatGPT web, and setup is web-only. A personal Plus subscription is not listed as sufficient. Verify workspace eligibility before promising ChatGPT integration.
- MCP server endpoint must be public HTTPS streamable HTTP (typically /mcp) or use Secure MCP Tunnel; use MCP Inspector for tool/auth/schema validation.
- Current repo has no ChatGPT-facing MCP server. coinlore_mcp.py is an outbound CoinLore client with 900s cache, not the ChatGPT server and not a scalping source.
- Next: build read-only market/research MCP tools with auth and rate limits, test locally with MCP Inspector, then connect only if the owner has an eligible workspace. No trade execution or memory write tools.

---

# Latest CI confirmation — 2026-12-26

Branch head a76b1e5f5b41ea6a09b44b1f65c8959a719f73c2 passed Tests runs 51965325066 and 51965322664, Futures integration run 51965325077, and PostgreSQL migrations run 51965325093. Results: 663 backend passed (6 skipped, 5 warnings), 53 coin-comparison passed, 46 frontend passed, JS syntax passed, 54 focused Futures tests passed, migration/outage/concurrency/schema/idempotency checks passed. No merge/deploy/provider enablement/live exchange request.

---

# Private AI memory blockers — current handoff

- Draft PR #116 is useful but stale (133 commits ahead / 260 behind current main); do not merge/rebase blindly.
- Current project repository is intentionally public; the memory store rejects it. Create/approve a separate private repository before configuring credentials or testing live persistence.
- PR #116 weakens current auth throttle from 5 failures/60s to 8/60s. Preserve main's 5/60s.
- The memory API/UI is not a verified ChatGPT-facing MCP server or GPT Action. The CoinLore MCP adapter is an outbound client with a 900s cache.
- APP_ACCESS_MODE=private locks the whole site/API and requires explicit owner approval. No credentials, settings or memory writes were performed.

---

# Render release checkpoint — 2026-12-26

- Backend Render service: Free, branch main, auto-deploy off, live commit bebb6355be0e75ca32a111a3af92e9c910934be9 (PR #234 Spot one-tap scanner). PRs #235/#236 are not deployed.
- Direct service env key names: APP_ACCESS_MODE, APP_ACCESS_USERNAME, APP_ACCESS_PASSWORD, BINANCE_DATA_ACCESS_ENABLED, UNIVERSE_SCAN_BINANCE_ENABLED. Values were not read. Service-level list omits linked environment groups; Futures flags, SCAN_JOB_STORAGE and AI_MEMORY_* may be group-supplied and are therefore unverified.
- No verified durable store setting; default is local SQLite on Render Free, which is ephemeral. Cooldown/job state may be lost on restart/spin-down.
- Separate Render static dashboard service auto-deploys branch website from excluded repo subediujwal/New-research. Source was not inspected or modified. This mismatch requires owner approval to correct; do not deploy/change it.
- No environment changes, deploys or live provider requests were made.

---

