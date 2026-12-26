# AI Project Memory — Crypto Live Data Network

Last updated: 2026-12-26

## Mission and restrictions
Build a reliable, secure cryptocurrency market-data and research workspace for ChatGPT decision support. Research only: no automated trading or order placement. Never spend money, create paid resources, expose secrets, weaken security, or merge/deploy production without explicit owner approval. Never claim stale, fallback, cached, simulated or incomplete data is verified live.

## Current production baseline
- Main branch: `main`; repository: `subediujwal/crypto-live-data-network`.
- Website is served by FastAPI with native HTML/CSS/JavaScript.
- Existing Top 100 endpoint: `GET /api/v1/coins/top-market-cap` (aggregated CoinPaprika with labelled CoinLore fallback).
- Existing venue-native BTC/ETH price endpoints: `GET /api/v1/last-trade/coinbase/{product_id}?max_age_seconds=30`.
- Existing homepage previously showed only a workspace introduction. Existing research sections include Global Coin Search, Top 100, Coinbase candles, exchange comparison, Technical Analysis, Futures research and conditional BUY/SELL/HOLD scenarios.
- Existing conditional signal evidence scores are not probabilities. The homepage must not imply predictive accuracy.

## Owner priority: homepage redesign
- Feature branch: `feat/homepage-market-dashboard-20261225` based on main.
- Dark, responsive market-dashboard layout inspired by owner screenshots from CoinMarketCap, Binance, Kraken and Polymarket.
- Displays Coinbase BTC/ETH latest-trade prices and status labels; Top 100 market leaders; Top 100-scoped 24h gainers/losers; research, charts and search shortcuts.
- Market movers use the existing Top 100 aggregated response only, exclude known stablecoins, and show source/receipt time. They are not represented as universal market movers or executable exchange prices.
- No total global market-cap figure is invented; no hardcoded sample prices; no new provider/API key; no background polling or trading features.
- Modified: app/web/index.html, app/web/app.js, app/web/styles.css, tests/frontend_market_data.test.cjs, plus project docs.
- Frontend regression tests are authored but exact-head execution remains pending. Do not call them passed until CI or local test execution proves it.
- No production merge/deployment performed.

## Existing unresolved work
- Hourly research page previously returned HTTP 503 / not scheduled in owner screenshots; production still requires separate diagnosis.
- Top 10,000 page previously stuck at 0/100; its browser UI is retired in current main. Do not restore the heavyweight directory.
- Technical Analysis candle finality metadata needs server-time verification and better provenance UI.
- GitHub Actions has previously failed before runner allocation with empty steps; if repeated, document as infrastructure failure, not test failure.
- Public data redistribution/licensing must be cleared before commercial/public release.

## Next steps
1. Inspect exact homepage feature diff and run node --check, frontend test suite, and full backend pytest on the exact branch head.
2. Fix any test or UI regressions; add test evidence to this memory, checklist and handoff.
3. Perform browser smoke checks at iPhone and desktop widths, including provider failures and stale data.
4. Create/update a draft PR for owner review. Keep production merge/deployment blocked until explicit approval.
5. Resume other website checklist items sequentially after homepage review.


## PR #100 and CI runner status — 2026-12-25
- Draft PR #100 opened: https://github.com/subediujwal/crypto-live-data-network/pull/100 (head `87e1b21a83268c1081332842b4ef028d2a7650cd`, base main). It is not merged and production is unchanged.
- Exact-head Actions runs `51762760339` and `51762862028` completed as failure with job `steps: null`; run `51762892983` also initially failed with zero steps. These failures occurred before test execution. A retry of the latest run was queued as of this checkpoint (`job 160022169106`, status queued); recheck before reporting a final result.
- Therefore JavaScript syntax, frontend regression tests and full backend pytest are NOT VERIFIED. Do not infer pass/fail of source tests from a runner allocation failure.
- Browser validation on iPhone Safari/desktop and live endpoint verification remain pending. No deployment or merge.


## CI retry result — 2026-12-25
- Retry of run `51762892983` finished as failure; job `160022169106` again exposed `steps: null` / no executed steps. This confirms the run did not reach checkout, Node syntax validation, frontend tests or pytest. It is a GitHub runner/setup blocker, not a test assertion failure.
- Automated verification remains NOT VERIFIED. Request owner to inspect free GitHub Actions runner availability if this continues; no paid upgrade is authorized.


