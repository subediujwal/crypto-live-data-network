# 2026-12-25 — Review of Crypto-Live-Data-AI-Integration-Review.zip

## Status

**REVIEWED — reference tests pass; do not transplant the standalone server. Existing API feature branch already contains a newer, project-native AI snapshot and MCP implementation. Exact-head CI remains BLOCKED/FAILED and no deployment is authorized.**

## Archive inspection and independent test result

The owner-provided `Crypto-Live-Data-AI-Integration-Review.zip` was opened and its 19 files inspected. It contains a standalone Python REST/MCP server, a browser client example, OpenAPI/MCP specifications, deployment examples, audit/security/licensing documents, a repository-inspection script, and tests.

The archive test suite was independently run from the extracted archive using Python 3.11:

- Command: `python -m unittest discover -s tests -v`
- Result: **17 tests passed, 0 failed**, 0.521 seconds.
- Coverage includes deterministic freshness cases, mocked exchange failover, TTL/stale fallback, circuit breaker, rate limiting, REST authentication, and loopback HTTP/MCP JSON-RPC.
- This verifies the reference package against its fixtures and loopback server only. It does not verify outbound exchange access, production deployment, or ChatGPT registration.

## Repository access and current baseline

The archive's statement that both repositories could not be inspected is superseded for this review: the connected GitHub integration successfully read the repositories and exact branches.

### API repository

- Repository: `subediujwal/crypto-live-data-network`
- Default branch: `main`
- Feature branch: `claude/integrated-feed-reliability`
- Feature branch head inspected: `ae8776667cd7070a8770651496f2c1b1cc799dcd`
- Parent: `7ac3ea5889cc6a107f72bc596fe8fbc431dc7d0f`
- The feature branch already adds `app/ai_snapshot.py`, `app/ai_routes.py`, an AI snapshot OpenAPI document, request budgets, a live-verification script, tests, and `docs/AI_INTEGRATION.md`.
- `app/main.py` wires the AI routes to the existing Binance, Bybit, and Coinbase adapters.
- The existing API already has substantial research, recent-trade, candle, analysis, source-provenance, access-control, and request-budget functionality. Do not replace it with the archive's standalone core.

### Website repository

- Repository: `subediujwal/New-research`
- Website branch inspected: `website`
- Branch head: `ef65a6bc03599a587bfc06477e430961fe0c8a42`
- The website README and `src/App.tsx` show that the current dashboard is a Binance USDⓈ-M perpetual Futures research application whose browser calls Binance Futures REST endpoints directly.
- The archive's website helper is a spot-ticker client (USD pairs) and is not a drop-in replacement for the Futures dashboard. A website integration would need a separately scoped design that preserves the Futures product, venue semantics, signals, and existing UI.

## Architectural comparison and decisions

1. **Do not copy `implementation/crypto_live_core.py` into the API repository.** It would introduce a second HTTP server, exchange adapters, cache, circuit breaker, rate limiter, response envelope, and MCP surface beside existing project-native implementations.
2. **Prefer the existing project-native AI snapshot service.** Its explicit exchange parameter and no-cross-venue-substitution behaviour fit the project's provenance rule better than the archive's automatic Coinbase → Kraken → Binance failover.
3. **Do not transplant `website_client_example.js` as-is.** It requests spot ticker data and cannot replace the website's Binance Futures market-data path.
4. **Do not use the archive's Render example unchanged.** It selects Oregon, while the existing API service has been documented in Singapore; region changes can alter exchange reachability and require a separate evidence-based decision.
5. **Retain the archive's useful ideas as review inputs:** explicit timestamp semantics, fail-closed freshness, stale labeling, bounded request bodies, read-only MCP tools, provider attribution, cold-start disclosure, and licensing cautions.
6. The archive's OpenAI/Render platform statements are not accepted solely on the basis of the archive. Recheck current official documentation before any account or hosting configuration change.
7. Non-commercial intent does not establish redistribution permission. No provider licensing clearance is recorded by this review.

## Findings requiring follow-up in the existing AI integration

Source review of `app/ai_routes.py` and `app/ai_snapshot.py` identified these items for focused regression tests and correction before approval:

- **Candle count completeness:** `SnapshotService._candles()` can return fewer completed candles than requested; the status calculation can still report `live` if the remaining candles are continuous and current. A short result should be explicitly partial (or the contract should clearly define minimum coverage).
- **Future candle timestamps:** candle freshness currently checks only `age <= interval + grace`. A future-dated close time produces a negative age and can pass. Enforce a bounded lower clock-skew limit as well as the upper age limit.
- **MCP request validation:** validate the JSON-RPC envelope/version and tool argument types before calling the service; malformed but valid JSON values can currently reach code paths that raise uncaught type errors.
- **MCP token exposure:** the feature branch uses `/mcp/{token}` because the custom MCP UI cannot send an arbitrary static API-key header. The token is therefore a URL secret. Uvicorn access-log redaction does not prove that Render/proxy/other logs, copied URLs, browser history, or workspace configuration cannot expose it. Treat this as a documented temporary risk, not OAuth-equivalent protection. Do not expose private endpoints through this mechanism.
- **Private access compatibility:** the existing global Basic-auth middleware protects MCP in private mode, but the ChatGPT custom MCP UI cannot supply that Basic-auth credential. The current integration guide correctly records that private mode prevents this MCP connection; a supported OAuth design is needed for owner-restricted access.

