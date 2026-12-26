
## Expanded provider licensing review — 2026-12-26

- [x] Coinbase terms reviewed: personal/research use; third-party redistribution of raw and derived data needs prior written consent.
- [x] CoinPaprika Free reviewed: personal use only; redistribution reserved for Enterprise.
- [x] CoinLore API product statement and general terms compared; apparent conflict on redistribution and automated use documented.
- [ ] Obtain provider clarification for private cloud-hosted API + ChatGPT processing, or redesign data flow to remain owner-local.
- [ ] Keep provider data-use gates disabled until exact permitted use is clear.

---


## Storage durability correction — 2026-12-26

- [x] Remove misleading recommendation to use an unspecified durable PostgreSQL database on Render Free.
- [x] Show clear warning that Render Free has no permanent durable DB and local SQLite state may disappear after restart/spin-down/redeploy.
- [x] Expose storage persistence/durability metadata in readiness API without secrets.
- [x] Add tests distinguishing storage reachability from durability verification.
- [x] Exact code-head CI passed: Tests, Futures integration, PostgreSQL migration workflow.
- [x] Close duplicate recovery PR #225; canonical review remains PR #235.
- [ ] Select an owner-approved free, non-expiring durable storage option or explicitly accept volatile scan history.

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

## Futures server-side cooldown enforcement — 2026-12-26

- [x] Server rejects Futures scan POST while persisted provider cooldown is active (429 + Retry-After; no job created).
- [x] Server fails closed with 503 if cooldown state is malformed or unavailable.
- [x] Added active-cooldown, malformed-state, storage-failure and route-fixture regression tests.
- [x] Exact-head CI passed: 666 backend, 6 skipped; 57 focused Futures integration; 47 frontend; JS syntax; PostgreSQL migration workflow.
- [ ] Keep provider gates disabled until written data-use clearance and deployment review.
- [ ] Verify actual cooldown persistence across Render restart; Render Free SQLite is ephemeral.

---

## Private AI memory workspace — PR #237

- [x] Rebased encrypted memory store/API/UI onto current scanner stack; prior exact code-head CI passed (688 backend, 6 skipped; 47 frontend; 53 coin-comparison; PostgreSQL migration).
- [x] Preserved stricter 5 failed-auth attempts/60s; explicit separate private repo required; public project repository rejected.
- [x] Added CORS mutation preflight and request-budget regressions.
- [ ] Re-run exact-head CI after synchronizing latest Render Free storage readiness changes.
- [ ] Owner creates/approves separate private GitHub repo and configures secrets only after explicit deployment approval.
- [ ] Verify real encrypted persistence, private-mode auth and concurrency against private repo.

---

