

## Migrated frontend PR #102 recheck — 2026-12-26

- PR #102 head df574d66c7b2e01e6e38467d5f295d0fff3349ea is diverged from current main: 48 commits ahead / 270 behind; GitHub mergeable=false.
- Exact-head Actions runs 51775670732 (hourly archive tests), 51775670720 (root tests), 51775670716 (migrated website build) failed before runner allocation (runner_id=0, no runner name, steps=[]). No commands ran; not a source test failure and not a pass.
- PR #102 copies the old website into apps/new-research-futures-website/ but is not production. The connected Render static site still points to excluded New-research; its source was not inspected. Do not rebase blindly or switch production. Extract needed files onto a fresh current-main branch, run tests/build, resolve provider terms, then obtain explicit owner approval for Render cutover.
- PR comment added with exact evidence. No merge/deploy/repository deletion.

## Latest provider data-use API/UI change — 2026-12-26

- GET /api/v1/data-quality now has separate root data_use_status/message and per-provider data_use_status. Configured/not-checked connectivity is not confused with permission to host/relay data to ChatGPT or third parties.
- Binance Spot/Futures, Coinbase and Bybit: not cleared. CoinPaprika: personal use/no redistribution. CoinLore: clarification required (API page vs general terms conflict). Kraken: not reviewed.
- Homepage platform status now displays both the data-use warning and provider connectivity message.
- Final exact head a1bf4df97344da02e97d6b25d226d8039c7438e7: Tests 51969452732 passed (669 backend, 6 skipped; 53 coin-comparison; frontend/JS passed); Futures integration 51969452676 passed (57 focused + full backend); PostgreSQL migrations 51969452686 passed (51 checks).
- An intermediate malformed escaped-newline commit failed CI and was corrected before the passing final head. No live provider requests or provider flag changes were made; deployed flag values remain unverified. No production changes.


## Expanded provider licensing blocker — 2026-12-26

- Coinbase Market Data terms: personal/research only; no redistribution/display of raw or derived data to third parties outside the user's organization without prior written consent. Public endpoints do not grant redistribution rights. https://www.coinbase.com/en-nl/legal/market_data
- CoinPaprika: current Keyless Free tier is personal use; Enterprise alone includes redistribution. https://coinpaprika.com/api/licensing
- CoinLore: API page says free personal/commercial with attribution, but general Terms prohibit redistribution without written consent and automated bots/data mining. Resolve the conflicting scope in writing before relying on server-side relaying. https://www.coinlore.com/cryptocurrency-data-api and https://www.coinlore.com/terms-of-use
- Keep provider gates disabled pending written clarification for this cloud API + ChatGPT processing path. No provider calls or env changes made.


## Latest storage durability correction — 2026-12-26

- The scanner UI no longer recommends "durable PostgreSQL" as if Render Free offered permanent free persistence. It states Render Free has no permanent durable DB and local SQLite history/cooldowns/checkpoints may disappear on restart/spin-down/redeploy.
- `GET /api/v1/ready` now returns storage_backend, persistence, durability and durability_warning. SQLite = local_filesystem/host_dependent; external DB = external_database/not_verified until retention/backups are verified. Reachable does not mean durable.
- Added readiness/UI regression tests. Code-head CI: Tests 51969028990 passed, Futures integration 51969028933 passed, PostgreSQL migrations 51969028904 passed. Duplicate push checks 51969027081 and 51969027100 passed.
- Duplicate stale PR #225 closed in favor of canonical PR #235. No merge/deploy.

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

# Futures server-side cooldown enforcement — latest

- Found/fixed a backend gap in PR #236: POST /api/v1/scanner/futures/scan now reads persisted `binance_futures` cooldown before creating a job. Active cooldown -> HTTP 429 + Retry-After, no queued job; malformed/unavailable state -> HTTP 503 fail-closed.
- Added tests for active 418 cooldown, malformed cooldown state, storage failure and updated CSRF route double.
- Exact head `469f25523aea5bef18c3d515b534829cd5250607`: Tests run 51968336906 passed (666 backend, 6 skipped, 5 warnings; 53 coin-comparison; 47 frontend; JS syntax); Futures integration 51968336883 passed (57 focused + full backend); PostgreSQL migration 51968336904 passed. No live exchange request or deploy.

---

# Critical provider data-use enforcement gap

- `GET /api/v1/data-quality` currently discloses data-use statuses but does not enforce them. Direct provider routes can still call CoinLore, CoinPaprika, Bybit, Kraken, Coinbase and Binance Spot adapters. Binance connectivity flags are not a universal legal/data-use gate. Only the Futures scan path in the reviewed stack has a separate `BINANCE_USDM_FUTURES_DATA_USE_CLEARED` gate.
- Do not read `data_use_status=not_cleared` as proof the provider is disabled. This is a disclosure field, not a block. No live requests were made during the audit.
- Follow-up issue #238: implement default-deny per-provider data-use enforcement at network and response/cache boundaries, separate from connectivity switches; test that no upstream call or provider payload is served when clearance is absent.
- Until fixed and provider scope clarified, keep app private and do not claim cloud/ChatGPT data relay is cleared.

---

# Provider data-use enforcement — issue #238

- New branch `fix/provider-data-use-enforcement-20261226` adds default-deny gates at adapter boundaries for Binance Spot/Futures, Coinbase, Bybit, Kraken, CoinPaprika, CoinLore/MCP and optional CoinGecko.
- Network requests and cached payloads are blocked until a separate `*_DATA_USE_CLEARED=true` flag is set. Connectivity flags do not override data-use gates. Flags are owner attestations only, not legal verification.
- Local policy block returns 451, `data_use_gate=blocked`, `provider_request_made=false`, `upstream_status=null`. Genuine upstream HTTP 451 retains its upstream status.
- Exact code head `dffd61c84c3be329e2ad25a1662009bb33b8728e`: 678 backend passed, 6 skipped, 5 warnings; 53 coin-comparison; 47 frontend; JS syntax; PostgreSQL migrations/outage/concurrency passed.
- No flags/secrets/Render changes, no live provider requests, no merge/deploy. Review PR #239 after it is opened.

---


## Provider data-use exact test update

- Added cached Binance Spot universe and Futures research cache denial tests. Exact code head `be6b21cd92efb3360132bfd787506a92a19ab5be` passed Tests run `51972223263`: 679 backend passed, 6 skipped, 5 warnings; 53 coin-comparison; 47 frontend; JS syntax passed. PostgreSQL migration workflow passed on prior code head; no DB schema changes.