## Homepage coin-profile navigation audit — 2026-12-25
- Additional source review found a real integration mismatch: the primary CoinPaprika Top 100 uses slug-style provider IDs, while the existing `/asset/{id}` research page and CoinLore research endpoint require numeric CoinLore IDs. The initial homepage row click handler silently rejected slug IDs.
- Fixed in `app/web/app.js`: homepage row clicks now open a blank tab synchronously (to preserve the user gesture), resolve the exact ticker through the existing keyless CoinLore directory search, require a numeric matching CoinLore ID, and then navigate to the existing detailed research profile. If no exact match exists or search fails, the tab closes and the dashboard shows an explicit unavailable status. Numeric CoinLore fallback IDs continue to open directly.
- Added regression assertions in `tests/frontend_market_data.test.cjs` for the slug-to-numeric profile resolution and safe no-match handling.
- This improves best-effort navigation but does not guarantee every CoinPaprika asset has a CoinLore profile; unsupported assets must be reported unavailable, never silently misrouted.
- Source audit and tests are updated; automated execution is still blocked because Actions jobs terminate with runner ID 0 and zero steps.


## Latest verification checkpoint — 2026-12-25
- JavaScript parse check performed against the exact branch source using the available V8 parser: `app/web/app.js` syntax OK; `tests/frontend_market_data.test.cjs` syntax OK. This is syntax validation only, not test execution.
- Latest PR Actions run `51763429200` failed before starting a runner. Its job payload reports `runner_id: 0`, empty `runner_name`, and `steps: []`; no checkout/install/Node/pytest command ran. The blocker is runner provisioning/account-level GitHub Actions infrastructure, not a failing assertion.
- Source-level structural checks remain: 101 unique HTML IDs, 18 balanced section open/close pairs, CSS brace balance zero, existing Coinbase and Top 100 endpoint references, homepage bootstrap, and responsive theme selectors.
- Added a follow-up fix for CoinPaprika slug IDs: homepage coin rows resolve exact symbols to numeric CoinLore research IDs through the existing search endpoint before opening `/asset/{id}`; unmatched profiles are explicitly unavailable. Tests were added, but execution remains blocked.
- PR #100 remains draft and unmerged. No production deployment. Browser visual validation and real production endpoint checks remain outstanding.


## Homepage responsive visual refinement — 2026-12-25
- Updated `app/web/styles.css` with a scoped dark market-terminal visual system aligned with the user's CoinMarketCap/Binance/Kraken/Polymarket reference screenshots: dark top bar/search, high-contrast market cards, improved asset rows, dark gainers/losers panels, dark footer and mobile bottom navigation.
- Added phone-specific layout rules: two-column BTC/ETH live cards, full-width data-integrity strip, compact market leader rows, stacked movers, responsive research actions, safe-area bottom navigation, and narrow-screen adjustments down to 380px.
- All overrides are scoped to `body:not([data-view])`; the existing individual research views retain their separate styling.
- Added a frontend regression test for the dark homepage shell and mobile breakpoints.
- Verification: `app/web/app.js` and `tests/frontend_market_data.test.cjs` parse successfully; CSS braces balanced (560/560); HTML has 101 unique IDs. This is static/syntax verification only. GitHub Actions test execution remains blocked by the previously recorded runner provisioning issue; no browser screenshot test was performed.


## Homepage data-integrity follow-up — 2026-12-25
- Reviewed the homepage market-board renderer on the correct feature branch.
- Found that JavaScript numeric coercion treated a missing 24h percentage change (null) as zero, which could display a false 0.00% change and allow incomplete records into the movers pipeline.
- Updated renderHomeMarketBoard() to treat null, undefined, empty and non-finite 24h changes as unavailable; missing-price rows are excluded rather than coerced to zero. Movers now use the same validated change parser for filtering and sorting.
- Added a focused frontend regression test covering null change, null price, stablecoin exclusion and correct positive/negative movers.
- Exact-head automated execution is still required; previous GitHub Actions failures occurred before runner allocation and did not execute tests. No merge or production deployment.


