## Base-stack scanner correction

The base stack includes the server-side Futures cooldown check: POST refuses active cooldown (429 + Retry-After, no job) and fails closed if state is malformed/unavailable (503). Exact base head 469f255 tests 666 backend + 6 skipped, 57 focused Futures, 47 frontend; PostgreSQL migration passed. This same code was ported to the memory branch, whose exact code head 327a260 passed 688 backend + 6 skipped, 53 coin-comparison, 47 frontend, and PostgreSQL migration.

# Private AI memory continuation — rebased branch

- Fresh branch: `feat/private-ai-memory-workspace-rebased-20261226`, created from current scanner stack. This avoids stale PR #116's 133-ahead/260-behind base.
- Ported encrypted GitHub store, API/router, no-store middleware, owner UI/JS/CSS, private-only request budgets and storage/API/frontend tests.
- Security fixes beyond PR #116: preserve main's 5 failed auth attempts/60s (not 8); require explicit `AI_MEMORY_GITHUB_REPOSITORY`; reject `subediujwal/crypto-live-data-network` as the memory target; CORS now allows PATCH/DELETE and `X-CLDN-Memory-Request` for the configured dashboard origin, with preflight test.
- Exact-head CI is pending; do not mark tests passed until it finishes. No secrets, private repo, memory write, Render env change, merge or deployment.
- Owner prerequisite remains: create/approve a separate private GitHub repository; then configure fine-grained token + Fernet key in hosting dashboard only after review and explicit deployment approval. Do not paste secrets into chat.
- Current auth throttle is process-local, 5 failed attempts/60s. Private mode protects the entire app. Provider data-use gates remain disabled.

---

## Render Free durability (official docs checked)

- https://render.com/docs/free confirms Free web-service filesystems are ephemeral and local SQLite is lost on restart/redeploy/spin-down; Free web services cannot attach persistent disks.
- Free Postgres is 1 GB, expires after 30 days and has no backups; Free Key Value is in-memory only and loses state on restart.
- Therefore do not describe current SQLite jobs/cooldowns as durable or restart-safe. Do not provision a 30-day database as a permanent solution. Any replacement must be free, non-expiring, privacy-safe and allowed by provider terms.

# Provider-use rights blocker — current handoff

- Official Binance API Market Data Terms v1.0 updated 2026-12-04: https://bin.bnbstatic.com/static/cms/cg08ou2ak0tn7mcplvfg/file/357e770240217327e18cb0709bffb5012253c00efaa7b52eb96add4d2fdb99c9.pdf . Terms govern derived charts/models/indicators; include CC BY-NC-SA 4.0, limited research/non-commercial scope, prohibition on hosting/repackaging/reselling datasets or derivative feeds, attribution/share-alike for redistributed derivative works and strict rate-limit/automated access requirements.
- Binance Vision Dataset Terms v1.1 (2026-12-21) are separate and apply to Vision datasets: https://github.com/binance/binance-public-data/blob/master/TERMS_AND_CONDITIONS.md . They expressly distinguish own-account personal trading from giving datasets/results to third parties; do not conflate them with API Market Data Terms.
- Bybit API Terms prohibit repackaging/reselling API or Service Data and commercial exploitation: https://www.bybit.com/common-static/compliance/legal/BYBIT/df1923006718fbba8ba70d7d762b9866.pdf . Public endpoints do not equal blanket relay/hosting rights.
- This is not a legal determination. Keep provider gates disabled pending confirmation that the exact private, personal, non-commercial, ChatGPT-assisted cloud processing use is permitted, or redesign data flow to avoid hosting/redistributing provider data. No provider calls or setting changes were made.

---

# Provider-use rights blocker — current handoff

- Official Binance API Market Data Terms v1.0 updated 2026-12-04: https://bin.bnbstatic.com/static/cms/cg08ou2ak0tn7mcplvfg/file/357e770240217327e18cb0709bffb5012253c00efaa7b52eb96add4d2fdb99c9.pdf . Terms govern derived charts/models/indicators; include CC BY-NC-SA 4.0, limited research/non-commercial scope, prohibition on hosting/repackaging/reselling datasets or derivative feeds, attribution/share-alike for redistributed derivative works and strict rate-limit/automated access requirements.
- Binance Vision Dataset Terms v1.1 (2026-12-21) are separate and apply to Vision datasets: https://github.com/binance/binance-public-data/blob/master/TERMS_AND_CONDITIONS.md . They expressly distinguish own-account personal trading from giving datasets/results to third parties; do not conflate them with API Market Data Terms.
- Bybit API Terms prohibit repackaging/reselling API or Service Data and commercial exploitation: https://www.bybit.com/common-static/compliance/legal/BYBIT/df1923006718fbba8ba70d7d762b9866.pdf . Public endpoints do not equal blanket relay/hosting rights.
- This is not a legal determination. Keep provider gates disabled pending confirmation that the exact private, personal, non-commercial, ChatGPT-assisted cloud processing use is permitted, or redesign data flow to avoid hosting/redistributing provider data. No provider calls or setting changes were made.

---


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


## Private memory CI result

- Branch `feat/private-ai-memory-workspace-rebased-20261226`, exact verified head `d0ca4a0b809924ced7c1a3938a3fc6dde05ec7f0`.
- Tests run `51967608610`: 53 coin-comparison tests passed; 685 backend tests passed, 6 skipped, 5 warnings; frontend 47 passed; JavaScript syntax passed.
- PostgreSQL migration run `51967608608`: passed migrations, SQLite/PostgreSQL outage/concurrency tests, schema constraints and idempotent rerun.
- First CI attempt failed because cryptography was missing from project dependencies; fixed in `pyproject.toml` and verified on exact new head.
- CI uses a fake GitHub transport; real private-repository persistence remains unverified. Owner must create/approve a separate private repository and configure secrets in Render only after explicit deployment approval.
