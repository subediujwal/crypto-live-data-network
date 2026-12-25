# AI Project Memory — Crypto Live Data Network

Last reviewed: 2026-12-25
Canonical repository: `subediujwal/crypto-live-data-network`
Active AI integration branch: `claude/integrated-feed-reliability`

> This is the durable project memory and handoff index. Update it when a material decision, verified result, blocker, branch/deployment change, or user instruction changes. Never treat an unverified claim as a completed task. Keep secrets, passwords, API keys, private tokens, and personal account credentials out of this file and all Git history.

## 1. Mission and non-negotiable operating rules

- The purpose is to give ChatGPT and compatible AI clients reliable, attributable, current cryptocurrency market evidence so research and decision support can be better informed. This is not ordinary website development and not a commercial trading product.
- The website is non-commercial. Non-commercial intent does **not** automatically grant permission to republish, redistribute, cache, or expose exchange/provider data. Record provider terms and licensing decisions before widening access.
- ChatGPT is the primary project owner and should progress autonomously within the authorized scope. Keep GitHub as the durable source of truth.
- Work sequentially: inspect repository state and prior records first; do not duplicate completed work; make focused changes; run relevant tests; inspect diffs; record evidence and update this memory and `docs/NEXT_AI_AGENT_HANDOFF.md`.
- If blocked, document exact evidence, attempted steps, impact, and the specific outside help needed. Do not invent explanations.
- User authorizes website/project code changes and merges as project work, but this does **not** authorize spending, paid services/resources, subscriptions, exchange secrets, private trading/account access, automatic orders/trading, or production deployment. Production deployments and changes to production settings remain unauthorized unless explicitly approved.
- Never claim success without direct evidence. Distinguish source review, mocked tests, local loopback tests, CI, live upstream tests, deployed service checks, and actual ChatGPT client invocation.
- Preserve venue, product, symbol, quote currency, timestamp meaning, and source provenance. Never silently substitute a different exchange, pair, product type, or stale source.

## 2. Product and architecture facts

### API repository
- Repository: `subediujwal/crypto-live-data-network`.
- Production/default branch: `main`.
- AI integration work branch: `claude/integrated-feed-reliability`.
- The AI feature branch already has project-native `app/ai_snapshot.py`, `app/ai_routes.py`, AI OpenAPI docs, request budget middleware, live verifier, tests, and `docs/AI_INTEGRATION.md`.
- `app/main.py` wires the snapshot service to existing Binance, Bybit and Coinbase adapters.
- Existing API already contains exchange adapters, cache, rate/request budgets, access-control middleware, market/research routes and provenance logic. Do not transplant the standalone server from the archive or create a parallel set of adapters/cache/circuit-breaker/server components.
- AI JSON route: `GET /api/v1/ai/snapshot/{exchange}/{symbol}`.
- Read-only MCP route: `/mcp/{token}`, with a secret token embedded in the URL. Treat this as a temporary security compromise, not OAuth. URLs can leak via browser history, copied configuration, proxy/host logs, and monitoring. Never put token values in repository docs, issues, commits, test output or this memory.
- `APP_ACCESS_MODE=private` uses HTTP Basic authentication in `app/security.py` and protects all paths except process health. Current MCP setup cannot provide Basic credentials; current guide says private mode blocks MCP. Do not disable protection to make MCP connect.
- Health endpoint proves process health only, not exchange connectivity or market-data freshness.

### Website repository
- Repository: `subediujwal/New-research`.
- Website branch: `website`.
- It is a React/TypeScript dashboard for Binance USDⓈ-M perpetual Futures, with direct browser-to-Binance Futures REST requests.
- Preserve Futures semantics; do not replace the website with the archive's spot/USD example client.
- User requirement: selecting a coin/contract opens its detailed research profile in a separate browser tab/window so the directory remains available; the profile includes candlestick chart functionality. Existing implementation already has separate-tab profiles; verify before changing.
- The website static site Render service auto-deploys commits to `website`. Do not push feature work directly to this branch. Use a separate feature branch and PR; confirm auto-deploy implications before any merge.
- The API Render service tracks `main`, auto-deploy OFF, Free plan, Singapore region; no production deploy of the AI feature branch has been performed.
- Website and API are separate deployments. The browser website does not currently consume the AI snapshot API as its primary Futures data source.