## Exact-head CI result after homepage integrity follow-up — 2026-12-25
- Updated feature head: 71ed79b8f58bb76b6d557bf9581250e3c5cf23f1.
- Push workflow run 51766064172 completed as failure; its job 160032180353 has steps=null and no runner execution. No dependency installation, JavaScript syntax check, frontend test or backend pytest ran.
- This is another runner provisioning/infrastructure failure, not a code test failure. Exact-head automated verification remains NOT VERIFIED.
- Do not spend money or upgrade Actions. Keep PR #100 draft and production unchanged until the owner approves release and CI can execute.


- Follow-up exact-head push run 51766162647 on commit 19ff69b2351881a6d17bd70a643b09998dd31a09 also terminated before runner allocation; job 160032497461 returned steps=null. No commands ran. Automated tests remain NOT VERIFIED.

- Documentation-only head 9996dd3a1c3ef162bbfe456a714518979ea08e87 also triggered workflow 51766230563; job 160032717007 completed failure with steps=null. This confirms runner allocation remains unavailable; no tests ran.


## 2026-12-25 — Homepage dashboard release (owner-authorized)
- Owner explicitly authorized merging PR #100 and deploying to the original production URL: https://crypto-live-data-network-api.onrender.com/.
- Confirmed repository: subediujwal/crypto-live-data-network; PR #100 (feat: redesign homepage as dark crypto market dashboard) was marked ready and squash-merged successfully.
- Merge commit: 5d40f46b5c4d5525d1bfde9d41b88ff7fb0c5b6d. The exact merged commit was checked out by the original Render service from branch main.
- Original Render service: srv-dcme15bl550s738dak50; autoDeploy remains disabled. Manually triggered deploy dep-dcn3tv56e07s73eoa8lg. Render build succeeded and deploy status is live; deploy-ended event reports succeeded at 2026-12-25T10:02:15Z.
- Release contents: responsive dark market-dashboard homepage, Coinbase BTC/ETH latest-trade cards, source-labelled Top 100 market leaders and movers, explicit freshness/provenance, coin profile navigation, and nullable price/change integrity handling.
- Verification limitation: GitHub Actions exact-head run 51766287625 failed before runner allocation; job 160032903888 has steps=null. Automated tests were NOT executed and must not be reported as passed. Prior source-level syntax/static checks remain the only local verification.
- Post-deploy discrepancy requiring follow-up: the web retrieval inspection of the public root URL still returned the previous research-first homepage content even after Render reported the new commit live. This may be retrieval/cache staleness, but end-user browser rendering has not yet been independently confirmed. Ask owner to hard-refresh / use a private tab and capture screenshot if old view persists; then inspect actual response/cache/static asset paths before further changes.
- Do not redeploy for documentation-only commits; Render autoDeploy is off. Do not modify the separate New-research repository.


## 2026-12-25 — Private AI memory workspace implementation

- New feature branch: feat/private-ai-memory-workspace-20261225, based on the latest inspected main commit 69b7a359d9eedda99ad4870e6d3076c95fa8c687. No merge or deployment was performed.
- Added app/memory/store.py and app/memory/api.py. The service stores a bounded JSON snapshot, encrypts it with Fernet before sending it to the private GitHub branch private-ai-memory-store, and exposes private-only CRUD/search/status routes at /api/v1/private-memory/.
- The API requires APP_ACCESS_MODE=private and the existing HTTP Basic middleware. Mutations additionally require X-CLDN-Memory-Request: 1. Private memory routes have separate process-local budgets: 30 reads/minute and 12 writes/minute.
- GitHub blob SHA is used for optimistic concurrency. Concurrent stale writes fail with HTTP 409 instead of overwriting a newer snapshot. No local file, SQLite, plaintext in-process fallback, or paid database is used.
- Added a browser workspace, API/store regression tests, project docs and a safe .env.example template with secrets commented out. The live Render service configuration was not changed and remains public.
- Important limits: GitHub commit history retains prior encrypted snapshots; delete removes the entry from the current snapshot but does not guarantee cryptographic erasure. Losing the Fernet key makes stored memories unrecoverable. Existing Basic auth is shared-password access control, not individual accounts or MFA.
- Verification status: NOT VERIFIED. The focused storage/API tests and full backend/frontend suite have not yet executed. GitHub Actions runner allocation is an existing blocker (runner_id=0, no steps). No CI pass is claimed.
- ChatGPT connection: the existing connected GitHub app remains the immediate supported route for project docs. Direct custom-MCP connections are not available on the owner's current Free plan per current OpenAI help documentation; the REST/OpenAPI surface is a foundation for a future eligible MCP app, not a claimed live ChatGPT connection.
- Next: local checkout/runtime or healthy no-cost GitHub runner is needed to run exact-head tests; then conduct code/security review. Owner-side secrets and a deployment approval are required before verifying hosted private memory.


