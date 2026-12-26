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


## 2026-12-26 — Coin detail drawer continuation checkpoint

- Active feature branch: `feat/coin-detail-drawer-20261226`; draft PR #145 targets `main`: https://github.com/subediujwal/crypto-live-data-network/pull/145.
- Latest code/test commits at checkpoint: `06d9be275b25e2c258d703cc16a5d2f4c56ffa06` (exact name+symbol identity matching) and `6a0464cf6d077e282e64da9bee65835a5eac904d` (resolver regression tests). The final PR head will advance with documentation updates.
- Coin detail drawer exists in `app/web/coin-detail.js` and is loaded by `app/web/index.html`. It opens from Top 100 and homepage market leaders; Global Coin Search retains its existing separate-tab profile flow. The drawer reuses `/api/v1/coin-research/{coin_id}` and requests the existing conditional signal endpoint only for BTC, ETH, BNB, XRP and SOL USDT pairs.
- CoinPaprika provider IDs are resolved through `GET /api/v1/coins?search=...`. Numeric CoinLore IDs open directly. For provider IDs, exact ticker is required and, when the row has a name, exact name plus ticker is now required. Ambiguous, mismatched or missing identities fail closed.
- Conditional BUY/SELL labels require the matching directional scenario, `research_status=conditional_scenario`, `current_market.live_verified=true`, and `execution_enabled=false`. This is research-only; no order placement exists.
- CI on prior pre-hardening exact head `1b1d3897dfde402280049c1b036c0f548e636a62`: two completed runs passed. Each executed `node --check app/web/app.js`, `node --check app/web/coin-detail.js`, `pytest -q` (286 passed, 1 warning), and `node --test tests/frontend_market_data.test.cjs` (28 passed). New exact-name identity regression tests were then added; the resulting run is pending and must be checked before marking this PR verified.
- Known warning: Starlette TestClient/httpx deprecation; GitHub Actions also reports Node 20 deprecation for current setup actions. Neither is a failing test.
- No production merge or deployment. Render auto-deploy remains disabled. No paid resources, credentials, trading or order functionality added.
- Outstanding: verify latest CI after exact-identity tests; perform browser interaction testing at desktop/iPhone sizes; test against reachable live API; inspect drawer focus/history/chart behavior; review provider licensing before public display; keep PR draft until review. The Render endpoint was not independently reachable from this session, so no live data or browser behavior is claimed.
- Next priority after PR #145 review: resume unchecked items in `docs/WEBSITE_COMPLETION_CHECKLIST.md`, starting with Step 2 HOLD/no-opportunity failure fixtures and permitted live endpoint verification, then Step 3 discovery/profile coverage. Do not skip the licensing blocker.


## 2026-12-26 — Exact-head CI passed after identity hardening

