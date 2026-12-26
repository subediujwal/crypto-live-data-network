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