## 2026-12-25 — Private memory PR #116 and exact-head CI checkpoint

- Draft PR #116: https://github.com/subediujwal/crypto-live-data-network/pull/116, base main, branch feat/private-ai-memory-workspace-20261225, exact head 637238f42fc102e79372da267a1c7be802547e55. PR is open and unmerged; production remains untouched.
- Compare against main: 29 commits ahead, 0 behind, 23 changed files. The diff includes the encrypted private store/API, private memory UI, dedicated tests, dependencies, request budgets and setup/documentation updates.
- Exact-head push run 51800950816 / job 160143802227 completed failure before runner allocation: runner_id=0, runner_name empty, steps=[]. No checkout, install, pytest, Node syntax check or frontend test ran.
- Exact-head PR run 51801121750 / job 160144355854 was queued at the latest status check, with runner_id and steps not yet assigned. Recheck it before reporting; no CI pass is claimed.
- Required owner assistance remains a no-cost check of repository/account Actions enablement and hosted runner capacity, or an authorized local checkout/runtime capable of Python 3.11+ and Node 22. Do not purchase capacity or change billing/secrets.


### Continuation audit — missing branch and private route fail-closed corrections (2026-12-25)
- [x] The encrypted store now treats a missing file as a new empty store only after verifying that the configured GitHub repository branch is accessible. A missing/inaccessible branch returns a storage-unavailable error rather than falsely reporting a healthy empty store.
- [x] Added a regression for inaccessible storage branch and updated the fake GitHub transport to model the branch preflight.
- [x] Reordered PATCH and DELETE dependencies to check private mode before the mutation header, matching POST. Extended API regression coverage to require HTTP 404 for all private-memory route families while app mode is public.
- [ ] These regression tests remain NOT VERIFIED because GitHub Actions still fails before runner allocation. Do not claim code-test success until a runner executes them.


### Latest CI evidence after memory branch-validation and access-order fixes — 2026-12-25
- Current documented feature head: fdd352590275f9e97d074e10c89cb627143ea0be.
- PR #116 remains draft/open/unmerged. The latest inspected push run 51801446896 / job 160145379219 completed failure before runner allocation; the raw job has runner_id=0, empty runner_name and steps=[]. The most recent PR run 51801431699 / job 160145332410 showed the same result.
- No checkout, dependency installation, pytest, Node syntax validation or frontend test ran. The exact branch test suite remains NOT VERIFIED. This is the existing repository/account Actions runner allocation blocker, not an assertion failure.
- The next unblock is owner-side verification of repository/account Actions settings and hosted-runner availability at no cost, or an authorized local checkout/runtime with Python 3.11+ and Node 22. Do not buy runner capacity or modify billing/secrets.


### 2026-12-25 — Private-memory search privacy hardening
- Changed private-memory search from GET query parameters to POST JSON body so potentially sensitive search terms are not placed in request URLs, browser history, proxy access logs or URL telemetry.
- Added a dedicated private-only 30/minute search budget; search is read-only and does not consume the 12/minute mutation budget. Existing frontend sends the search phrase in the JSON body; legacy GET returns 405.
- Added API regression assertions for POST search, an empty request URL query string, legacy GET rejection, and request-budget coverage.
- Source-level change only at this checkpoint. GitHub Actions exact-head attempts for PR #116 continue to fail before runner allocation; no Python or Node tests have executed. Do not claim tests passed.
- Current branch before this commit: c0c1064b807dcbb779f648dcf8443649f8afcece. PR #116 remains draft and unmerged; production is unchanged. No secrets, Render settings, paid resources or trading actions were touched.
- Next: verify this exact commit through a functioning no-cost test runner, then continue the independent security review (including token permissions, shared-password brute-force controls, Git-history retention and cross-instance concurrency).