## 3. User intent and constraints learned in this conversation

- The user wants findings from project conversations recorded in GitHub so future ChatGPT sessions/agents can continue without losing context.
- The user wants a private workspace/window in the website for AI project notes and recent memory updates.
- Interpret “only you can access” as a request for confidential, restricted access, but do not promise model-exclusive identity or access. A model does not have a permanent private browser identity or autonomous secret store. The safe realizable design is an owner-controlled, authenticated private workspace that ChatGPT can use only when the user explicitly connects/provides an authorized session. The user should retain access and control.
- Never store secrets or authentication credentials in project memory. Store durable technical facts, decisions, links, test evidence, and next actions only.
- User asks to keep working and avoid deployments. No production deployment has been authorized.

## 4. ChatGPT integration availability

- The current account context for this conversation is Free.
- The current OpenAI Help Center custom MCP availability check recorded on 2026-12-25 lists Business and Enterprise/Edu for custom MCP server connections on ChatGPT web; it does not list Free, Plus or Pro in the availability section. Mobile custom MCP connection is not supported.
- Therefore custom MCP is optional, not the sole project interface. Prioritize a documented JSON endpoint and copy/paste response flow that can be used without custom MCP.
- Re-check official OpenAI docs before changing this assumption; product availability may change.
- Do not assume that ChatGPT can automatically fetch arbitrary URLs or keep a permanent session. A successful local MCP SDK test does not prove ChatGPT account registration or tool invocation.

## 5. Archive and patch reviews

### First archive: `Crypto-Live-Data-AI-Integration-Review.zip`
- 19 files inspected.
- Independent local reference-package suite: 17/17 passed with Python 3.11. Tests used fixtures and loopback HTTP/MCP; no live exchange or deployment proof.
- Standalone server duplicates existing API architecture; do not transplant.
- Archive website example was spot/USD oriented and is not compatible as a drop-in replacement for Futures dashboard.
- Findings and decisions: `docs/audits/2026-12-25-archive-integration-review.md`.

### Second archive: `Crypto-Live-Data-AI-Integration-Review(1).zip`
- 23 files inspected.
- Reported API pytest: 218 passed using fake/simulated exchange data. Eight FastAPI-dependent test modules could not be collected/run in that environment because FastAPI was missing. Do not describe 218 as full API suite.
- Reported website Node tests: 22 passed; website build reported passed.
- Official MCP Python SDK local loopback test passed with simulated data.
- Package live verifier explicitly ended `RESULT: NOT VERIFIED`: agent proxy blocked live exchange egress and simulated feed did not advance.
- API patch's existing-file blob hashes match files already on AI integration branch; do not reapply it blindly.
- Website patch base blob hashes match five modified existing files at website head `ef65a6bc03599a587bfc06477e430961fe0c8a42`; three additions. This does not replace `git apply --check`, tests, build, and diff review on a separate feature branch.
- No website patch was applied in the review. Do not push to auto-deploying `website` branch.
- Full details are in `docs/audits/2026-12-25-archive-integration-review.md`.

## 6. Known unresolved engineering findings

Source review of AI snapshot/MCP code found these issues; they are findings for regression tests, not confirmed production incidents:
1. Candle count completeness: fewer completed candles than requested can still yield status `live`; define coverage rule or return `partial`.
2. Future candle timestamp: negative age can pass the existing upper-bound freshness check; enforce bounded clock skew in both directions.
3. MCP JSON-RPC: validate protocol envelope/version and tool argument types before invoking service; malformed valid JSON may cause uncaught type errors.
4. MCP URL token exposure: URL token may leak through proxy logs/history/copied config; document and mitigate before public exposure.
5. Private-mode compatibility: Basic-auth private mode blocks MCP setup that cannot provide Basic auth; use supported OAuth or keep private memory API separate from public MCP. Never weaken owner access controls to solve this.
6. Provider licensing: unresolved. Bybit restrictions and Binance data terms were flagged in the archive review; application to each specific live API use and any redistribution must be verified. Keep access restricted pending review.

## 7. CI and deployment evidence at last recorded review