These are source-review findings, not claims that a production exploit or incorrect live response has been observed. Add focused tests for each before marking them fixed.

## CI, merge, and deployment state

- The feature branch has no open pull request at the time of this review.
- GitHub Actions run **51757192936**, on the exact feature head above, completed with conclusion **failure**. A retry (attempt 2) also failed within seconds. The available job response contained no step details or logs, so the failure cause is **NOT VERIFIED**; do not label it a code/test failure or a runner-allocation failure without evidence.
- The log-download endpoint returned no available log artifact. Exact-head CI is therefore still a blocking gate.
- No merge, production setting change, or deployment was performed by this review.
- Live exchange responses, Render production endpoint behaviour, ChatGPT custom MCP registration, and actual tool invocation remain **NOT VERIFIED**.

## Render configuration cross-check (read-only)

Render workspace inspection confirmed the deployment split:

- API service `crypto-live-data-network-api` (`srv-dcme15bl550s738dak50`) tracks `main`, has auto-deploy OFF, uses the Free plan in Singapore, and is publicly reachable at `https://crypto-live-data-network-api.onrender.com`.
- Its latest listed live deployment is commit `b59541ace443f72e92504773c18f96427c7bc421` (2026-12-24), not the AI integration feature branch.
- Website service `new-research-market-dashboard` (`srv-dcmlnjjrjlhs73cb4870`) tracks `website`, auto-deploys on commits, and is a public static site.
- Therefore, the feature-branch AI snapshot/MCP code is not deployed. No deployment was triggered. This was a configuration/deploy-history check, not a live HTTP market-data probe.

## Follow-up review of the second owner-provided ZIP (2026-12-25)

The uploaded `Crypto-Live-Data-AI-Integration-Review(1).zip` contains 23 files and a later two-repository patch set. This review distinguishes evidence in the package from independent repository checks.

### Test evidence included in the package

- API pytest: **218 passed in 1.81s** (simulated/fake exchange fixtures).
- The package separately records full-suite collection blocked for eight FastAPI-dependent test modules because FastAPI was not installed in that test environment. Therefore, 218 passing tests are not evidence that every API integration test ran.
- Website `npm test`: passed; 22 Node tests recorded.
- Website build: the package links a successful GitHub Actions build. Browser before/after tests use simulated Binance responses.
- Official MCP Python SDK connected to a local loopback server and called the read-only tool successfully, but the returned market data was simulated.
- The package's live verifier ended **RESULT: NOT VERIFIED**: it could not reach the exchange through the agent network proxy, and its simulated feed did not advance between reads. No live exchange verification is established.

### Patch-to-repository comparison

- API patch's modified-file blob hashes match the current `claude/integrated-feed-reliability` branch for the existing files; the new AI files are already present there. Treat the API patch as represented in the current feature branch, not as a second patch to apply blindly.
- Website patch base blob hashes match the current `website` branch for all five modified existing files (`.github/workflows/website-build.yml`, `scripts/test-research-engine.mjs`, `src/App.tsx`, `src/research-engine.d.ts`, `src/research-engine.js`). Three other files are additions. This supports that the patch was based on the inspected website head, but is not a substitute for running `git apply --check` and the complete website test/build suite on a separate feature branch.
- Current website head at review: `ef65a6bc03599a587bfc06477e430961fe0c8a42`. Render auto-deploys the `website` branch. Do not push this patch directly to `website`; stage and validate it on a separate branch first.
- No patch was applied to the website repository in this follow-up review.

### Current official ChatGPT custom MCP availability

OpenAI Help Center article `https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt` currently says custom MCP server connections and full MCP support are available for ChatGPT Business and Enterprise/Edu on ChatGPT web. It does not list Free, Plus, or Pro in its availability section. The troubleshooting article says Free and Go accounts do not have plugin extensions. Mobile custom MCP connection is not supported. The owner account for this conversation is currently shown as Free; do not plan on an MCP connection being available on this account. Keep the JSON response/paste workflow usable without custom MCP. Recheck official documentation if the account plan or product availability changes.

## Next actions

1. Resolve why GitHub Actions fails to start/complete and obtain a successful exact-head run.
2. Add regression tests for candle count completeness, future-dated candle timestamps, JSON-RPC envelope validation, and malformed tool argument types; then fix any confirmed defects.
3. Re-review the MCP URL-token exposure and decide on a supported OAuth design before exposing owner-only data.
4. Run live, read-only checks for each supported venue from an allowed network; preserve exchange identity and verify event timestamps against receipt time.
5. Confirm provider terms for the intended private AI research use and any public website display separately.
6. Keep the API and website integration work separate until a Futures-compatible consumer contract is designed and tested.
7. Do not merge or deploy until exact-head CI, diff review, licensing/access decisions, and owner deployment authorization are satisfied.

## Safety and project constraints

No paid resources, spending, secrets, exchange credentials, automated trading, order placement, production configuration changes, or deployment were used or authorized by this review.