### Exact-head continuation result — 2026-12-25
- Private-memory search privacy hardening committed as `d40bf2c72de5a09aebfc0ef6c91fc580906abda3` on `feat/private-ai-memory-workspace-20261225`; PR #116 remains draft/open/unmerged.
- Exact-head push run `51801979232` / job `160147047502` and PR run `51801985182` / job `160147065759` both failed before runner allocation. Both report `runner_id=0`, empty runner name and `steps=[]`; no test command executed.
- Static source audit re-fetched the exact head and confirmed POST-only search route, JSON-body query, frontend POST call without query-string interpolation, regression assertions for empty URL query and legacy GET 405, and dedicated private-only 30/minute search budget. These are source checks, not executed tests.
- Exact CI evidence and no-cost unblock request recorded in GitHub issue #112. No blind retry, paid runner, billing or secrets changes, merge or production deployment.
- Next priority: obtain no-cost executable test runtime, then complete independent security review of encrypted store and authentication. Keep PR #116 draft until full tests and owner security review are complete.

## Technical Analysis continuation — PR #115 (2026-12-25)

- Active branch: fix/technical-analysis-server-time; draft PR #115 (https://github.com/subediujwal/crypto-live-data-network/pull/115), base main 69b7a359d9eedda99ad4870e6d3076c95fa8c687, branch head at this checkpoint 4c0e93efa050ebb802e3313e0ccbdeef862bc9d1. Compare: 43 commits ahead, 0 behind; 11 changed files. It remains open/draft and is not deployed.
- In addition to server-time candle finality, continuity checks, provenance and UI work, the source audit added boolean OHLCV rejection; shared Binance server-clock cache invalidation on HTTP 403/418/429/451; deferred indicator calculation until after strict server-time, continuity and OHLCV validation; separate raw-vs-analyst cache keys; malformed non-object provider response handling; and regression tests for these cases and cache separation.
- Added docs/research/TECHNICAL_ANALYSIS_AUDIT_2026-12-25.md and expanded docs/DATA_CONTRACT.md with the integrity gates, timestamp semantics and limitations.
- Verification: an isolated copied-source candle-helper harness reported 26 passed. This is not the full repository tests. Exact-head PR run 51802236320 / job 160147874647 was queued at the latest check with runner assignment not yet observed; preceding exact-head PR checks failed before runner allocation (runner_id=0, steps=[]). Full backend/API/adapter/frontend integration tests therefore remain NOT VERIFIED, as do live Binance and browser/device checks.
- Keep PR #115 draft. The single-timeframe route remains historical technical analysis (live_verified=false); the separate private multi-timeframe analyst path is outside this PR and still requires its own finality audit. No production merge/deployment, spending, settings, credentials or trade execution occurred.


## Current PR and runner checkpoint — 2026-12-25

- PR #115 Technical Analysis remains draft/open/unmerged on fix/technical-analysis-server-time at head 4c0e93efa050ebb802e3313e0ccbdeef862bc9d1 (43 commits ahead, 0 behind main; 11 changed files). The branch now includes boolean OHLCV rejection, cache invalidation on Binance restrictions, post-validation indicator calculation, distinct raw/analyst caches, malformed provider response handling, corresponding regression tests, and docs/research/TECHNICAL_ANALYSIS_AUDIT_2026-12-25.md. Comment with details posted on PR #115.
- Exact-head PR Actions run 51802236320 / job 160147874647 completed failure before runner allocation; raw job reports runner_id=0, empty runner_name and steps=[]. No checkout, install, pytest, JavaScript syntax or frontend tests ran. Only a copied-source candle-helper harness reported 26 passed; this is not full repository validation. Live Binance and browser/device checks are also NOT VERIFIED.
- PR #116 private-memory feature remains draft/open/unmerged. Its latest observed PR run 51802371388 / job 160148319249 and push run 51802374404 / job 160148329410 both failed before runner allocation with runner_id=0, empty runner_name and steps=[]. No tests ran on the updated global documentation head.
- No-cost unblock remains a functioning GitHub-hosted runner or owner-authorized local checkout/runtime with Python 3.11+ and Node 22. Do not buy runner capacity, change billing, or weaken workflow/security settings.
- Both PRs remain drafts; production main/Render configuration remain unchanged. No secrets, spend, orders or deployment have occurred.


