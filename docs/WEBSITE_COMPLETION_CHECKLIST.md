## Base-stack Futures cooldown enforcement — 2026-12-26

- [x] Carry server-side persisted Futures cooldown enforcement into this branch; direct POST cannot bypass browser cooldown check.
- [x] Active cooldown returns 429 + Retry-After without queuing; malformed/unavailable state returns 503 fail-closed.
- [x] Memory branch exact code head 327a260 passed 688 backend, 6 skipped; 53 coin-comparison; 47 frontend; JS syntax; PostgreSQL migration.

---

## Private AI memory rebased implementation — 2026-12-26

- [x] Port encrypted GitHub snapshot store and private-only API to a fresh branch based on current main stack.
- [x] Add private-memory website UI for create/list/search/edit/delete.
- [x] Add no-store middleware and private-only read/search/write request budgets.
- [x] Preserve stricter current authentication throttle (5 failed attempts/60s), not PR #116's weaker 8/60s.
- [x] Require explicit separate memory repository setting and reject project repository target.
- [x] Add CORS preflight support/test for PATCH/DELETE and mutation header.
- [ ] Wait for exact-head CI; audit failures and rerun if necessary.
- [ ] Owner creates/approves separate private GitHub repository; configure token and Fernet key only in Render after explicit approval.
- [ ] Verify real encrypted GitHub round-trip, concurrency, key failure, unauthorized denial and no-store behavior after owner setup.
- [ ] Review and open a new PR; do not merge/deploy without explicit approval.

---

## Render Free durability — official constraints confirmed

- [x] Confirm local SQLite files are lost on Free service restart/redeploy/spin-down.
- [x] Confirm Free web services cannot attach persistent disks.
- [x] Confirm Free Postgres expires after 30 days and has no backups; Free Key Value is memory-only.
- [ ] Find a genuinely free, non-expiring durable store that is compatible with the data licensing/privacy requirements, or explicitly operate with volatile scan state and clear user warnings.

---

## Provider-use rights review — 2026-12-26

- [x] Review current Binance API Market Data Terms; record CC BY-NC-SA, derived-data, hosting/redistribution, attribution and rate-limit constraints.
- [x] Separately review Binance Vision Dataset Terms; do not assume they govern every API endpoint.
- [x] Review Bybit API Terms; record restriction on repackaging/reselling Service Data.
- [ ] Obtain provider confirmation/legal review for private personal cloud-hosted API + ChatGPT processing, or redesign so raw provider data is not hosted/redistributed.
- [ ] Keep Binance Spot, Binance USD-M Futures and Bybit data-use gates disabled until rights are confirmed.
- [ ] Add provider-specific attribution/license metadata and enforcement after permitted use is established.

---


## MCP authentication design

- [x] Confirm authenticated MCP requires OAuth 2.1, discovery metadata, resource binding, PKCE S256 and token validation.
- [x] Confirm fixed API keys/basic auth should not be assumed sufficient for authenticated public MCP submissions.
- [ ] Select an established free identity provider or keep market-data tools anonymous only after provider-use clearance.
- [ ] Implement OAuth-protected private-memory access only after owner approves the private repository and identity provider.

---

## ChatGPT integration follow-up — 2026-12-26

- [x] Check current OpenAI documentation: GPT Actions retired 2026-12-11 across plans.
- [x] Check current custom MCP availability: Business and Enterprise/Edu workspaces on web; mobile connection setup not supported.
- [x] Confirm repo currently has no ChatGPT-facing MCP server; CoinLore MCP code is an outbound client only.
- [ ] Build read-only MCP server for market snapshots, coin search/profile, Futures research, scan results and data-quality provenance.
- [ ] Add supported authentication/rate limits and test via MCP Inspector.
- [ ] Confirm owner has eligible workspace and connect/test through ChatGPT web; otherwise do not claim integration.

---

## Exact-head CI confirmation — 2026-12-26

- [x] Branch head a76b1e5f5b41ea6a09b44b1f65c8959a719f73c2: Tests runs 51965325066 and 51965322664 passed.
- [x] Futures integration run 51965325077 passed: 54 focused tests and full 663 backend suite.
- [x] PostgreSQL migrations run 51965325093 passed: migrations, SQLite/PostgreSQL outage/concurrency, schema constraints and idempotent rerun.
- [x] Frontend: 46 tests passed; coin comparison: 53 passed; JS syntax passed.
- [ ] Owner review and explicit approval of PR #235 then #236; no production merge/deploy.

---

## Private AI memory follow-up blockers — 2026-12-26

- [x] Review PR #116 encrypted store/API/UI design and runtime private-repository guard.
- [x] Confirm PR #116 is 133 ahead / 260 behind current main; keep draft and do not merge blindly.
- [x] Identify auth-throttle regression (main 5/60s vs PR branch 8/60s); preserve stricter main value.
- [x] Confirm current public repo is rejected by memory store; no memory write or credentials configured.
- [x] Confirm no ChatGPT-facing MCP server/GPT Action is included in PR #116.
- [ ] Owner creates/approves a separate private GitHub repository before live memory persistence can be configured.
- [ ] Reconcile memory feature onto current main after PR #235/#236, retaining 5/60s auth throttle.
- [ ] Design and test a supported ChatGPT-facing read-only integration; do not claim connected until verified.

---

## Render production configuration audit — 2026-12-26

- [x] Verified backend service is live on main commit bebb6355be0e75ca32a111a3af92e9c910934be9; auto-deploy is off.
- [x] Verified backend service is Free and direct environment key names without reading values.
- [x] Identified static dashboard service source mismatch: old excluded New-research repository, branch website, auto-deploy on; its source was not inspected.
- [ ] Verify whether linked environment groups supply Futures/data-use/storage flags; current direct env listing excludes group variables.
- [ ] Obtain owner approval before migrating the static dashboard service to the authoritative repository or deploying any PR.
- [ ] Verify durable free storage or explicitly accept Render Free ephemeral SQLite limitation.

---


## Private AI memory — exact-head verification — 2026-12-26

- [x] Exact-head CI Tests run `51967608610`: 685 backend passed, 6 skipped, 5 warnings; 53 coin-comparison regressions passed; 47 frontend tests passed; JS syntax passed.
- [x] PostgreSQL migration run `51967608608` passed.
- [x] Added missing `cryptography>=42` runtime dependency after first CI caught the omission.
- [ ] Owner creates/approves a separate private GitHub repository and configures secrets only after explicit deployment approval.
- [ ] Verify real encrypted GitHub persistence and private-mode deployment; do not infer from fake transport tests.

---