- Exact PR #145 head: `868988e35aceb654be657a0cda63d8433e38d8fc`.
- Both GitHub Actions jobs completed successfully: runs `51893974617` and `51893970550`.
- Each job ran `node --check app/web/app.js`, `node --check app/web/coin-detail.js`, `pytest -q` (286 passed, 1 warning), and `node --test tests/frontend_market_data.test.cjs` (30 passed, 0 failed).
- The new resolver regression tests verify exact name+ticker selection, reject mismatched name/ticker identity, reject ambiguous ticker-only mapping, and allow a unique exact ticker only when provider name is absent.
- CI warning remains one Starlette TestClient/httpx deprecation warning. No test failures or skips.
- Render read-only inspection: intended workspace `My Workspace`; service `srv-dcme15bl550s738dak50` is Free, branch main, auto-deploy off, and currently serves the previously deployed main commit (not PR #145). Recent queried error logs and 5xx request logs were empty; HTTP request/latency metrics returned no data, so this does not prove endpoint correctness or current feed freshness.
- Live Render `/api/v1/health` and `/api/v1/coins/top-market-cap` could not be retrieved through the available web client. Browser/iPhone verification remains unperformed. Do not claim live behavior.
- PR #145 remains draft/open/unmerged. No deploy was triggered and no production settings changed.


## 2026-12-26 exact-head scanner verification

- PR #143 branch was reconciled with current main using merge commit 61d15659b5cbfae79ba71d07e4695287a994cf2e; current feature head before this documentation update is 94023d8c5ee5af7fd475594507468427b3957ecb.
- Both exact-head Actions runs 51895919891 and 51895914209 passed: 361 backend tests passed (5 deprecation warnings), 28 frontend regressions passed (0 failed), and app.js syntax validation passed.
- The scanner now emits measured nine-stage coverage, deduplicates candidates by asset identity, records complete final candle-refetch status, and applies no-store to all /api/v1/scanner responses.
- No live provider scan has been run; provider flags remain disabled. SQLite job state is not durable on Render Free's ephemeral filesystem without an owner-authorized persistent volume.
- The project repository is public; private memory storage remains blocked until a separate private repository is created by the owner. No secrets, paid resources, merge or deployment were created.

Private memory visibility reminder: GitHub reports the project repository as public (private=false); the existing memory branch inherits public visibility and has no encrypted snapshot. Runtime guard blocks it. Separate owner-created private repository required; no credentials or memory data exist.


## Final exact-head CI checkpoint — 2026-12-26

- Latest documented scanner feature head: 74e4fe252f7d6265074b6f79d98927f711c5a99d.
- Actions runs 51896087946 and 51896083086 both passed: 361 backend tests passed, 5 non-blocking deprecation warnings; 28 frontend tests passed, 0 failed; app.js syntax check passed.
- The latest tested head includes the coverage contract, unique-asset deduplication, scan completion timestamps, fresh candle-refetch completeness, SQLite job-ID propagation, no-store middleware and the documentation updates.
- No real provider-backed 10,000-asset scan was run; provider flags remain disabled. SQLite durability still requires an authorized persistent volume. Private AI memory remains blocked until a separate private repo exists.


## 2026-12-26 — SQLite scan-job corruption recovery continuation

- Latest production-code baseline in GitHub main is `bebb6355be0e75ca32a111a3af92e9c910934be9`, which includes PR #234's one-tap continuous scanner, provider cooldown status, stop control, and repeat-after-cooldown-plus-60-seconds behavior. Exact-main CI runs 51959037150 (Tests) and 51959037183 (PostgreSQL migrations) passed.
- The old PR #226 branch was based on `57a9756...`, eight commits behind current main. It was not safe to merge without reconciliation. A new feature branch `fix/sqlite-corruption-recovery-20261226` was created directly from current main; it is ahead by focused commits only and does not modify production.
- The recovery implementation now quarantines only confirmed SQLite corruption/not-a-database errors (SQLite error codes SQLITE_CORRUPT/SQLITE_NOTADB, plus narrow message fallbacks). Generic SQLite I/O errors are re-raised without moving the database. The database and any WAL/SHM evidence files are moved to timestamped quarantine names; a fresh schema is created only to keep the web process bootable, while storage-backed scanner/research operations remain HTTP 503 pending owner review.
- Storage availability is separated from worker availability: read-only job/status/backtest access requires a healthy store; job creation additionally requires a running worker. Direct Binance Spot backtest, Binance USD-M Futures research, and scanner cooldown status fail closed before upstream calls when storage/cooldown persistence is unavailable.
- Adapter cooldown-store hooks are capability-checked so compatible test doubles do not crash store initialization; production adapters still receive the persistent store.
- Initial PR #226 CI exposed 8 failures; follow-up fixes reduced these to 3, then 1. The final issue showed SQLite can recreate WAL/SHM files for the newly created database at the original filenames, so tests now assert quarantine evidence exists without assuming the original filenames remain absent. A further regression protects valid database files from generic disk-I/O errors.
- Current feature head: `241c0c0146ffbb97f4aa8f5be5ece51597cffc42`. Exact-head Actions run `51962442525` (Tests) is queued/pending; migration and earlier code-head checks are also in progress/queued. Do not mark this work passed until the latest exact-head test and migration results are complete.
- No production merge/deploy, provider enablement, live exchange request, paid resource, credential, or order execution was performed. Provider data-use clearance remains unresolved; no live scanner run is verified. Private AI memory remains blocked until the owner creates a separate private GitHub repository; do not weaken its visibility guard.


## 2026-12-26 — SQLite recovery final verification and PR #235

- Reconciled feature branch: `fix/sqlite-corruption-recovery-20261226`, based on latest main `bebb6355be0e75ca32a111a3af92e9c910934be9`; final verified head before these documentation-only updates: `9a9bf32fa4a87382bf726b2c4e62f8fb9126e743`.
- Exact-head GitHub Actions Tests run `51962536654`: PASS. Backend suite: 657 passed, 6 skipped, 5 warnings. Coin-comparison regressions: 53 passed, 5 warnings. JavaScript syntax checks and frontend market-data regression step passed.
- PostgreSQL scan-job migrations workflow run `51962438739`: PASS on code commit `663451952a2a28b10206512b78775afc71bf9a34`; subsequent commits through `9a9bf32...` were documentation-only.
- Draft PR #235 opened and confirmed mergeable against main: https://github.com/subediujwal/crypto-live-data-network/pull/235. It has not been merged.
- Stale duplicate PRs #197 and #226 were closed with comments pointing to PR #235. No production merge/deploy, provider enablement, live exchange request, paid resource, credential or order execution occurred.
- Next step is owner review of draft PR #235. Do not merge or deploy until explicit owner approval. Afterward, continue with provider-use rights, private AI memory private-repository prerequisite, live permitted data verification and remaining dashboard/device checks.


## 2026-12-26 — Futures scanner stack consolidation and continuous loop

- Audited current main against the open Futures PR stack. Main already contains the private USD-M Futures scan-job backend, checkpointable candle scanner, quality-gated signal pipeline, dashboard panel, new-tab Futures chart links, point-in-time backtester, and request-weight budgeting. Core scanner files on PR #199 are byte-identical to main; the default request-weight formula and pair-count tests are already present.
- Closed superseded PRs #160, #170, #171, #172, #175 and #199 with rationale. #160's synchronous duplicate scanner was replaced by the existing durable job pipeline; #170's dashboard is already on main; #171/#175 are older backtester copies; #172 modifies a legacy offline module not used by the active API/dashboard backtest path; #199's core files and budget logic are already on main.
- Found a remaining UX gap: the existing one-tap continuous loop applies to Binance Spot only. The Futures dashboard on main previously ran a single job per click. New feature branch `feat/usdm-futures-continuous-scan-20261226` is stacked on PR #235's SQLite recovery branch. It adds a user-started continuous Futures loop, explicit Stop control, persisted `binance_futures` cooldown read endpoint, and a 60-second buffer after cooldown expiry. It does not start on page load; it stops if cooldown/storage/provider gates cannot be verified.
- Added `GET /api/v1/scanner/futures/cooldown`, private-only and gated by both Futures environment flags. It reads persisted cooldown state only and performs no exchange request. The UI checks this before queueing and after each completed job; active cooldown plus 60 seconds is waited out before the next job. A 429 response also respects Retry-After plus the safety buffer. A failed job, timeout, revoked gate or unreadable cooldown stops the loop.
- Fixed same-origin CSRF validation: the scanner POST helper already sends `X-Requested-With: XMLHttpRequest`, but the server previously rejected same-origin Origin values unless they were also in the external CORS allowlist. The helper now accepts an exact request-origin match while still rejecting unlisted cross-origin and cross-site requests.
- Exact code head before docs-only updates: `037854594a1a55290b93401d276e9cf4896034b9`. Actions Tests run `51963905141`: PASS — 663 backend passed, 6 skipped, 5 warnings; 53 coin-comparison passed, 5 warnings; 46 frontend tests passed; JavaScript syntax passed. PostgreSQL migration run `51963895259`: PASS on code commit `4917f8717a26f2869d185ca904dbbc3ab4af2faf`; no database schema changes were introduced by later UI/test/documentation commits.
- New branch is not merged or deployed. It depends on PR #235 being reviewed/merged first. Provider flags remain disabled by default and no live Binance request was made. The repository is intentionally public per owner instruction; the inspected `.env.example` contains only a placeholder and `.gitignore` excludes `.env` and local SQLite state. GitHub secret-scanning alert status could not be queried through the connected GitHub tool, so a full platform secret-scan status is unverified.


## Final code verification update — 2026-12-26

- Latest code head before this documentation-only sync: `80054471c01b1ba57505741be4113e77e557d396`.
- Exact-head Actions Tests run `51964246803`: PASS — 663 backend tests passed, 6 skipped, 5 warnings; 53 coin-comparison tests passed, 5 warnings; 46 frontend tests passed; JavaScript syntax passed.
- PostgreSQL migration workflow `51963895259`: PASS on code commit `4917f8717a26f2869d185ca904dbbc3ab4af2faf`. No database schema changes were introduced by later UI/test/documentation commits.
- The Stop-before-queue race is fixed: if the owner stops while the cooldown check is in flight, the browser returns without submitting another job.
- The continuous loop is browser-session-only: keep the tab open; reload/close ends the loop. It is not a background scheduler. Render Free local SQLite remains ephemeral, so a restart/spin-down can lose persisted cooldown and scan history; durable storage is still a release blocker.


## PR #236 disposition — 2026-12-26

- Draft PR #236 is open and confirmed mergeable against its base branch: https://github.com/subediujwal/crypto-live-data-network/pull/236.
- PR #236 is intentionally stacked on draft PR #235; it must not be retargeted/merged to main until #235 is owner-approved and merged. A dependency comment was added to PR #235.
- Neither PR is merged. No production deploy or provider enablement occurred.


## Final stacked PR verification — 2026-12-26

- PR #236 is open, draft and mergeable against the PR #235 feature branch: https://github.com/subediujwal/crypto-live-data-network/pull/236. It depends on PR #235 and must not be merged directly to main first.
- Exact branch head before this documentation-only sync: `641cbecc561eae5089eb913f15edfdd526aa9274`.
- Actions Tests run `51964547424`: PASS — 663 backend passed, 6 skipped, 5 warnings; 53 coin-comparison passed, 5 warnings; 46 frontend tests passed; JS syntax passed.
- Futures backtest/scanner API integration run `51964547391`: PASS — 54 focused tests passed and the complete 663-test backend suite passed.
- PostgreSQL scan-job migration run `51964547501`: PASS — migrations, SQLite/PostgreSQL outage/concurrency checks, schema constraints and idempotent rerun all passed.
- No code changes after `641cbecc...` are planned in this session; this sync is documentation-only. No merge/deploy/provider enablement/live exchange request occurred.


## Private AI memory workspace — rebase and security blockers (2026-12-26)

- Draft PR #116 has useful code: Fernet-encrypted GitHub snapshot store, private-repository metadata guard, owner-only CRUD/search/status API, no-store middleware, request budgets, mutation CSRF header and UI workspace. The fake-transport/API tests do not prove real persistence because no private repository or credentials are configured.
- PR #116 branch feat/private-ai-memory-workspace-20261225 is 133 commits ahead / 260 commits behind current main and is not merge-ready. Do not merge or rebase blindly; reconcile after PR #235/#236 are reviewed.
- Current repository is intentionally public. The memory store defaults to this public repository when AI_MEMORY_GITHUB_REPOSITORY is omitted, but the runtime visibility guard rejects it before Contents access. No memory was written. A separate owner-created private repository is required before configuring a fine-grained token or Fernet key.
- Security regression found: PR #116 changes the existing main authentication throttle from 5 failures/60 seconds to 8/60 seconds. This weakens security and must not be carried forward. Preserve the current stricter 5/60s threshold when reconciling.
- Enabling APP_ACCESS_MODE=private protects the entire dashboard and API, not just the memory workspace; this requires separate explicit production approval. No settings or secrets were changed.
- The PR exposes a REST API and website workspace but does not provide a verified ChatGPT-facing MCP server or GPT Actions configuration. app/exchanges/coinlore_mcp.py is a client to CoinLore's remote MCP service, not a ChatGPT-facing server; its 900-second cache is not suitable as a scalping live-data source.
- Required owner involvement: create/approve a separate private GitHub repository name before the memory store can be configured. Never paste a GitHub token or Fernet key into chat or commit them.


## Render production configuration audit — 2026-12-26

- Backend Render web service is on the Free plan, branch `main`, auto-deploy off, and currently live on commit `bebb6355be0e75ca32a111a3af92e9c910934be9` (PR #234 one-tap Binance Spot scanner). PR #235 and PR #236 are not deployed.
- Direct service-level environment variable names include APP_ACCESS_MODE, APP_ACCESS_USERNAME, APP_ACCESS_PASSWORD, BINANCE_DATA_ACCESS_ENABLED and UNIVERSE_SCAN_BINANCE_ENABLED. Values were not read. The service-level listing did not show SCAN_JOB_STORAGE, BINANCE_USDM_FUTURES_SCAN_ENABLED, BINANCE_USDM_FUTURES_DATA_USE_CLEARED or AI_MEMORY_* keys; linked environment-group variables are not included in this listing, so their presence/values remain unverified.
- With no verified durable storage selection, the code defaults scan-job persistence to local SQLite. Render Free local filesystem is ephemeral; restart/spin-down can lose scan jobs and provider cooldown state. Do not claim restart-safe persistence.
- The separate Render static dashboard service is configured to deploy branch `website` from the excluded repository `subediujwal/New-research`, with auto-deploy on. Its source was not inspected or modified. This is a deployment-source mismatch with the authoritative repository; do not change it or deploy it without explicit owner approval.
- No Render environment values were read or changed; no deployment was triggered. The production API service's current main deployment is the only verified live backend release.


## Private AI memory workspace — rebase and security blockers (2026-12-26)

- Draft PR #116 contains a Fernet-encrypted GitHub-backed snapshot store, private-repository metadata guard, owner-only CRUD/search API, no-store middleware, request budgets, mutation CSRF guard and UI workspace. Fake-transport tests do not prove real remote persistence.
- PR #116 branch is 133 commits ahead / 260 behind current main and is not merge-ready. Do not merge/rebase blindly; reconcile only after PR #235/#236 stack is reviewed.
- Current project repository is intentionally public. The memory store defaults to this public repository if AI_MEMORY_GITHUB_REPOSITORY is omitted, but the runtime visibility guard rejects it before Contents access. No memory was written and no token/key was configured. A separate owner-created private repository is required.
- Security regression: PR #116 changes the current-main authentication throttle from 5 failures per 60 seconds to 8 per 60 seconds. Preserve 5/60s when reconciling; do not merge its security.py wholesale.
- APP_ACCESS_MODE=private protects the entire dashboard/API, not only the memory workspace, and needs explicit production approval. No settings/secrets were changed.
- PR #116 supplies REST API + website UI, not a verified ChatGPT-facing MCP server or GPT Action. coinlore_mcp.py is an outbound client to CoinLore's MCP server with 900-second cache, not the ChatGPT integration and not suitable as scalping live data.
- Owner action needed: create/approve a separate private GitHub repository before configuring private memory persistence. Never paste token or Fernet key into chat or commit them.


## Latest exact-head CI confirmation — 2026-12-26

Feature branch head a76b1e5f5b41ea6a09b44b1f65c8959a719f73c2 passed all four GitHub Actions runs: Tests 51965325066 and 51965322664; Futures backtest API integration 51965325077; PostgreSQL scan-job migrations 51965325093. Evidence: 663 backend passed, 6 skipped, 5 warnings; 53 coin-comparison passed, 5 warnings; 46 frontend tests passed; JavaScript syntax passed; 54 focused Futures integration tests passed plus full backend suite; PostgreSQL migrations, SQLite/PostgreSQL outage and concurrency checks, schema constraints and idempotent rerun passed. The duplicate workflow run was triggered by documentation commits and also passed. No production deployment, merge, provider flag change or live exchange request occurred.


## ChatGPT integration path audit — 2026-12-26

- Current OpenAI Help Center documentation says custom GPT Actions retired on 2026-12-11 across all ChatGPT plans. Do not build a new GPT Action as the primary integration path.
- Current custom MCP server connections/full MCP support are documented for ChatGPT Business and Enterprise/Edu workspaces on ChatGPT web, not as a standard personal Plus upgrade. Custom MCP connection setup is web-only; do not promise setup in the iPhone app. Confirm the user's workspace eligibility before claiming direct ChatGPT connectivity.
- A custom MCP server must expose a public HTTPS endpoint using streamable HTTP (typically /mcp) or use Secure MCP Tunnel. OpenAI's developer docs recommend testing tools with MCP Inspector and validating auth, schemas and result payloads before connecting.
- Current main has no ChatGPT-facing MCP server or custom integration. FastAPI's ordinary OpenAPI docs do not equal a connected ChatGPT app. app/exchanges/coinlore_mcp.py is an outbound client to CoinLore's MCP service, not a server for ChatGPT; its 900-second cache is not suitable as a scalping live-data source.
- Recommended design: read-only MCP tools for fresh market snapshot, coin search/profile, Futures research, completed scan results, data freshness/quality and provider provenance. No trade execution, order placement or memory writes. Add authenticated access and rate limits; host on the existing service only if technically safe and free. Test with MCP Inspector before user setup.
- Owner must have an eligible Business or Enterprise/Edu workspace and use ChatGPT web to connect/test the custom MCP server. A regular personal subscription should not be purchased solely on the assumption that it enables this integration. No connector was created or connected in this session.


## MCP authentication design constraint — 2026-12-26

- OpenAI's current developer guidance expects OAuth 2.1 for authenticated MCP servers. The server must publish protected-resource metadata and OAuth discovery, echo the resource parameter through authorization/token exchange, support authorization-code + PKCE S256, and validate issuer, audience/resource, expiry and scopes on every request.
- OpenAI recommends using an established identity provider rather than implementing OAuth from scratch. Fixed API keys/basic auth should not be assumed to work for an authenticated public MCP plugin; public remote MCP submissions explicitly disallow API keys/fixed bearer tokens. Do not reuse the existing website Basic Auth as the MCP authentication design.
- A possible staged design is anonymous read-only market-data tools only after provider-use rights are cleared, plus a separate OAuth-protected private-memory server after a private repository and identity provider are approved. No auth server or MCP endpoint was implemented.


## Provider-use and redistribution review — 2026-12-26

- Reviewed current official Binance API Market Data Terms (version 1.0, updated 2026-12-04): https://bin.bnbstatic.com/static/cms/cg08ou2ak0tn7mcplvfg/file/357e770240217327e18cb0709bffb5012253c00efaa7b52eb96add4d2fdb99c9.pdf . They state API market datasets are CC BY-NC-SA 4.0, govern derived charts/models/indicators, restrict use to listed non-commercial/research purposes, prohibit hosting/repackaging/reselling datasets or derivative feeds, require attribution and same license for redistributed derivative work, and require compliance with rate limits/automated access rules. These terms create a material unresolved question for a cloud-hosted API that relays data/derived outputs to ChatGPT, even if this is a personal non-commercial tool.
- Reviewed Binance Vision Dataset Terms v1.1, updated 2026-12-21: https://github.com/binance/binance-public-data/blob/master/TERMS_AND_CONDITIONS.md . Those terms apply specifically to Binance Vision datasets and distinguish personal trading on one's own account from distributing data/results to third parties; they are not automatically interchangeable with the separate API Market Data Terms.
- Binance Spot docs confirm the unauthenticated market-data-only host data-api.binance.vision for public Spot endpoints; this is technical endpoint availability, not a blanket redistribution license: https://github.com/binance/binance-spot-api-docs/blob/master/faqs/market_data_only.md .
- Reviewed Bybit API Terms: https://www.bybit.com/common-static/compliance/legal/BYBIT/df1923006718fbba8ba70d7d762b9866.pdf . They prohibit repackaging/reselling API or Service Data and commercially exploiting APIs; API rights are limited, revocable and non-transferable. Do not treat a free public endpoint as blanket permission to host or relay Bybit data.
- These documents are not a legal opinion and may have scope distinctions by product, entity, jurisdiction and endpoint. Do not conclude that the project is prohibited; instead, keep data-use gates disabled until the owner/provider confirms that this exact private, personal, non-commercial, ChatGPT-assisted processing architecture is permitted, or redesign it so data stays in the owner's own client/session and is not redistributed/hosted.
- No provider requests were made in this review; no gates or environment variables were changed. Do not enable Binance Spot, Binance USD-M Futures or Bybit providers based only on the fact that endpoints are technically public.


## Provider-use and redistribution review — 2026-12-26

- Reviewed current official Binance API Market Data Terms (version 1.0, updated 2026-12-04): https://bin.bnbstatic.com/static/cms/cg08ou2ak0tn7mcplvfg/file/357e770240217327e18cb0709bffb5012253c00efaa7b52eb96add4d2fdb99c9.pdf . They state API market datasets are CC BY-NC-SA 4.0, govern derived charts/models/indicators, restrict use to listed non-commercial/research purposes, prohibit hosting/repackaging/reselling datasets or derivative feeds, require attribution and same license for redistributed derivative work, and require compliance with rate limits/automated access rules. These terms create a material unresolved question for a cloud-hosted API that relays data/derived outputs to ChatGPT, even if this is a personal non-commercial tool.
- Reviewed Binance Vision Dataset Terms v1.1, updated 2026-12-21: https://github.com/binance/binance-public-data/blob/master/TERMS_AND_CONDITIONS.md . Those terms apply specifically to Binance Vision datasets and distinguish personal trading on one's own account from distributing data/results to third parties; they are not automatically interchangeable with the separate API Market Data Terms.
- Binance Spot docs confirm the unauthenticated market-data-only host data-api.binance.vision for public Spot endpoints; this is technical endpoint availability, not a blanket redistribution license: https://github.com/binance/binance-spot-api-docs/blob/master/faqs/market_data_only.md .
- Reviewed Bybit API Terms: https://www.bybit.com/common-static/compliance/legal/BYBIT/df1923006718fbba8ba70d7d762b9866.pdf . They prohibit repackaging/reselling API or Service Data and commercially exploiting APIs; API rights are limited, revocable and non-transferable. Do not treat a free public endpoint as blanket permission to host or relay Bybit data.
- These documents are not a legal opinion and may have scope distinctions by product, entity, jurisdiction and endpoint. Do not conclude that the project is prohibited; instead, keep data-use gates disabled until the owner/provider confirms that this exact private, personal, non-commercial, ChatGPT-assisted processing architecture is permitted, or redesign it so data stays in the owner's own client/session and is not redistributed/hosted.
- No provider requests were made in this review; no gates or environment variables were changed. Do not enable Binance Spot, Binance USD-M Futures or Bybit providers based only on the fact that endpoints are technically public.


## Render Free durability — official platform limit (2026-12-26)

- Render's official Free plan documentation: https://render.com/docs/free . Free web service filesystems are ephemeral; SQLite/local file changes are lost on restart, redeploy or spin-down. Free web services cannot attach persistent disks. Free Postgres is 1 GB, expires after 30 days and has no backups; Free Key Value is memory-only and loses state on restart.
- This confirms that the current Free backend cannot guarantee durable SQLite scan-job records or provider cooldowns across service restarts. No permanent zero-cost Render-managed datastore is available in the documented Free tiers. Do not describe scan jobs/cooldowns as restart-safe. No datastore was provisioned or paid for.


## USD-M Futures server-side cooldown enforcement — 2026-12-26

- Static review found the browser checked persisted Futures cooldown before queueing, but POST /api/v1/scanner/futures/scan did not independently check it. A direct API caller could bypass the browser guard and create a job while cooldown was active (the adapter still had its own upstream gate, but the job was needlessly queued).
- Added a mandatory server-side `get_provider_cooldown("binance_futures")` check after storage/worker acquisition and before `create_or_get`. Active cooldown returns HTTP 429 with exact Retry-After and `live_scan_performed=false`; malformed/unavailable cooldown state returns 503 and fails closed. No scan is queued in either case.
- Added regressions for active 418 cooldown, malformed cooldown state, storage read failure, and updated route test doubles. Existing browser loop remains advisory; server is now authoritative.
- Exact branch head `469f25523aea5bef18c3d515b534829cd5250607`: Tests run `51968336906` passed (666 backend passed, 6 skipped, 5 warnings; 53 coin-comparison regressions passed; 47 frontend passed; JS syntax passed). Futures integration run `51968336883` passed (57 focused tests plus complete 666-test backend suite). PostgreSQL migrations run `51968336904` passed; duplicate push Tests run `51968332655` passed.
- Initial test attempt exposed an incomplete CSRF test double missing `get_provider_cooldown`; fixed the fixture and reran successfully. No production deployment or live Binance request.


## Storage durability UI/API correction — 2026-12-26

- Fixed a misleading scanner warning that told users to use durable PostgreSQL without disclosing Render Free Postgres expires after 30 days and is not a permanent zero-cost solution.
- The whole-market Spot and USD-M Futures panels now state plainly that Render Free has no permanent durable database and that local SQLite history/cooldowns/checkpoints can disappear on restart, spin-down or redeploy. They no longer recommend an assumed free durable Postgres option.
- `GET /api/v1/ready` now reports storage backend, persistence type, durability status and a non-secret warning. SQLite is `local_filesystem` / `host_dependent`; external Postgres is `external_database` / `not_verified` until backups/retention are independently checked. Readiness means the store is reachable, not durable.
- Added tests for both readiness metadata paths and exact UI warning text.
- Exact code-head CI before documentation-only follow-up: Tests run 51969028990 passed; Futures backtest API integration 51969028933 passed; PostgreSQL migrations 51969028904 passed. Duplicate push Tests 51969027081 and migration 51969027100 also passed.
- Closed duplicate stale PR #225 in favor of canonical PR #235; no code was merged.
- Production remains unchanged; no provider flags enabled, no live exchange request, no paid resource, and no production deploy.


## Expanded provider licensing review — 2026-12-26

- Coinbase Exchange Market Data terms limit use to personal/research purposes and prohibit redistributing/displaying Market Data or derived works to third parties outside the user's organization without prior written consent. Public API availability is not a redistribution license. Official docs/terms: https://docs.cdp.coinbase.com/exchange/introduction/welcome and https://www.coinbase.com/en-nl/legal/market_data.
- CoinPaprika's current licensing page says Free Keyless is personal use, paid tiers are internal commercial, and Enterprise alone includes redistribution. Do not use Free as a customer/third-party feed: https://coinpaprika.com/api/licensing.
- CoinLore API product page says free personal/commercial use with attribution and roughly one request/second, while its general Terms of Use prohibit redistribution without written consent and automated bots/data mining. Scope conflict requires written clarification: https://www.coinlore.com/cryptocurrency-data-api and https://www.coinlore.com/terms-of-use.
- No reviewed provider offers an unambiguous blanket free right to cloud-host and relay raw market data/derived research to ChatGPT or third parties. Keep provider gates disabled until scope is confirmed; no live requests/settings changed.


## Provider data-use status in API and homepage — 2026-12-26

- GET /api/v1/data-quality now separates provider connectivity from legal/data-use status. Root reports data_use_status=not_cleared and explicitly says cloud hosting, relaying and ChatGPT/third-party processing are not verified.
- Per-provider statuses identify Binance, Binance USD-M Futures, Coinbase and Bybit as not cleared; CoinPaprika as personal-use-only/no redistribution; CoinLore as clarification required due conflict between API product page and general terms; Kraken as not reviewed.
- Homepage platform status displays both the data-use warning and provider/connectivity message. This is a warning, not a substitute for access control; provider gates remain separately controlled.
- An intermediate commit briefly failed CI because an escaped newline was written literally into Python source. It was fixed immediately; final exact head a1bf4df97344da02e97d6b25d226d8039c7438e7 passed all required workflows.
- Exact-head Actions: Tests run 51969452732 passed (669 backend tests, 6 skipped; 53 coin-comparison regressions; frontend regression step and JS syntax passed); Futures integration 51969452676 passed (57 focused tests + 669 backend); PostgreSQL migrations 51969452686 passed (51 migration/outage/concurrency/schema/idempotency tests).
- No provider API calls or provider flag changes were made. Current deployed flag values were not read or verified. No production deployment or merge occurred.


## Provider data-use status is disclosure-only — enforcement gap (2026-12-26)

- Static route audit confirms `GET /api/v1/data-quality` reports provider-use status for transparency, but that field does not currently block provider requests or prevent cached provider data from being served.
- Direct adapter calls remain reachable for CoinLore (directory/profile/refresh), CoinPaprika Top 100, Bybit ticker, Kraken ticker, Coinbase trade/candles and Binance Spot price/candles. Binance feature flags are not a complete legal/data-use gate. Futures scan creation is the only path in this reviewed stack with an explicit separate `BINANCE_USDM_FUTURES_DATA_USE_CLEARED` check.
- Therefore do not interpret `data_use_status=not_cleared` as meaning the corresponding provider is technically disabled. It is a disclosure state only. The code may attempt an upstream request when a user invokes the relevant route; no live requests were made in this audit.
- Opened follow-up issue #238 to add fail-closed per-provider data-use enforcement at adapter/request boundaries and API/cache serving boundaries, with default-deny flags, tests and an explicit exception path only after documented permission. Connectivity flags and data-use clearance must remain distinct.
- Until #238 is implemented and provider scope is clarified, keep this app private, do not expose provider data endpoints publicly, and do not claim cloud/ChatGPT redistribution is cleared.


## Default-deny provider data-use enforcement — issue #238

- Added `app/provider_data_use.py` with default-false clearance flags for Binance Spot/Futures, Coinbase, Bybit, Kraken, CoinPaprika, CoinLore/CoinLore MCP and optional CoinGecko.
- Adapter guards block both outbound requests and cached provider payloads until the matching flag is explicitly enabled. CoinLore partial refresh payloads are hidden while blocked. Data-quality reports gate state and the owner-attestation caveat.
- Local policy blocks return HTTP 451 with `data_use_gate=blocked` and `provider_request_made=false`; genuine upstream HTTP 451 remains distinguishable with its original status.
- Exact code head `dffd61c84c3be329e2ad25a1662009bb33b8728e`: 678 backend passed, 6 skipped, 5 warnings; 53 coin-comparison; 47 frontend; JS syntax; PostgreSQL migration/outage/concurrency workflow passed.
- All flags remain false by default. No Render settings, provider flags, secrets, live provider requests, merge or deployment were changed.


## Provider data-use enforcement — exact test head update

- Added cache regression coverage for Binance Spot universe snapshots and Binance USD-M Futures research reports. Exact code head `be6b21cd92efb3360132bfd787506a92a19ab5be` passed Actions Tests run `51972223263`: 679 backend passed, 6 skipped, 5 warnings; 53 coin-comparison; 47 frontend; JS syntax passed. PostgreSQL migration workflow run `51971934209` passed on the preceding code head; no database schema code changed in the added test.