### 2026-12-25 — Private-memory storage error classification
- Corrected encrypted GitHub snapshot write handling: HTTP 409 is treated as a SHA/concurrent-write conflict; HTTP 422 and other non-success statuses now fail closed as storage unavailable instead of incorrectly telling the user to reload and retry.
- Added regression coverage for HTTP 422 on an existing encrypted snapshot. Existing 409 conflict regression remains.
- Commit: `a2b445a4e28626496235486b406c2cd263da32bb` on `feat/private-ai-memory-workspace-20261225`, draft PR #116.
- Exact-head GitHub Actions run was not visible at audit time. Prior exact-head jobs failed before runner allocation; no test execution is claimed. Full pytest/Node verification remains NOT VERIFIED.
- Evidence and blocker recorded in issue #112. No merge, deployment, spending, secrets or production changes.



## 2026-12-25 — Authentication abuse-control hardening

- Independent security review found an authentication-boundary gap: AccessControlMiddleware rejects unauthenticated requests before GlobalRequestBudgetMiddleware, so route-level quotas did not throttle failed HTTP Basic attempts.
- Added a bounded per-ASGI-peer failed-authentication window in `app/security.py`: 8 attempts per 60 seconds, then HTTP 429 + Retry-After; a successful login clears that peer's bucket. Uses only the ASGI peer address; does not trust X-Forwarded-For. Peer-state map capped at 2,048 keys.
- Added focused tests in `tests/test_security.py` for threshold, peer isolation and success reset. Source-level implementation only; tests NOT EXECUTED.
- Commits: security middleware `9f1f7ea83be4fc0cf33206c27dee1628a1e3d1a1`; tests `223eacff7faa52f678b1d6ff1c52d7f5ddc23eef`; security documentation `742938deea1c15ae3e4cc11a1f51f3c1a71641f1`. All on `feat/private-ai-memory-workspace-20261225`; PR #116 remains draft/open/unmerged.
- Exact-head Actions run `51803590124`, job `160152214464`, failed before runner allocation: runner_id=0, runner_name empty, steps=[]. A second PR-triggered run was queued at last check. No test command ran.
- Hosting topology caveat: if Render's ASGI peer address is shared by multiple visitors, they share one throttle bucket. Verify before private-mode enablement. This is process-local protection, not distributed rate limiting or MFA.
- Production, secrets, billing and deployments were not changed. Keep PR #116 draft pending actual test execution, security review and owner approval.



### Exact-head CI recheck — 2026-12-25 15:01 UTC
- Latest branch head at this checkpoint: `bca80a6c011be14a5998d7744df5daff8c2312db`.
- Push run `51803704227` / job `160152548973` and PR run `51803711706` / job `160152570453` both completed failure before runner allocation. Both job records show `runner_id=0`, empty runner name and `steps=[]`.
- No checkout, dependency installation, Python tests, Node syntax check or frontend tests executed. New authentication-throttle regression tests remain NOT VERIFIED.
- No runner rerun was initiated; repeated attempts without runner-capacity change have consistently failed before job steps. No spending or billing changes.


## 2026-12-25 — Hourly Research continuation and draft PR #117