- API AI feature branch Actions exact-head runs failed quickly; step logs were unavailable, so the cause is **NOT VERIFIED**. Do not guess runner allocation or application failure.
- Latest recorded API feature branch documentation commit before this memory file: `b6eb803d0bcd43ea606a0b131a910927996911aa`.
- API production service was recorded tracking `main`, auto-deploy OFF, Singapore, Free; last listed live deploy commit `b59541ace443f72e92504773c18f96427c7bc421`. This is deployment metadata, not proof of current live endpoint health.
- Website branch head recorded at `ef65a6bc03599a587bfc06477e430961fe0c8a42`; website static site auto-deploy ON.
- No deployment, merge, live exchange verification, or ChatGPT account MCP connection was performed as part of the archive reviews.

## 8. Private AI Memory Workspace — requirements, not yet implemented

The user requested a private window in the website for ChatGPT's recent project memory. Do not claim this exists until code, tests and access controls are implemented and verified.

### Safe design
- Add a clearly labelled “Private AI Workspace” entry in the website, but serve its content through an authenticated backend, not a client-side hidden route or hard-coded password.
- Reuse or extend the API's existing access-control patterns only after inspecting them. Prefer a dedicated owner-authenticated session or OAuth-based access for the memory endpoints. Do not expose a URL bearer token as the only owner security boundary.
- The private workspace should be owner-controlled. ChatGPT may access it only through an explicit authenticated connector/session made available by the user; no model-exclusive access can be guaranteed.
- Provide a small append-only or versioned memory journal with dated entries, searchable durable project facts, decisions, unresolved blockers, test evidence, branch/commit links, and next actions.
- Separate public research/audit reports from private memory. Private memory must not be indexed in the public report catalogue or exposed through public static JSON.
- Encrypt transport (HTTPS); enforce server-side authorization on every read/write; use no-store cache headers; prevent indexing; validate input; apply request limits; record audit metadata without logging secrets; support export and deletion by owner.
- Never store exchange API keys, passwords, MCP path tokens, session cookies, or other credentials in memory entries.
- Avoid adding a paid database or service. First evaluate whether protected files/storage already available on the current API host are suitable and durable. The API Render Free service has no confirmed persistent disk in this record; do not assume local filesystem persistence survives restart/redeploy. If durable free storage cannot be safely established, keep GitHub private repository notes as source of truth and treat the website view as a read-only authenticated mirror.
- The website is currently a public static site. A frontend-only “private page” is not private: shipped JS/assets and static JSON are publicly retrievable. Do not put confidential notes in the static site bundle.

### Before implementation
- Confirm which identity provider/authentication method is available at no cost (for example GitHub OAuth if supported and configured), and whether the API repository itself is private. Do not ask the user to paste passwords or tokens into chat.
- Inspect Render storage and app access mode without changing production settings.
- Design tests proving unauthenticated requests receive 401/403, authorized owner can read/write, other identities are denied, cache headers are no-store, and private content is absent from public static assets/report catalogue.
- Implement first on a separate website feature branch and API feature branch, never on production branches; do not deploy.
- If secure durable persistence cannot be demonstrated without paid resources, keep GitHub as the canonical memory and provide an authenticated read-only view only after storage/security review.

## 9. Immediate next actions

1. Refresh both repositories' branch heads and inspect any new commits before editing.
2. Verify the latest AI branch commit and current CI run state; inspect workflow files and retrieve logs if available. Do not infer failure causes.
3. Install/use a reproducible API test environment (FastAPI and pinned dependencies) and run all tests, including the eight previously blocked modules.
4. Add focused tests and fixes for the six unresolved AI snapshot/MCP findings above.
5. Review current OpenAI MCP docs and provider licensing before enabling any external integration.
6. Stage the second ZIP's website changes on a new feature branch based on the current website head; run patch applicability, Node tests, build, and diff review. Do not merge or deploy.
7. Design and implement the private AI memory workspace only after owner-authentication and durable storage are established. Until then, this document and dated GitHub audit records are the canonical memory.
8. Prove actual exchange freshness from a live endpoint and prove ChatGPT can consume it through an available supported route. Keep separate statuses for mocked tests, live upstream verification, deployed verification, and ChatGPT client verification.

## 10. Required update format for future work

For each substantial task, append:
- Date/time (UTC)
- Repository and branch
- Starting commit and resulting commit
- Files changed
- What was inspected and why
- Tests run and exact outcomes
- Live/deployment/client evidence (or explicitly NOT VERIFIED)
- Risks, blockers, and exact help needed
- Next single actionable step