- Active code branch: `feat/hourly-research-refresh-provenance-20261225`; draft PR #117: https://github.com/subediujwal/crypto-live-data-network/pull/117. It is 24 commits ahead and 0 behind `main`, with 13 changed files. PR #117 remains open/draft/unmerged; production unchanged.
- Hourly research now passes Binance server time into Binance candle normalization and exposes completion-time provenance. Binance 403/418/429/451 never trigger a Bybit fallback. Non-restriction availability errors may use a separately attributed Bybit Spot candle fallback finalized against Bybit response time. Bybit's own restrictions preserve source, status and Retry-After.
- Current report and 24-run process-local history now preserve actual per-symbol venue, source URL, source timestamp, completion reference/time, receipt time, fallback status and cache metadata. The UI labels the actual candle venue and suppresses trade observations whose venue or symbol do not match the candle window. Historical candle data remains live_verified=false.
- The actual runtime model is on-demand cached research: 3600s complete / 300s partial / 60s unavailable. The optional GitHub Actions archive is manual-only. Browser rechecks at API cache expiry only while the view is open and the browser visible; there is no background scheduler or guaranteed hourly task. Render Free sleep/restart clears process-local history/cache.
- Added regression tests for Binance time forwarding, no fallback after primary-provider restrictions, Bybit restriction propagation, mixed-venue history, UI source labels/cross-venue trade suppression, TTL refresh behavior and manual-only workflow. Full suite is NOT VERIFIED.
- Latest exact-head push run 51803980169 / job 160153425032 completed failure before runner allocation (`runner_id=0`, empty runner_name, `steps=[]`). The PR check run 51804050531 was queued at the last check. No pytest, node --check or frontend test executed; no live provider or desktop/iPhone check performed.
- Audit: `docs/research/HOURLY_RESEARCH_AUDIT_2026-12-25.md`; `README.md` and `docs/DATA_CONTRACT.md` contain the updated operating model. No merge/deploy, Render setting change, spending, secret or trading feature.



## 2026-12-25 — Private AI Memory security and UI continuation

- Verified through GitHub repository metadata that subediujwal/crypto-live-data-network is private; verified that private-ai-memory-store exists. The branch inherits the repository's private visibility. No Render credentials or Fernet key are configured and no hosted memory write has occurred.
- Hardened GitHubEncryptedMemoryStore to check repository metadata before reading/writing memory and fail closed unless GitHub returns private=true. Successful privacy verification is cached for 60 seconds; unavailable metadata also fails closed. Added a regression proving a public repository is rejected before the contents path or branch is accessed.
- Fine-grained token setup now documents GitHub-required Metadata read plus Contents read/write. No token, encryption key or password was created or exposed.
- Completed the website memory CRUD surface: create, list, search, edit, cancel edit and delete. Edit loads the authenticated entry and saves via PATCH with the existing same-origin mutation guard. Memory content is escaped before rendering and is not persisted in browser storage.
- Added frontend contract assertions for the edit/PATCH flow and updated checklist/README/PRIVATE_AI_MEMORY documentation.
- PR #116 remains draft/open/unmerged. Exact-head commit a04023894696431c6db1fa2393c74695832c8ca7; Actions run 51808404188 / job 160167500529 failed before runner allocation (runner_id=0, steps=[]). No checkout, pytest, Node syntax check or frontend test ran; tests remain NOT VERIFIED.
- Security review still has open items: shared Basic-auth/no MFA, per-process rate limiting, Git-history retention of old ciphertext, and live private-mode end-to-end verification after owner configuration. Production remains public and unchanged; no deployment, paid resource or trading action occurred.



### Exact-head private-memory verification checkpoint — 2026-12-25
- Latest PR #116 head after private-repository guard, edit UI, and documentation updates: 59f9f0f0927ce3ee3d3a5a3e6f76e1e115c950e1.
- Exact-head Actions run 51808633418 / job 160168226571 failed before runner allocation (runner_id=0, steps=[]). No checkout or test command ran. The previous exact-head run 51808404188 / job 160167500529 had the same result.
- Static source audit confirms the repository privacy guard executes before Contents API access; public repositories are rejected; same-origin mutation header is not CORS-allowed cross-origin; app CORS credentials are disabled; HTTP Basic uses hmac.compare_digest and per-peer failure throttling; memory content is HTML-escaped and not placed in browser storage.
- PR #116 remains draft/open/unmerged. The owner still must configure secrets, confirm password/key backup and separately approve private-mode deployment before runtime verification. No deployment has occurred.


## 2026-12-26 — Private AI memory security continuation

- Draft PR #116 remains on `feat/private-ai-memory-workspace-20261225`, exact head `b7baf9c7ee22e5df7a4043e5643f4dcb0ce164c6`, base main as currently recorded at `69b7a359d9eedda99ad4870e6d3076c95fa8c687`. Comparison to current main reports 104 commits ahead / 2 behind (diverged); do not merge/rebase blindly. No production merge or deployment.
- A static security review found that setting cache headers on successful FastAPI route responses was not sufficient to guarantee that authentication, CORS preflight, request-budget, validation and handled storage error responses also had no-store headers. Added `PrivateMemoryNoStoreMiddleware` and registered it outermost after the CORS middleware; it removes previous cache directives and sets `Cache-Control: no-store` and `Pragma: no-cache` for the private-memory path.
- Added test coverage for 422 validation errors, 503 storage errors, public-mode 404 hidden routes, Basic-auth 401 responses and CORS preflight cache headers. The tests are authored but NOT EXECUTED.
- Exact-head GitHub Actions for `b7baf9c...`: push run `51837856734` / job `160261500734`, PR run `51837862475` / job `160261520304`. Both completed as failure with `steps=null` and no logs. No checkout, installation, pytest or Node command ran. This is runner provisioning failure, not an assertion failure or test pass.
- Static source review reconfirmed: Fernet authenticated encryption before GitHub storage; repository-private visibility is checked before accessing the contents; a missing encrypted file is accepted only after the target branch is verified; token and key are read from server environment variables; no plaintext fallback or browser storage is implemented; entry/snapshot limits are bounded; SHA conflicts fail closed.
- Access control is app-wide HTTP Basic in private mode, using constant-time credential comparisons. Failed attempts are throttled to 8 per 60 seconds per ASGI peer with a 2,048-key cap; this is process-local and not MFA or distributed identity protection. Memory read/search budgets are 30/minute and writes 12/minute per process. The mutation header blocks simple cross-site forms; CORS remains limited to GET/OPTIONS and does not allow the mutation header.
- Known retention/security limits remain: deleted values persist in earlier encrypted Git commits; deletion is not cryptographic erasure. Losing the Fernet key makes data unrecoverable. No automatic key rotation exists. The shared Basic password has no MFA, and a reverse proxy that collapses visitors to one ASGI peer may create a shared throttle bucket.
- No real token, encryption key or password has been configured in Render; no hosted memory write or encrypted round-trip has been performed. The whole dashboard is protected if `APP_ACCESS_MODE=private`, so switching it is a deployment-wide access decision that requires explicit owner approval. Production remains public and unchanged.
- ChatGPT integration is not yet direct: connected GitHub access can read project documentation, while the private-memory REST API has no verified supported connector/MCP connection in this account. Do not claim ChatGPT can currently query/decrypt this store automatically.
- PR #129 / #121 research-scan work remains a separate P0 blocker. The latest known PR #129 repair branch CI attempts failed before steps; no exact-head test suite has run.

**Next:** restore a no-cost executable Actions runner or obtain an owner-authorized local runtime; run focused private-memory tests and the full suite; review the 2-commit main divergence and reconcile carefully; then request owner-side credentials/configuration and deployment approval only after security/test review. Keep PR #116 draft and the service in public mode until then.

---



## 2026-12-26 — Critical correction: project repository is public

- GitHub metadata now reports subediujwal/crypto-live-data-network as public (private=false), contrary to earlier entries in this document. Earlier repository-is-private statements are historical and stale.
- The private-ai-memory-store branch exists but inherits public visibility; private-memory/store.enc is absent. No memory data is stored there.
- The memory storage code's repository-visibility guard correctly rejects this public repository. Do not weaken the guard.
- Operational storage is blocked until the owner creates a separate private GitHub repository and configures AI_MEMORY_GITHUB_REPOSITORY to that repository. No token, Fernet key, password, memory entry or hosted write has been configured.


## 2026-12-26 — Private memory PR #116 CI passed

- Reconciled PR #116 feature branch with current main in merge commit fbed65db1cfd6b02eff9e50d9147e336c734b922; comparison shows zero commits behind main.
- Exact-head Actions runs 51894699798 and 51894695379 both passed: 307 backend tests, 1 existing warning; 30 frontend regressions, 0 failures; app.js syntax check passed.
- The code and tests are verified on that exact pre-documentation head. The docs update that follows requires its own final exact-head check.
- Operational private storage remains blocked: current repository is public, and the store correctly refuses it. Owner must create a separate private repository; no secret, key, or memory data exists.
