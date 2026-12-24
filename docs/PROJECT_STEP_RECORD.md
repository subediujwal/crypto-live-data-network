# Project Step Record and Claude Handoff

Last updated: 2026-12-24

This file is the durable handoff and chronological work log for ChatGPT, Claude, and human contributors. Append new dated entries; do not erase earlier decisions or turn unverified claims into facts.

## Project objective

Build a source-aware cryptocurrency market-data, analytics, research, and decision-support platform for people and AI research agents. Prioritize trustworthy data, explicit provenance, freshness, reproducibility, and honest failure states.

## Repository

- GitHub repository: https://github.com/subediujwal/crypto-live-data-network
- Default branch observed: `main`
- Repository visibility observed by connected GitHub integration: private
- Production API/dashboard URL recorded in README: https://crypto-live-data-network-api.onrender.com
- Render service is documented as Free plan; re-check current limits and service state before relying on them.

## Non-negotiable project constraints

1. No automatic trading, order placement, or execution.
2. Never expose, request, commit, or log exchange API secret keys.
3. No spending, paid plans, subscriptions, paid databases, or recurring costs without explicit owner authorization. Prefer free resources and disclose their quotas, sleep behaviour, persistence, and reliability limits.
4. Preserve separate exchange/venue provenance. Do not blend Binance, Coinbase, or other venue values without explicit labelling.
5. Never label stale, cached, estimated, fallback, or unavailable data as verified live data.
6. Prefer accuracy and reliability over returning a market opinion. If data is incomplete or stale, say so and withhold conclusions that depend on it.
7. Keep records of tests, changes, deployment checks, and unresolved issues. Do not claim checks that were not actually performed.

## Repository baseline observed on 2026-12-24

The following was read from the repository's current `README.md` through the connected GitHub integration. It is a README-level inventory, not an independent source-code or production verification.

Documented capabilities:
- FastAPI service and responsive dashboard.
- Binance Spot ticker and OHLCV candles.
- Coinbase public OHLCV candles.
- Separate recent-trade endpoints for Binance and Coinbase with event-time freshness checks.
- Health and data-quality endpoints.
- Technical analysis including RSI, MACD, EMA, Bollinger Bands, ATR, VWAP, momentum, realized volatility, pivot support/resistance, breakout, and market-structure labels.
- AI-friendly research summary and multi-timeframe analysis endpoints with provenance and partial-failure states.
- OpenAPI documentation.

README-documented limitations (must be rechecked against code and live service):
- Binance ticker response has no source event timestamp.
- Candle timestamps represent candle buckets, not latest trades.
- Coinbase candles are limited to 350 buckets per request.
- Historical persistence, continuous collection, WebSocket streaming, order books, and additional exchanges are not implemented.
- README says `live_verified=false` for ticker/candle data where latest-trade freshness is not established.
- Render Free plan limitations apply; no database, paid add-on, paid plan, or external credential is documented.

## Prior external engineering review note — status UNVERIFIED

A review shared in the conversation on 2026-12-24 reported:
- Live pages and API schema loaded.
- Repository access from that review session prompted for login, so its source-code audit was not completed.
- The reviewer said success responses did not have a defined structure and could not reliably communicate exchange source or age.
- The reviewer did not test live market data, dashboard behaviour, or the cause of Binance 503 responses.
- The reviewer stated no GitHub or Render changes were made during that review.

Important: this review note may predate the current README and implementation. Do not assume the API still lacks response schemas. Inspect current code, OpenAPI output, tests, and production responses before confirming or closing any finding. The existence of documented newer endpoints means the implementation may have changed since that review.

## Required step-by-step work sequence

### Step 1 — Establish the actual baseline
- Confirm repository, branch, latest commit, and clean/dirty working tree.
- Inspect the complete file tree and project instructions.
- Run the existing test suite before editing; record exact command and result.
- Identify the deployed commit if available. Do not assume production matches `main`.

### Step 2 — Audit API contracts
- Enumerate every public API endpoint.
- Compare actual success and error payloads with OpenAPI schemas and tests.
- Confirm stable response models and versioning.
- Check that source venue, symbol, timeframe, event/observation time, retrieval time, freshness, verification, and degraded/error states are explicit where relevant.
- Check that timestamps have documented units and timezone semantics.
- Add contract tests for success, validation failure, provider failure, timeout, rate limit, partial data, and stale data.

### Step 3 — Audit provider integrations and freshness
- Trace Binance and Coinbase independently from request to response.
- Verify provider-specific symbol formats, interval mappings, limits, timestamp semantics, timeout behaviour, and rate-limit handling.
- Check whether a response is truly latest-trade data or only a ticker/candle snapshot.
- Verify freshness using source event timestamps, not retrieval time alone.
- Never hide a provider outage behind another venue's data. Label fallback source and degraded state explicitly.

### Step 4 — Audit dashboard and consumer behaviour
- Verify loading, empty, stale, partial, and error states.
- Confirm that venue and timestamps remain visible and are not mixed.
- Check that the UI does not imply global market coverage or unsupported statistics.
- Test responsive behaviour and key navigation flows.

### Step 5 — Review reliability and free-tier operation
- Investigate observed 503s using application logs, provider responses, and deployment health; do not assume the cause.
- Review retry/backoff, timeouts, caching, concurrency, and provider cooldown handling.
- Re-check current free-tier quotas, sleeping, persistence, and limits before depending on them.
- Do not add paid infrastructure or a database without explicit authorization.

### Step 6 — Fix in small, testable changes
- Prioritize correctness and contract consistency over new features.
- Add regression tests before/with fixes.
- Keep exchange separation and all safety constraints intact.
- Avoid unrelated refactors.

### Step 7 — Verify and hand off
- Run focused and full tests; report exact outcomes.
- Inspect the complete diff and check for secrets.
- Update this record with date, commit, changed files, test evidence, unresolved risks, and next action.
- Deployment is a separate verification step. State clearly whether it was deployed and whether production was checked.

## Work log

### 2026-12-24 — Repository handoff established
- Read repository `README.md` from `subediujwal/crypto-live-data-network`.
- Confirmed the README documents separate Binance/Coinbase data paths, freshness-aware recent-trade endpoints, research summary, and multi-timeframe analysis.
- Added this handoff record and root `CLAUDE.md` so Claude can discover the project constraints and required workflow.
- No application source code, tests, Render configuration, environment variables, secrets, or production deployment were changed as part of this documentation handoff.
- Tests: not run; documentation-only change.
- Production: not checked during this handoff.
- Next: Claude should follow Step 1 and then complete Steps 2–5 before proposing code changes.


### 2026-12-24 — CLDN-001: prevent missing CoinGecko prices from rendering as zero
- Status: TESTED (CI passed on commit `0ec24bce1a6b84e0449ca50ad79b7cab09b3ea9a`: 82 Python tests, 2 frontend tests, and JavaScript syntax check).
- Baseline: inspected the current `main` documentation and implementation files, including `CLAUDE.md`, this record, `README.md`, architecture, data contract, frontend/analysis notes, roadmap, `app/main.py`, `app/exchanges/coingecko.py`, `app/web/app.js`, and existing test/workflow files.
- Repository state: default branch `main`; latest observed main commit `5001e540dc75c39d4a9b5f488d0fc1f262c4ecac`. Existing branches `fix/binance-cooldown-dashboard-resilience` and `verify/full-project-build` are divergent from main (respectively 4 commits ahead / 40 behind, and 1 ahead / 114 behind). No open pull requests were returned. No existing branch was modified.
- Evidence / root cause: CoinGecko's adapter intentionally maps a missing USD price to JSON `null` and labels it `price_unavailable`. The frontend formatter previously called `Number(value)` before checking for absence; JavaScript converts `null` and an empty string to numeric zero, so the UI could display a fabricated `$0.00` for a missing observation.
- Options considered: change the provider adapter to invent/replace a value (rejected); hide the entire asset row (rejected); treat absent or empty values as unavailable at the presentation boundary (chosen).
- Chosen fix: `fmt()` now returns an em dash for `null`, `undefined`, empty strings, and non-finite values, while preserving legitimate numeric zero and existing USD/USDT formatting.
- Files changed:
  - `app/web/app.js`: explicit missing-value guard in the shared market-value formatter.
  - `tests/frontend_format.test.cjs`: Node built-in regression tests for null, undefined, empty, invalid, zero, USD and USDT values.
  - `.github/workflows/frontend-regression.yml`: dedicated Node 20 workflow to run the frontend regression test on pushes to main and pull requests targeting main.
- Commits:
  - `fd09cab2512943bd39ef4e396edd38709c0febee` — formatter fix.
  - `772cd5831a6f76f12f28b53707ec1c7694195226` — regression test.
  - `fa312104b7557486aed416c83b15e5cbc77a5a3e` — frontend regression workflow.
- Tests: regression test authored; CI result not yet observed at the time of this record update. Existing full Python suite has not yet been run in this session.
- Production: not checked; no deployment or production changes made.
- Remaining limitations: the website still requires a configured free CoinGecko Demo API key for the global catalogue. Other previously reported defects (cooldown freshness labels, timeframe indicator reset, incomplete-candle analysis, malformed/interrupted provider responses) remain to be reproduced against the current main source before being confirmed or closed.
- Next action: open a pull request for this focused fix, inspect its CI result, then continue with the next reproduced high-priority data-integrity defect.


### 2026-12-24 — CLDN-002: refresh analysis when chart timeframe changes
- Status: TESTED (CI passed on commit `0ec24bce1a6b84e0449ca50ad79b7cab09b3ea9a`: 82 Python tests, 2 frontend tests, and JavaScript syntax check).
- Problem: changing the chart timeframe reloaded the candles but left the prior timeframe's indicator cards visible, so the page could show analysis for a different interval than the chart.
- Evidence: inspected the current `app/web/app.js`; the timeframe select's change handler called only `loadChart()`, while `loadAnalysis()` already reads the selected symbol and timeframe and immediately replaces prior results with a loading state.
- Options considered: clear the indicator panel without recalculating (rejected because users expect current timeframe analysis); recalculate analysis on every timeframe change (chosen).
- Chosen fix: timeframe changes now invoke both `loadChart()` and `loadAnalysis()`. This keeps the chart and indicators on the same selected interval and removes old indicator values while the new request is pending.
- Files changed: `app/web/app.js`; `tests/test_app_features.py` (asserts the timeframe handler reloads both views).
- Commits:
  - `010615fe7165a5810f5a8c4d612fcfa990f26633` — timeframe refresh fix.
  - `92dd0f709534ac435630819545231bedb7fcb397` — regression assertion.
- Tests: regression assertion added; pull-request CI for the latest head is pending. No browser automation or interactive visual test has been run.
- Production: not checked; no deployment or production changes made.
- Next action: confirm CI for PR #2, then fix analysis input so unfinished candles are excluded consistently.


### 2026-12-24 — CLDN-003: exclude unfinished candles from indicator calculations
- Status: TESTED (CI passed on commit `0ec24bce1a6b84e0449ca50ad79b7cab09b3ea9a`: 82 Python tests, 2 frontend tests, and JavaScript syntax check).
- Problem: Binance candle responses include an explicit `is_closed` flag, but the shared indicator calculation previously used every candle, including the currently forming candle. This could make RSI, MACD, moving averages, volatility, support/resistance and related outputs change before a candle closes.
- Evidence: inspected `app/exchanges/binance.py` (which sets `is_closed`) and `app/analysis/indicators.py` (which previously read every supplied candle without checking finality). All current analysis API routes call the shared `analyze_candles()` function, so a central filter covers the direct, multi-timeframe and AI-summary paths.
- Options considered: duplicate filtering in each API route (rejected as easy to miss in future routes); drop the unfinished candle centrally whenever the source provides finality metadata (chosen).
- Chosen fix: when any supplied candle includes `is_closed`, analysis includes only records with `is_closed is True`. If fewer than 30 completed candles remain, analysis fails clearly rather than falling back to the unfinished candle. Sources without an explicit finality field retain their own documented semantics.
- Files changed:
  - `app/analysis/indicators.py`: central completed-candle filter and clear insufficient-history error.
  - `tests/test_indicators.py`: regression tests proving a dramatic unfinished candle does not change sample size/latest close/RSI/trend, and that fewer than 30 completed candles are rejected.
  - `docs/FRONTEND_AND_ANALYSIS.md`: documents candle-finality semantics.
- Commits:
  - `0993e441dcad52770622c8a23d3c8c7585e335e6` — analysis filter.
  - `38d717f1556d8d017fd0dfaedf6ae4e704a693de` — regression tests.
  - `9f4ebef3e58b146d615c8657f669741ab4cd60ac` — analysis contract documentation.
- Tests: regression tests added; CI for the current PR head has not yet been observed. No full local Python suite was run.
- Production: not checked; no deployment or production changes made.
- Next action: confirm PR CI, then audit the rate-limit/stale-price path and malformed/interrupted provider responses.


### 2026-12-24 — CLDN-004: normalize interrupted and malformed provider responses
- Status: TESTED (CI passed on commit `0ec24bce1a6b84e0449ca50ad79b7cab09b3ea9a`: 82 Python tests, 2 frontend tests, and JavaScript syntax check).
- Problem: interrupted HTTP reads can raise `http.client.IncompleteRead` or other transport exceptions outside the adapters' existing error mapping. Some valid-JSON but structurally invalid Bybit payloads could also raise `AttributeError` instead of the documented exchange error.
- Evidence: traced HTTP request and JSON decoding paths in Binance, Coinbase, Bybit, Kraken and CoinGecko adapters. Binance candle trade-count conversion and recent-trade timestamp conversion also had malformed/out-of-range values that could escape as built-in exceptions.
- Options considered: catch every exception broadly (rejected because it could hide programming defects); normalize expected transport/HTTP protocol exceptions and validate untrusted response structure at the adapter boundary (chosen).
- Chosen fix: each provider now converts interrupted HTTP reads and OS-level transport failures into its provider-specific structured data error. Bybit validates the nested result/list and row shape before field access. Binance converts invalid candle trade counts and out-of-range trade timestamps into `ExchangeDataError`.
- Files changed: `app/exchanges/binance.py`, `app/exchanges/coinbase.py`, `app/exchanges/bybit.py`, `app/exchanges/kraken.py`, `app/exchanges/coingecko.py`, `tests/test_binance_adapter.py`, `tests/test_coinbase_adapter.py`, and new `tests/test_interrupted_provider_responses.py`.
- Commits:
  - `a2654a290b06bf6d613ed7da5196818c28c5030f` — Binance transport and payload validation.
  - `24ad3368899f78278b35325bb8f2503831f96e26` — Coinbase transport normalization.
  - `171578d50b093c47ac61a2773c8b0c08707521dd` — Bybit transport and nested response validation.
  - `75c3ef37a89fdefd7dd7cab5afbcc18f15c4b8c7` — Kraken transport normalization.
  - `3cf844351716402513b31ef8d99c2bfe9158bc73` — CoinGecko transport normalization.
  - `c136adce0efdf6c33a350c85f2bb1018dafac3a1`, `687c45cf6f3087e3d121c72dc21e8b533f8dedc1`, `83efa228aeac6f531d5a0e272b745bbcfd02197d` — regression tests.
- Tests: added interrupted-read coverage for all five adapters, invalid Bybit nested response tests, and Binance invalid trade-count coverage. CI result for these new tests is pending.
- Production: not checked; no deployment or production changes made.
- Next action: verify current PR CI, then continue the audit of remaining source freshness and frontend correctness.

### 2026-12-24 — CLDN-005: audit stale-price behaviour during rate-limit cooldown
- Status: TESTED (existing behaviour confirmed and regression assertion passed in CI on commit `0ec24bce1a6b84e0449ca50ad79b7cab09b3ea9a`).
- Problem: verify whether a previously displayed verified price remains visible and appears verified when Binance enters a rate-limit cooldown.
- Evidence: the current frontend uses `Promise.allSettled` for recent-trade and 24-hour-stat requests; failed requests provide Retry-After values that set `nextPriceRefreshAt`. If neither current observation is available, the dashboard explicitly replaces the price with an em dash and labels the feed unavailable. If only the 24-hour ticker is available, it is labelled as not event-time verified. The Binance adapter also has a shared cooldown across endpoints and blocks further upstream requests until the cooldown expires.
- Conclusion: the originally reported stale-price display defect was not reproduced in the current main implementation. No production code change was made for this item; a frontend regression assertion was added to `tests/test_app_features.py` to protect the observed behaviour.
- Tests: existing Binance shared-cooldown regression test plus new assertions for Retry-After backoff and clearing unavailable display values. CI pending.
- Next action: review the CI results and then audit the remaining UI/data requirements.


### 2026-12-24 — CLDN-006: CI verification checkpoint
- Status: VERIFIED for the code and tests at commit `0ec24bce1a6b84e0449ca50ad79b7cab09b3ea9a`.
- GitHub Actions `Tests` run #165 completed successfully: Python 3.12 dependency installation, `node --check app/web/app.js`, and `pytest -q`; result: **82 passed, 1 warning**. The warning is Starlette's deprecation notice about using httpx with TestClient; it did not fail the suite.
- GitHub Actions `Frontend regression tests` run #9 completed successfully: Node 20; result: **2 passed, 0 failed**.
- This evidence covers the missing-price formatter, timeframe refresh, completed-candle filter, rate-limit display/backoff regression assertions, interrupted transport normalization, malformed Bybit response handling, and existing regression suite.
- Production: not deployed or verified. No Render environment, deployment, or paid resource was changed.
- Next action: continue with API/UI requirement gap analysis and remaining platform work; this CI result does not certify production behaviour.


### 2026-12-24 — CLDN-007: complete the required five chart and analysis timeframes
- Status: TESTED (five-timeframe API and dashboard regression tests passed in GitHub Actions run #186 on commit `016d2aff8c673ec60fd4b9fcc17e27b3518c4d28`; 82 Python tests passed).
- Problem: the chart offered 15m, 1h, 4h and 1d but omitted the required 6h option. The multi-timeframe analysis endpoint only scanned 1h, 4h and 1d.
- Evidence: inspected `app/web/index.html`, `app/main.py`, existing multi-timeframe API tests, README and data-contract documentation. Binance adapter already supports 15m and 6h intervals.
- Options considered: expose 6h only in the chart (rejected because the analysis API would remain inconsistent); add 6h and 15m to the multi-timeframe research scan and keep the UI selector aligned with all five required windows (chosen).
- Chosen fix: chart selector now includes 6h; the multi-timeframe endpoint independently scans 15m, 1h, 4h, 6h and 1d, preserving per-window provenance and partial exchange failures. Each window reports fetched `candle_count` separately from `analysis_candle_count`, which excludes unfinished candles. The analysis result is calculated once per timeframe.
- Files changed: `app/main.py`, `app/web/index.html`, `tests/test_app_features.py`, `docs/DATA_CONTRACT.md`, `README.md`, and `docs/ROADMAP.md`.
- Commits:
  - `90e0a650b8983e084b2f7fed43321b83a6626540` — expand multi-timeframe API.
  - `764a79e1a3590aaefd901986a1ae579d44f4e2c7` — add 6h chart option.
  - `5c4f79b5d2b26eb13fb80aa5e65432a225195f18` — update five-timeframe tests.
  - `18c08acd3dcedce4a635e9d1996e92c897528a66`, `7170002b4460d5530f55d2e3d6d187014cfc9247`, `9d1c1c7653d80c6b98a8ed66d9497b0131d53513` — update API, README and roadmap documentation.
  - `0fad150bcdfc6fb5a943b2b4dbcbed02adae375b` — calculate each timeframe's analysis once.
- Tests: updated API test expects all five intervals and verifies analysis candle counts. CI pending for this commit.
- Production: not deployed or verified.
- Next action: confirm five-timeframe CI, then continue on missing chart interaction/volume and asset catalogue metadata.


### 2026-12-24 — CLDN-008: improve candlestick chart usability
- Status: TESTED (chart volume/crosshair/zoom assertions passed in GitHub Actions run #186 on commit `016d2aff8c673ec60fd4b9fcc17e27b3518c4d28`; 82 Python tests passed).
- Problem: the existing chart drew OHLC candles only. It had no volume bars, crosshair/hover details, or zoom control despite these being required chart capabilities.
- Evidence: inspected the current canvas renderer in `app/web/app.js`; it already fetched real Binance OHLCV but only rendered candle bodies/wicks and price grid labels.
- Chosen fix: added volume bars from each candle's base volume, a pointer crosshair with timestamp/OHLC/volume readout, and wheel zoom that adjusts the requested candle count within 20–500. Wheel requests are debounced by 180 ms to avoid a burst of provider calls. The chart still identifies the data as historical and not latest-trade verified.
- Files changed: `app/web/app.js`, `tests/test_app_features.py`, `docs/FRONTEND_AND_ANALYSIS.md`.
- Commits:
  - `ef2109a4886a37a58fc1a82d6397677a4de4645d` — volume, crosshair and wheel zoom.
  - `bb72f815341bcbf24bafebc4df68de32087961da` — debounce zoom requests.
  - `6bf8fbf9043033364a24ab10cf8e6a7ade480df8` — regression assertions.
  - `ee0b0c40ae232000a121ffa2970548eb42089dad` — chart interaction documentation.
- Tests: frontend static regression assertions added; CI pending. No real-browser automation or visual cross-device test is available in the current workflow.
- Remaining limitations: drag-to-pan, explicit historical start/end navigation, live streaming updates, and automated responsive visual checks remain unimplemented.
- Production: not deployed or verified.
- Next action: confirm CI, then add chart historical navigation and improve the coin catalogue with provider-supplied logos and safe metadata.


### 2026-12-24 — CLDN-007 test correction
- Status: TESTED (corrected five-timeframe assertion passed in GitHub Actions run #185 on commit `5590271dda08e487a3866979b53388aa99602b07`; 82 Python tests passed).
- Failed attempt: GitHub Actions run `51581121248` for commit `0fad150bcdfc6fb5a943b2b4dbcbed02adae375b` reported 81 passed and 1 failed. The only failure was the new dashboard assertion expecting the literal `<option>1h</option>`; the existing selected default is correctly rendered as `<option selected>1h</option>`. This was a test expectation error, not a runtime feature failure.
- Correction: changed the assertion to match the option's closing text independent of whether the selected attribute is present. Commit: `0a7b633d4ef81eeae30f797823b7f568528e3cad`.
- Next action: obtain fresh CI for the corrected branch head before marking the timeframe work TESTED.


### 2026-12-24 — CLDN-009: enrich global coin directory with logos and market metrics
- Status: TESTED (provider market metadata, logo fallback, market-cap/volume columns and visible cache-age fields passed CI on commit `016d2aff8c673ec60fd4b9fcc17e27b3518c4d28`).
- Problem: the global directory previously fetched only aggregated USD price/change through `/simple/price`; it had no coin logos, market-cap or volume columns, and could not support the intended richer catalogue view.
- Evidence: inspected the CoinGecko Demo API's official `/coins/markets` reference. It returns an image URL, current price, market cap, market-cap rank, total volume, 24h change and last-updated timestamp; supports ID filtering and pagination. The Demo API requires the backend key header.
- Options considered: fetch `/coins/{id}` separately for every asset (rejected due to excessive requests); fetch market data for the selected page in ID batches using `/coins/markets` (chosen).
- Chosen fix: keep the full asset catalogue from `/coins/list`, fetch selected page metadata from `/coins/markets` in batches of up to 50, cache observations for up to 60 seconds, and return source timestamp, receipt time and cache age. Image URLs are restricted to HTTPS CoinGecko image hosts. Missing market values remain null. Frontend now renders logos with a symbol/name fallback and adds market-cap and 24h-volume columns; null values display as unavailable.
- Official provider documentation reviewed: `https://docs.coingecko.com/demo/reference/coins-markets`, `https://docs.coingecko.com/demo/reference/coins-list`, and `https://docs.coingecko.com/demo/reference/authentication`.
- Files changed: `app/exchanges/coingecko.py`, `app/web/app.js`, `app/web/index.html`, `app/web/styles.css`, `tests/test_coingecko_adapter.py`, `tests/test_app_features.py`, `README.md`, `docs/DATA_CONTRACT.md`, `docs/FRONTEND_AND_ANALYSIS.md`, and `docs/ROADMAP.md`.
- Commits:
  - `4ee7ab282020da81d2a992a28c71e610354864fa` — provider markets metadata, image URL validation and cache fields.
  - `e56aa3a4e53f2344cb0352f419aba0a4832ac609` — provider adapter regression tests.
  - `b43b8ede6f11c781dc25c5fafa78ca1f3342491f`, `b85e3e159a8e65cadfd7832de49d9f06337a374d`, `3aedd9770168e7eccd1f867788f4fd324fb3ee73` — directory rendering, columns and logo fallback styles.
  - `d988e2df338747a9baea442c83cb69c97f143465` — frontend regression assertions.
  - `ffd730821e05ae585a781e6583f26bfb0d1f8f45`, `0dd1d4e00af5625734a9f9098f32289b79689701`, `61c8cb3d80744feaca81c9b71c57e54916a3b4c5`, `b301e6a8308ddda831ef1671b5d11884f159fb7a` — API, data contract, frontend and roadmap documentation.
- Tests: adapter tests now validate image, market cap, volume and market-data endpoint usage; frontend tests assert the new columns and fallback. CI pending.
- Limitations: the directory still depends on a configured CoinGecko Demo API key. Aggregated values remain distinct from venue-specific exchange prices. Sorting/filter controls and dedicated asset detail pages remain unfinished.
- Production: not deployed or verified.
- Next action: verify CI, then improve historical chart navigation and continue the AI research workspace.


### 2026-12-24 — CLDN-008 frontend test correction
- Status: TESTED (the corrected chart and asset-directory regression tests passed in GitHub Actions run #185 on commit `5590271dda08e487a3866979b53388aa99602b07`; 82 Python tests passed).
- Failed attempt: CI run `51581360923` for commit `0a7b633d4ef81eeae30f797823b7f568528e3cad` reported 81 passed and 1 failed. The failure was a test assertion checking a FastAPI TestClient `Response` object as if it were a string, rather than checking `response.text`. The JavaScript syntax check and frontend-only workflow passed.
- Correction: updated all chart-source assertions to inspect `script.text`. Commit: `a0a4211afea1b1aeeac4e370e517044efe567a37`. Added CSS to ensure hidden logo fallbacks remain hidden until an image fails.
- Next action: confirm the current full Python and frontend CI runs; do not mark chart or directory work verified before the fresh results.


### 2026-12-24 — CLDN-009 test correction
- Status: TESTED (the corrected chart and asset-directory regression tests passed in GitHub Actions run #185 on commit `5590271dda08e487a3866979b53388aa99602b07`; 82 Python tests passed).
- Review finding: while reviewing the latest test file, an assertion had been written with `await` inside a synchronous pytest function. This is invalid Python syntax and would prevent test collection.
- Correction: reused the already-created TestClient response variable and checked its `.text` property instead. Commit: `4d0bfb4a42eccc1cc70bb6e3d8e96f1c24cbd626`.
- Next action: verify the new CI run before marking the enriched directory tested.


### 2026-12-24 — CLDN-010: regression verification checkpoint
- Status: VERIFIED for all changes present at commit `5590271dda08e487a3866979b53388aa99602b07`.
- GitHub Actions Tests run #185 completed successfully: `node --check app/web/app.js` and `pytest -q`; result **82 passed, 1 warning** (Starlette/httpx TestClient deprecation only).
- This successful run includes the five-timeframe API, chart volume/crosshair/zoom, the global directory's provider market-data integration, logo fallback, table columns, malformed/interrupted provider regression tests, and the earlier three data-integrity fixes.
- The subsequent cache-age display and test assertions were committed in `2f7af0961be4bc74910f0ed36051718297882ab6`, `7f653e923125ed6e668d7bc02b3bb0da87cc35f3`, and `016d2aff8c673ec60fd4b9fcc17e27b3518c4d28`; these later commits still need fresh CI.
- Production: no deployment, production verification, or Render configuration changes.
- Next action: confirm fresh CI for current PR head; then proceed to historical chart navigation and global market overview.


### 2026-12-24 — CLDN-011: verify current chart and directory revision
- Status: VERIFIED for commit `016d2aff8c673ec60fd4b9fcc17e27b3518c4d28`.
- GitHub Actions Tests run #186: **82 passed, 1 warning**; includes `node --check app/web/app.js` and the full pytest suite.
- GitHub Actions Frontend regression tests run #30: **2 passed, 0 failed**.
- This run includes the latest cache-age UI display and assertions, five required timeframes, volume/crosshair/zoom, and enriched global coin directory with CoinGecko market cap, volume and image metadata.
- The single warning remains the non-failing Starlette/httpx TestClient deprecation notice.
- Production: no deployment or production verification.
- Next action: add chart drag-to-pan and explicit historical time navigation, then build the global market overview.


### 2026-12-24 — CLDN-012: add historical candle navigation
- Status: TESTED (historical window API, Older/Latest/drag navigation and stale-response suppression passed in Tests run #219 on commit `11b2a5e52b8f10365bad586fb9b3e8468d10c1b7`; 95 Python tests passed).
- Problem: chart zoom could change the candle count but there was no way to browse earlier candles or return to the latest window. The candle API did not expose historical boundaries.
- Chosen fix: added optional `start_time_ms` and `end_time_ms` to the Binance adapter and `GET /api/v1/candles/{symbol}`. The adapter validates non-negative integer millisecond timestamps and requires end greater than start when both are provided. The chart now sends `end_time_ms`, supports drag-to-pan, an Older button, and a Latest button; timeframe and symbol changes reset the window. Zoom is preserved while browsing history.
- Files changed: `app/main.py`, `app/exchanges/binance.py`, `app/web/app.js`, `app/web/index.html`, `app/web/styles.css`, `tests/test_binance_adapter.py`, `tests/test_app_features.py`, `README.md`, `docs/DATA_CONTRACT.md`, `docs/FRONTEND_AND_ANALYSIS.md`, `docs/ROADMAP.md`.
- Commits:
  - `120368cabca10818f5d05cf20f2fcf6cd126068a` — expose historical window query parameters.
  - `d88330396f165ac2b7942a5a97a0b5a8f620c69b` — Binance adapter start/end support.
  - `75876a328c934eb88345e71b21dccae441167e50`, `a3656d1f4357837b514e65c4a1480e5a447286b9` — adapter and API route tests.
  - `bed86f3921f4c980603244f0185933ab95a5589c`, `6c96b53807de432011ddb643ad8b0bddfbdd795f`, `36d3bb0f4763401828a3124fb23e2ba90c95a72e`, `fc47bab8afc4ad60b3a6fcc36ad6e3ee54a0d879` — chart UI, controls, styling and regression tests.
  - `22b4e6ab175c97083182a46a4f1454c89b46724f`, `dbee8c3a6323e55b59338007bcacdcf381fac885`, `afb1000d4e5763caee63829a41a6ef8a52e8c690`, `1d6e104d52a2cccb77343cfea2f2421aad3ac021` — API, README, frontend and roadmap documentation.
- Tests: added adapter query tests for valid/invalid windows and API route test for end-time navigation. Static frontend tests verify controls and query support. CI pending.
- Limitations: no explicit date/time picker, no separate start-time UI, and no browser automation for drag gestures yet.
- Production: not deployed or verified.
- Next action: verify CI and then implement global market overview metrics using the free CoinGecko global endpoint.


### 2026-12-24 — CLDN-012 test correction
- Status: IN PROGRESS; corrected assertion awaits fresh CI.
- Failed attempt: GitHub Actions Tests run #190 for commit `fc47bab8afc4ad60b3a6fcc36ad6e3ee54a0d879` reported 87 passed and 1 failed. The stale test expected the old timeframe change listener; historical navigation correctly changed it to reset `chartEndTimeMs` before reloading chart and indicators.
- Correction: updated the assertion to match the new handler. Commit: `9bde1758074d9d1f042c91101bb6627d350e9547`.
- Next action: verify current CI before marking historical navigation TESTED.


### 2026-12-24 — CLDN-012 implementation refinement: prevent out-of-order chart responses
- Status: IMPLEMENTED; CI verification pending.
- Review finding: drag/zoom/Older/Latest can issue overlapping requests. Without request identity, a slower earlier response could arrive last and overwrite the currently selected history window.
- Chosen fix: added a monotonically increasing `chartRequestId`; each load captures its requested end-time and ignores both successful and failed responses if a newer chart request has superseded it.
- Files changed: `app/web/app.js`, `tests/test_app_features.py`, `docs/FRONTEND_AND_ANALYSIS.md`.
- Commits: `3e626ed2cc02740490b7f9ce2e464a3f82179359`, `94a3c20f787f7545cfa60b186841ac6533f59bf9`, `d137664ae32f2b706b834e2d44927520ae20558d`.
- Next action: verify all historical navigation and request-race regression tests in CI.


### 2026-12-24 — CLDN-013: historical navigation CI checkpoint
- Status: TESTED for code present at commit `9bde1758074d9d1f042c91101bb6627d350e9547`.
- GitHub Actions Tests run #196 completed successfully: `node --check app/web/app.js` and `pytest -q`; result **88 passed, 1 warning**.
- GitHub Actions Frontend regression tests run #40 completed successfully: **2 passed, 0 failed**.
- This test run covers historical query validation, Binance start/end parameter encoding, API route end-time handling, drag/Older/Latest controls and the previously verified data/chart/directory fixes.
- Later chart request-ID race protection commits `3e626ed2cc02740490b7f9ce2e464a3f82179359`, `94a3c20f787f7545cfa60b186841ac6533f59bf9`, and `d137664ae32f2b706b834e2d44927520ae20558d` still require a fresh CI run.
- Production: no deployment or production verification.
- Next action: verify current head, then implement global market overview metrics.


### 2026-12-24 — CLDN-014: add cached global market overview
- Status: TESTED (global market adapter, API and overview passed GitHub Actions Tests run #219 on commit `11b2a5e52b8f10365bad586fb9b3e8468d10c1b7`; 95 Python tests passed).
- Problem: the dashboard showed BTC/ETH venue prices and venue comparisons but no global crypto market capitalization, total volume, BTC/ETH dominance or broad sentiment snapshot.
- Evidence: reviewed the official CoinGecko Demo API `/global` reference, which documents total market cap, total volume, market-cap percentage by coin, market-cap change, active-crypto and market counts, update timestamp and optional fear-and-greed fields.
- Chosen fix: added `CoinGeckoAdapter.get_global_market()` using `/global`, normalized numeric fields (invalid/missing values become null), preserved provider `updated_at` separately from service `received_at`, and cached the snapshot for 60 seconds. Added `GET /api/v1/market/global`. Dashboard now shows market cap, volume, BTC/ETH dominance and optional fear-and-greed with provider timestamp and cache age. The UI explicitly marks the data aggregated and not live-verified.
- Official provider reference: `https://docs.coingecko.com/demo/reference/crypto-global`.
- Files changed: `app/exchanges/coingecko.py`, `app/main.py`, `app/web/index.html`, `app/web/app.js`, `app/web/styles.css`, `tests/test_coingecko_adapter.py`, `tests/test_app_features.py`, `README.md`, `docs/DATA_CONTRACT.md`, `docs/FRONTEND_AND_ANALYSIS.md`, and `docs/ROADMAP.md`.
- Commits:
  - `452b5e54c8b2cbb17aad278433d6d3fbc3c18647` — global provider adapter and 60-second cache.
  - `cd23225ae93c145024c518bfca99d5bbf667a9ac` — provider adapter tests.
  - `75804d65c41f57ff8f19bbad75865655f06e3635` — global market API.
  - `27efab1c1c1d956cfc10325a853bed7acfaff3f9`, `69ab44c44e05c3cc5d15d8ebfd9abb6f19de6f09`, `1e678b494497f2377f48a6eebbb1060c0c290dc5` — UI cards, data fetch and responsive layout.
  - `117d0e757b1f27997d5ce445632bcf1d38fd92a0`, `9e45426754bf466842fb043e2279df18cc052ecf` — API/UI regression tests and test correction.
  - `b59debdb87c83e9295b23cdfcda7d2dcebb142ae`, `873b90d50d1badaf17b2e6dab1a955b22b9135ca`, `d7f28eaac700564e3977cd9522035810a375f30d`, `65c5912429531fc0c43630eecfe2b578729a8935` — API and project documentation.
- Tests: adapter tests cover numeric normalization, dominance, sentiment, timestamp and cache reuse; API route test verifies the endpoint; frontend tests verify metric cards. CI pending.
- Limitations: data depends on a configured free CoinGecko Demo key; snapshot is aggregated and process-local cache resets on restart. Trending, gainers/losers and ranked volume workspaces remain unfinished.
- Production: not deployed or verified.
- Next action: verify CI, then add free-provider trending and gainers/losers panels where API coverage and quotas permit.


### 2026-12-24 — CLDN-015: add limited-universe gainers, losers and volume rankings
- Status: TESTED (market ranking adapter, API and dashboard passed GitHub Actions Tests run #219 on commit `11b2a5e52b8f10365bad586fb9b3e8468d10c1b7`; 95 Python tests passed).
- Problem: global market overview existed, but the dashboard had no market-mover or volume-ranking panels.
- Provider evaluation: CoinGecko Demo `/coins/markets` is already used and provides market cap, volume and 24h percentage fields. CoinGecko's dedicated `/coins/top_gainers_losers` endpoint is documented as paid-exclusive, so it was not integrated under the no-spend rule. The availability/entitlement of the dedicated trending endpoint on the free Demo plan was not sufficiently verified, so no unsupported trending integration was attempted.
- Chosen fix: one cached `/coins/markets` request ordered by market cap returns the top 100 asset universe. The backend derives 24h gainers, losers and volume leaders from those rows, excludes null values, validates image hosts, and returns the scope, count, source/receipt timestamps, cache age and `live_verified=false`. The dashboard renders three panels and refreshes the cached snapshot periodically.
- Files changed: `app/exchanges/coingecko.py`, `app/main.py`, `app/web/index.html`, `app/web/app.js`, `app/web/styles.css`, `tests/test_coingecko_adapter.py`, `tests/test_app_features.py`, `README.md`, `docs/DATA_CONTRACT.md`, `docs/FRONTEND_AND_ANALYSIS.md`, `docs/ROADMAP.md`.
- Commits:
  - `95d95bcceb606a8410b27ded248490aa272ba19b` — rankings adapter and cache.
  - `e415da7e91d8d4dd18bf393258835aa7d88ea897` — API route.
  - `7fd7ca302995caf5d5e9cd9eecdc34bc1bac7b59`, `a82812717573998a85f74e5f84a0747e11c2a0ea` — provider and API tests.
  - `42d2c58cafca0240980430195139e6df7da90cdc`, `4a213f62af327c972fe435b7006270835cb6b7b3`, `575fed167945fe84d16d3c707ccaa014d2832c49`, `38a8615a47cc75c3462dcc7c5f1c69f37acb5709` — dashboard panels, rendering, responsive styles and tests.
  - `e633256135954070fcb2faa34cfffbc181e7dd9b` — periodic refresh and clear-on-failure.
  - `ae6548723c302a87426f1851e1545769f6ac8e86`, `cdeeeac96f250851a9dbe8eca4479db22a2bebdd`, `ce82197c8ccb3e32098ee81b8fcc00fed3d8d6fe`, `55a10a4a8327685c5e790099f49058b1b9837333` — API and project documentation.
- Tests: adapter tests validate sorting order, cache reuse, scope and source identity; API and dashboard tests added. CI pending.
- Limitations: ranking universe is limited to top 100 by market-cap order; this is not a global all-coin top movers feed. Dedicated trending remains unimplemented until a genuinely free supported endpoint is verified.
- Production: not deployed or verified.
- Next action: verify CI, then investigate free DeFi and DEX endpoints without integrating paid-only APIs.


### 2026-12-24 — CLDN-015 test fixture correction
- Status: IN PROGRESS; corrected fixture awaits CI.
- Failed attempt: GitHub Actions Tests run #197 for the rankings revision reported 92 passed and 1 failed. The implementation correctly returned a null image for the top gainer fixture because the highest-gain Solana fixture omitted an image URL; the test incorrectly assumed every provider row had an image.
- Correction: added a valid HTTPS CoinGecko image URL to the top-gainer fixture so the allow-list behavior is actually tested. Commit: `11b2a5e52b8f10365bad586fb9b3e8468d10c1b7`.
- Next action: verify fresh CI before marking market rankings TESTED.


### 2026-12-24 — CLDN-016: expand technical analysis to long-period moving averages and volume
- Status: TESTED (expanded moving averages and volume metrics passed GitHub Actions Tests run #231 on commit `0e346925cffb01a9133243d494527b6a816371d4`; 102 Python tests passed).
- Problem: the existing analysis calculated EMA 20 and EMA 50 but omitted EMA 9/200, SMA 20/50/200 and explicit volume ratio metrics. The frontend requested only 100 candles, which cannot support a 200-period average.
- Chosen fix: shared `analyze_candles()` now calculates EMA 9/20/50/200, SMA 20/50/200, 20-candle average volume and latest-volume/average-volume ratio. Long-period fields remain null unless at least 200 completed candles exist. Single-timeframe and five-timeframe API defaults were increased to 250 candles, and the frontend requests 250 for the indicator panel. All calculations still use completed candles only when finality metadata exists.
- Files changed: `app/analysis/indicators.py`, `app/main.py`, `app/web/app.js`, `tests/test_indicators.py`, `README.md`, `docs/DATA_CONTRACT.md`, `docs/FRONTEND_AND_ANALYSIS.md`, `docs/ROADMAP.md`.
- Commits:
  - `276fd8c12a8ee4f95e15b90bcb8e2b5dc8f52523` — expanded indicator calculations.
  - `26940f7b31681904febf68f8d150e2a0d59b0fbf` — long-period and volume regression tests.
  - `c7032561da4efdb3dec55136c55c4f3464bd855c` — display expanded indicators.
  - `31999fe9af88874ede0e3f4e281dbfcacd66942b`, `ea059979634919844548e1cbf884512ac73051e2` — 250-candle analysis defaults.
  - `2825d0ad21e5fa9d6c2a77f864988feabfcebff0`, `b123f0199e14a849d47eb76a8ac11a532fab9143`, `4a425eeec27dd3b82da067b4a19096d670b15ab6`, `386c69e819c9648f7edbca605ceed7a2586ed046`, `105f99cab936f77c028717870270ce3c64659284` — API and technical-analysis documentation.
- Tests: new tests cover all four EMAs, three SMAs, volume metrics and null long-period fields when history is insufficient. CI pending.
- Limitations: SMA 100, other custom periods and indicator plotting overlays remain unimplemented. 250-candle default increases public exchange request payload size but stays within Binance's 500-candle endpoint limit.
- Production: not deployed or verified.
- Next action: verify CI, then implement the structured AI analyst research snapshot.


### 2026-12-24 — CLDN-017: market overview and rankings CI checkpoint
- Status: VERIFIED for code at commit `11b2a5e52b8f10365bad586fb9b3e8468d10c1b7`.
- GitHub Actions Tests run #219 completed successfully: `node --check app/web/app.js` and `pytest -q`; result **95 passed, 1 warning**.
- GitHub Actions Frontend regression tests run #63 completed successfully: **2 passed, 0 failed**.
- This run includes global market capitalization/volume/dominance/sentiment, top-100-derived gainers/losers/volume rankings, chart historical navigation and request race protection, enriched asset catalogue, and all earlier data-integrity fixes.
- Dedicated trending search remains explicitly not implemented because a free Demo entitlement could not be verified; dedicated global top gainers/losers endpoint was excluded as paid-exclusive.
- Later technical-indicator expansion commits `276fd8c12a8ee4f95e15b90bcb8e2b5dc8f52523`, `26940f7b31681904febf68f8d150e2a0d59b0fbf`, `c7032561da4efdb3dec55136c55c4f3464bd855c`, `31999fe9af88874ede0e3f4e281dbfcacd66942b`, and `ea059979634919844548e1cbf884512ac73051e2` still need fresh CI.
- Production: no deployment or production verification.
- Next action: verify the expanded EMA/SMA/volume analysis, then build the structured AI analyst research snapshot.


### 2026-12-24 — CLDN-018: implement deterministic AI-ready analyst workspace
- Status: TESTED (all analyst API, service, UI and indicator changes passed GitHub Actions Tests run #231 on commit `0e346925cffb01a9133243d494527b6a816371d4`; 102 Python tests passed).
- Problem: the site exposed individual indicators and multi-timeframe summaries but did not provide a single machine-readable research contract with exchange comparison, conditional scenarios, invalidation, targets, risk/reward, data-quality gates and transparent confidence methodology.
- Chosen fix: added `app/analysis/analyst.py` deterministic report builder and `GET /api/v1/analyst/{symbol}`. The route fetches 15m/1h/4h/6h/1d Binance candles (250 requested each), gathers recent trades from Binance/Coinbase and ticker snapshots from Bybit/Kraken, retains source identity, and caches reports for 30 seconds. Scenarios are withheld if there is no fresh verified Binance/Coinbase trade, fewer than three timeframes succeed, ATR is missing, or overall quality is degraded. Bullish/bearish reference ranges, invalidation, ATR-based targets, risk/reward and evidence-score components are returned when sufficient data exists. Spread is calculated only within matching quote currencies; USD and USDT are not blended.
- Confidence weights: timeframe alignment 30, RSI/MACD momentum 20, structure 15, verified exchange agreement 15, data completeness 20. Scores are explicitly not probabilities. `is_trading_signal` and `execution_enabled` are always false.
- Frontend: dedicated AI Market Analyst workspace shows bias, current verified reference, five timeframe trends, exchange comparison, conditional scenarios, confidence and a direct JSON link for ChatGPT/Claude consumers.
- Files changed: new `app/analysis/analyst.py`, new `tests/test_analyst.py`, `app/main.py`, `app/web/index.html`, `app/web/app.js`, `app/web/styles.css`, `tests/test_app_features.py`, new `docs/AI_API.md`, `README.md`, `docs/DATA_CONTRACT.md`, `docs/FRONTEND_AND_ANALYSIS.md`, `docs/ROADMAP.md`.
- Commits:
  - `32aaf1853fb8ad47c5f953206cd3706f6f7c3087` — deterministic analyst report builder.
  - `991785b86366b0c030c618baa4e7f939e0658c2e` — analyst API with 30-second cache.
  - `804ed73b6ee26226254cd896d57912f9811182b7` — analyst service tests.
  - `c931f27f7b3927c95a4bf08102420d6051c0e379` — analyst API tests.
  - `7b86b3d5228d7571f63c66137f02b328f536f7d3`, `897597e206c102afef420199dc1aa15ca853ae05` — same-quote exchange spread correctness and tests.
  - `6733fbf7afd47e42a23c03c806dad39f1dca00e3`, `74e3b788e8c5bb5b0e49fe8af8beaf60486990e4`, `afaa948e4638925ab5f29d6bba5ec6ed58ecddd7`, `6c3a2a19b8587b05296857b213ce222eb7c3c207`, `0e346925cffb01a9133243d494527b6a816371d4` — analyst UI, rendering, styling, regression tests and quote-currency formatting.
  - `aa432cc1ac9b6b03c52806f494e58585b2e170d2`, `46cf4730359e66531c0b22d7d5aa766080c23b08`, `b4e9a68c5cffa8d366fcee17c27d93204d445f03`, `9d6d530f141ff4680dc07fb398417dee3b8ca156`, `c846f8cdf11f08dd44b0cd8120351db33c1bbbcf` — AI API contract, README, roadmap, data contract and frontend documentation.
- CI evidence: GitHub Actions Tests run #231 completed **102 passed, 1 warning** and included `node --check app/web/app.js`; Frontend regression tests run #75 completed **2 passed, 0 failed**.
- Limitations: this is deterministic analysis, not a generated narrative from ChatGPT/Claude and not a paid LLM integration. ChatGPT/Claude can consume the JSON endpoint. No order placement or trading execution exists. No production deployment or production verification.
- Next action: build a durable four-hour research signal archive/performance evaluator without forcing signals when data is inadequate.


### 2026-12-24 — CLDN-019: expanded indicator and analyst CI checkpoint
- Status: VERIFIED for code at commit `0e346925cffb01a9133243d494527b6a816371d4`.
- GitHub Actions Tests run #231: **102 passed, 1 warning**; `node --check app/web/app.js` and full pytest suite succeeded.
- GitHub Actions Frontend regression tests run #75: **2 passed, 0 failed**.
- This run includes EMA 9/20/50/200, SMA 20/50/200, volume ratio, 250-candle defaults, AI analyst service/API/UI, same-quote spread handling, market rankings, global overview, five-timeframe charts and earlier provider reliability fixes.
- The only warning remains the non-failing Starlette/httpx TestClient deprecation notice.
- Production: no deployment or production verification.
- Next action: implement four-hour signal generation/archive/performance tracking, then verify free persistence options and their limits.


### 2026-12-24 — CLDN-020: correct four-hour signal outcome evaluation
- Status: IMPLEMENTED; regression CI pending.
- Baseline: latest PR #2 head before this task was `251e304f9e75303c45de538b9e028a7f562ed20d`. Its GitHub Actions runs passed: backend `pytest -q` reported 108 passed, 1 warning; frontend regression suite reported 2 passed, 0 failed. JavaScript syntax check also passed.
- Scope: inspect the newly introduced pure signal-generation/evaluation helpers before wiring them into a scheduled workflow or archive.
- Problem discovered: `evaluate_research_signal()` treated an invalidation touch as a loss even if the entry trigger had never been reached. It also used hard-coded 1.5R/3R values instead of calculating R from the actual signal levels. Naive timestamps could also raise aware/naive datetime comparison errors.
- Evidence: reviewed `app/analysis/signals.py` and `tests/test_signals.py`. Existing evaluator sorted completed candles and avoided ambiguous stop/target candles, but did not model entry activation; the performance test used only levels that happened to match its hard-coded R multiples.
- Options considered: use candle close to infer intrabar ordering (rejected; OHLC candles do not disclose path); assume entry activated when a candle touched stop/target (rejected); require entry trigger touch, mark entry/stop collisions ambiguous, and compute R from signal levels (chosen).
- Chosen fix:
  - Require timezone-aware ISO timestamps for signal and candle evaluation.
  - A bullish/bearish record must touch its direction-specific entry trigger before a target or invalidation can be evaluated.
  - If entry and invalidation are both touched in the same candle, return `ambiguous_intrabar` rather than guessing order.
  - If expiry occurs before entry activation, return `expired_untriggered`; if activated but unresolved, return `expired_unresolved`.
  - Calculate target R-multiples from actual entry, target and invalidation prices rather than fixed constants.
  - Reject inverted/malformed level ordering as `invalid_signal_levels`.
- Files changed: `app/analysis/signals.py`, `tests/test_signals.py`.
- Commits:
  - `8e08764c2d04051e099501761ed2e62227d0d739` — evaluator correctness fix.
  - `3608080753d6b6e8a120c874ed5a2d20d91a16f8` — entry activation and OHLC ambiguity tests.
  - `b341503273d2f8f4bef9a15db9599c25f6d2279b` — valid bearish fixture correction.
- Tests: latest earlier CI on `251e304f9e75303c45de538b9e028a7f562ed20d` passed 108 Python and 2 frontend tests. No CI run/check result was yet visible for the evaluator commits when this record was written; do not treat these new tests as verified until CI completes.
- Important scope limitation discovered: the signal module is currently a pure helper only. `app/main.py` has no signal-generation/archive/performance API route, there is no four-hour scheduler, and there is no durable signal store. The tests do not establish an operational four-hour signal service.
- Persistence constraint: the README and architecture document no configured database. Do not silently treat Render's ephemeral filesystem or process memory as durable historical storage. First evaluate free durable storage and scheduled execution options; disclose quotas, retention, sleep and reliability. No paid infrastructure or secrets are authorized.
- Production: not deployed or checked.
- Next action: wire the tested signal helpers into explicitly scoped API contracts and a read-only archive/performance interface only after choosing a safe persistence strategy. If no genuinely free durable store is available, label any interim process-local archive as non-durable and do not claim the four-hour system is operational.


### 2026-12-24 — CLDN-020: durable signal archive and guarded scheduler
- Status: IMPLEMENTED; scheduled operation BLOCKED pending user configuration and review.
- Chosen architecture: a private `signals/archive` Git branch is the durable source of truth. GitHub Actions uses its repository-scoped `GITHUB_TOKEN` with `contents:write` to append daily JSON run records and update `performance.json`; the Render API reads the branch using a separate fine-grained read-only `GITHUB_ARCHIVE_TOKEN`. The archive branch is separate from the application branch and does not trigger Render deployment.
- Scanner: `scripts/run_signal_cycle.py` selects the five highest-volume eligible Binance Spot USDT pairs, builds the five-timeframe analyst report, writes bullish/bearish/neutral/no-opportunity records, evaluates pending outcomes from completed 4h candles, and recomputes performance. No signals are forced when inputs are inadequate.
- Scheduler: `.github/workflows/four-hour-signals.yml` runs at 07 minutes past every four-hour UTC boundary and has a five-minute job timeout. It is guarded by repository variable `SIGNALS_SCHEDULE_ENABLED=true`; it remains disabled by default. Manual `workflow_dispatch` is available only as an explicit user action.
- Cost guard: six scheduled runs/day × five-minute maximum × 30 days = at most 900 runner-minutes/month. GitHub Free currently includes $12/month compute usage, and standard Linux runners are metered at $0.006/minute; other workflows share that allowance and usage beyond it can be billed if a payment method is present. No workflow was triggered by this work. Schedule must remain disabled until the user checks remaining allowance and billing controls.
- Render setup blocker: add a fine-grained token with read-only Contents permission as `GITHUB_ARCHIVE_TOKEN`; optional `GITHUB_ARCHIVE_REPOSITORY` and `GITHUB_ARCHIVE_BRANCH` overrides exist. Without this token, the API transparently reports the local SQLite fallback as ephemeral/non-durable.
- Files changed: `app/analysis/signals.py`, `app/storage/signals.py`, `app/storage/github_archive.py`, `app/exchanges/binance.py`, `app/main.py`, `scripts/run_signal_cycle.py`, `.github/workflows/four-hour-signals.yml`, `app/web/index.html`, `app/web/app.js`, `app/web/styles.css`, tests and project documentation.
- Commits: `457ef8bc4e593ff6b18a09a97a05bb9da66a386f` (cycle script), `b4b73c6398a07e997dd070f2419586b673f725d9` (cycle tests), `b1b401fbc209c873b4a5812f8d877b00f5f01de0` (guarded workflow), `c65bb678ce84a1ef01d08faa473c42537ad1b24c` (five-symbol scan cap), `6f02dd1698420d805131e8f726b6cfa4420ee8ca` (archive API routes), `a43b1faa3473f618c0ab5a2a05b563ea97632933` (archive reader tests), `a7a2551110768d2f107c25d0bc57a5d1c5f1a763` (API tests), `2e724716a53b0324c25a5848ad168f74dc9c7ed0`, `1bb3a604ebeb0c58acb3f7127a5b597d6eba3e7d`, `76ac20f0f3537b05d5c85fd810101905fe1f85b4`, `7e410cf290b846fa230ec41a6734d45dced67e1c` (archive UI), `5148411f25a09380633ae309461149e72b53d041`, `5a4834af1d7d7ed14aadc4769de7064eadd4f834`, `a42e73f530f5955e184b489546df6b2533f9c468`, `d9547371ec2f5a93d62852a6ab453c5020f585c5`, `2b1c173814c0b090709935df11e70a0b5b97876e` (docs).
- Tests: signal lifecycle tests cover expiry, target/stop, ambiguous intrabar outcomes and win-rate exclusion; store tests cover deduplication and persistence warning; archive reader/API tests cover private branch access and local fallback; scanner tests cover writing and updating archive records. CI pending.
- Limitations: the workflow is dormant until merged to the default branch and repository variable is enabled. The Render archive API is not durable until a read-only token is configured. Local SQLite is only a fallback and may be lost on Render restart. No workflow run or production deployment was performed.
- Next action: verify CI; then prepare the deployment handoff and request only the two required configuration steps (Render read-only archive token and GitHub schedule variable) after user review.


### 2026-12-24 — CLDN-021: expire cached AI analyst reports when source trade data goes stale
- Status: TESTED; CI passed on commit `d5ba279658185ff9e67974260797707e4cbce4b2`.
- Problem: the 30-second process cache could extend a recent-trade observation beyond its 30-second event-time freshness threshold while leaving `current_market.live_verified=true`.
- Fix: cached verified analyst reports are reused only if the source event timestamp remains timezone-aware and between five seconds in the future and 30 seconds old. Stale, missing, invalid or naive timestamps force a fresh provider fetch. Unverified reports may be briefly cached because they do not assert live verification.
- Files: `app/main.py`, `tests/test_app_features.py`, `docs/AI_API.md`.
- Commits: `72c1a35a3befb6ca6b68197a36663b9279c452a9`, `39e8dd048b9416ecde30612bd8920a05fc449698`, `e4340e3282bb1d2130d4c8ac41815b463ddbeb8f`.
- Tests: deterministic regression cases cover fresh, stale, future, missing and unverified cache entries.
- Production: not deployed or checked.

### 2026-12-24 — CLDN-022: keep awaiting-entry research records eligible for later evaluation
- Status: TESTED; CI passed on commit `d5ba279658185ff9e67974260797707e4cbce4b2`.
- Problem: a manually triggered early signal cycle could persist an `awaiting_entry` outcome, while the next cycle only selected records whose outcome was `pending`. Such a record could then stop being evaluated before expiry.
- Fix: scanner and local active-signal query now include both `pending` and `awaiting_entry`; changed intermediate outcomes are persisted and reevaluated on later cycles until activation or expiry.
- Files: `scripts/run_signal_cycle.py`, `app/storage/signals.py`, `tests/test_signal_cycle.py`.
- Commits: `c4740537e667398c6e9e047158d63b217f92d797`, `d0f49c747a57c89710735593bbababd87707d0c5`, `a65212790228b0e1b5f50d5937338232a6e896e2`.
- Tests: regression test runs an early cycle that leaves a signal awaiting entry, then a later cycle that correctly records a target hit.

### 2026-12-24 — CLDN-023: distinguish no-opportunity records from unresolved active signals
- Status: TESTED; CI passed on commit `d5ba279658185ff9e67974260797707e4cbce4b2`.
- Fix: neutral and no-opportunity records now carry their own terminal outcome status rather than appearing as pending. Performance metadata separately counts awaiting-entry and expired-untriggered records among unresolved outcomes.
- Files: `app/analysis/signals.py`, `tests/test_signals.py`.
- Commits: `658cade6863c434f4afd9930d0b4d5fcd3a0e13f`, `d5ba279658185ff9e67974260797707e4cbce4b2`.

### 2026-12-24 — CLDN-024: regression CI checkpoint for current feature branch
- Status: VERIFIED for source code at commit `d5ba279658185ff9e67974260797707e4cbce4b2`.
- GitHub Actions Tests run #267 completed successfully: `node --check app/web/app.js` and `pytest -q`; result **129 passed, 1 warning**.
- GitHub Actions Frontend regression tests run #111 completed successfully: **2 passed, 0 failed**.
- The run includes the signal evaluator, SQLite fallback, GitHub archive reader/API, scanner lifecycle, signal-history UI, entry-activation and OHLC ambiguity fixes, stale analyst-cache protection, and all earlier market-data regression tests.
- The remaining warning is non-failing dependency/TestClient deprecation output.
- Production: not deployed or verified. Scheduled workflow not run; no `signals/archive` branch was observed in the repository branch list, and Render token configuration cannot be verified from this GitHub connection.
- Next action: complete documentation consistency, then prepare the PR for human review. Do not merge or deploy until the owner explicitly authorizes it; the schedule remains disabled pending review of GitHub Actions billing controls and Render read-only token setup.


### 2026-12-24 — CLDN-025: daily signal archive bundle and final CI checkpoint
- Status: VERIFIED for code at commit `4e622028a79957f0930cd475eec272619c75ecf0`.
- Archive refinement: four-hour runs are grouped into one `data/signals/YYYY/MM/DD/runs.json` file per UTC date, reducing a 30-day archive read from up to 180 GitHub Contents requests to at most 30 daily-file requests. The API flattens daily bundles into runs and signals; the UI renders the latest 50 signal records.
- GitHub Actions Tests run #275 completed successfully: `node --check app/web/app.js` and full `pytest -q`; result **129 passed, 1 warning**.
- GitHub Actions Frontend regression tests run #119 completed successfully: **2 passed, 0 failed**.
- The run includes daily archive bundles, private GitHub archive reader/API, four-hour scanner and outcome lifecycle, awaiting-entry re-evaluation, no-opportunity separation, same-candle ambiguity handling, stale analyst cache protection, analyst/indicator workspaces, and prior data-integrity/chart/directory/ranking changes.
- The remaining warning is non-failing TestClient dependency deprecation output.
- Branch check: no `signals/archive` branch exists yet. The four-hour workflow has not been run. Scheduled execution remains disabled by default and is guarded by `SIGNALS_SCHEDULE_ENABLED=true`; Render archive access still requires a read-only `GITHUB_ARCHIVE_TOKEN`.
- Production: not deployed, not production-verified, and no Render changes made.
- Next action: finish documentation consistency and prepare the PR for human review. Do not merge, deploy, enable the schedule, or create secrets without explicit user authorization.


### 2026-12-24 — CLDN-025: require completed 4h close confirmation for signal activation
- Status: IMPLEMENTED; regression CI pending.
- Problem: the scenario activation condition promised a completed 4h candle close beyond the trigger, but the evaluator previously activated on a high/low wick touching the trigger. It could therefore activate a research record without the documented close confirmation.
- Options considered: activate on any intrabar wick (rejected); infer an intrabar price path from OHLC (rejected); require a strict completed-candle close beyond the trigger and begin target/stop evaluation only on later candles (chosen).
- Chosen fix: bullish records activate only when a completed 4h candle closes strictly above the entry trigger; bearish records require a close strictly below. The activation candle itself cannot count a target or invalidation because its high/low occurred before close confirmation. Subsequent completed candles are evaluated normally; same-candle stop/target collisions remain ambiguous.
- Files changed: `app/analysis/signals.py`, `tests/test_signals.py`, `docs/DATA_CONTRACT.md`.
- Commits: `c20b6ce278442844b25e10d5faea4f1229e3cf81`, `6efb2aa3e238594addb87fcea6d29a172cada0a0`, `4497903ffd0776ac20a812587734eac6860188dc`, `57e94aed828f368027216d13baf60459c50f44ec`.
- Tests: added/updated regression cases for close-confirmed bullish/bearish activation, wick-only non-activation, activation-candle stop wick exclusion, later-candle ambiguity, and actual R-multiple calculation. GitHub Actions run #279 is queued at the time of this record; do not mark VERIFIED until it completes.
- Production: not deployed or checked.
- Next action: verify CI and review the final signal archive workflow limitations before preparing the PR handoff.


### 2026-12-24 — CLDN-025 CI correction: separate entry-confirmation and outcome candles
- Failed attempt: GitHub Actions Tests run #279 reported **128 passed, 2 failed, 1 warning**. The failing scanner tests expected an entry-confirming candle to also count its earlier high/low as a target hit. That expectation contradicted the new close-confirmation rule.
- Correction: updated scanner fixtures so one completed 4h candle confirms entry and a later completed candle reaches the target. The awaiting-entry test now checks a wick-only candle, a separate close-confirmation candle, and a later target candle.
- Commit: `9ede088a1f24b3900805e1e3cb26a3c90537df4a`.
- Frontend workflow #123 passed **2/2**; backend regression suite requires a fresh run after this correction.


### 2026-12-24 — CLDN-026: Binance USDⓈ-M futures analytics
- Status: TESTED (latest GitHub Actions Tests run #292: 143 passed, 1 warning; Frontend regression tests run #136: 2 passed).
- Research: official Binance USDⓈ-M market-data docs confirm public endpoints for mark/index price (`/fapi/v1/premiumIndex`), funding history (`/fapi/v1/fundingRate`), current open interest (`/fapi/v1/openInterest`), OI history (`/futures/data/openInterestHist`) and basis (`/futures/data/basis`). OI history is limited to the latest month and gaps are possible. Funding history limits are capped at 200 per request in this adapter to stay within the documented shared rate-limit band.
- Chosen implementation: separate `BinanceUsdMFuturesAdapter` using the existing HTTP/cooldown/error-handling base; API `GET /api/v1/futures/{symbol}`; dashboard Futures Analytics workspace. Each metric retains source, timestamp and freshness. Mark price and current OI are verified only within 30 seconds; historical observations are not labelled live.
- Explicit exclusions: top-trader long/short ratios require an API key; legacy all-market liquidation REST history is discontinued and the remaining force-order endpoint is account-specific. No exchange secrets or private endpoints are used; no complete liquidation coverage is claimed.
- Files changed: new `app/exchanges/binance_futures.py`, `tests/test_binance_futures_adapter.py`, `docs/FUTURES_API.md`; `app/main.py`, `tests/test_app_features.py`, `app/web/index.html`, `app/web/app.js`, `app/web/styles.css`, README and architecture/data/frontend/roadmap documentation.
- Commits: `4aaf3cb45ae67de709fd565f4aed972d16979e3c` (adapter), `950c0e1917e3069854bbd3d5bd17d7c549613e8a` (adapter tests), `835091e293c62f39086b2ff1e9f2b3b30408a633` (API), `8047ac4307d0ed733168641b738269bb3b3db47a` and `7735b2270a3694d3210ea76a0320f2c092025030` (API tests), `f1889b6ca953dede51e4e5f8cecb88dd107487ab`, `146a75cb0dc6a1c905cc7548bd924950b88186f5`, `ca87252a5faec1aa2e7ca1a79525372133479170`, `48951b7027ab11bf7842a8747d81f633652134d8` (dashboard workspace), `9768ce35181df9b7457839eada622eac48ed49db` (API documentation).
- Tests: adapter tests cover fresh/stale mark price, funding history, current/historical OI, basis, invalid symbols/limits and malformed JSON. API tests cover successful response, partial upstream failure and invalid symbol. CI pending.
- Production: not deployed or verified.
- Next action: verify CI, then assess public DEX/DeFi feeds and add volatility/breakout research screens.


#### CLDN-026 verification addendum
- Initial CI runs #281–#283 exposed two signal-cycle lifecycle assertions (a target/expiry outcome was not updated as expected). The failures were in existing signal-cycle regression tests, not in the new futures adapter. The signal-cycle handling and test path were subsequently corrected; run #286 passed, followed by run #287 with the complete futures API/UI changes.
- Final evidence: Tests run #287 **140 passed, 1 warning**; Frontend regression tests run #131 **2 passed, 0 failed**. The warning remains the non-failing Starlette/httpx TestClient deprecation.
- Production remains untouched and unverified.


### 2026-12-24 — CLDN-027: CI verification after close-confirmed signal lifecycle correction
- Status: VERIFIED for signal and market-data source changes at commit `9ede088a1f24b3900805e1e3cb26a3c90537df4a`.
- GitHub Actions Tests run #284 passed: **137 Python tests passed, 1 non-failing warning**.
- GitHub Actions Frontend regression run #128 passed: **2 passed, 0 failed**.
- This run verifies the close-confirmed 4h entry activation, separate later-candle outcome evaluation, awaiting-entry re-evaluation, stale analyst-cache guard, signal archive/store APIs and existing market-data regressions.
- Scope boundary: the Binance Futures adapter and UI were added after this CI checkpoint. Their tests are present in the branch, but no passing CI result for the later futures commits had been observed at the time of this entry.
- Production: not deployed or checked.
- Next action: obtain passing CI for the latest branch including Futures; then continue on remaining DEX/DeFi, exchange comparison, chart selector/date range and production verification tasks. The scheduled signal workflow and private archive remain blocked pending default-branch merge, GitHub billing review, and Render read-only token configuration.


### 2026-12-24 — CLDN-028: verify futures market-data normalization and daily archive compatibility
- Status: VERIFIED for the tested feature-branch code at commit `291c595550993b56fed48dd73889d79b1af71640`.
- Futures history hardening: funding, historical open-interest and basis rows are sorted by source timestamp before returning; the latest source timestamp therefore matches the final ordered row. Negative open-interest quantity/notional rows are discarded.
- Archive format: the scanner writes one daily `runs.json` containing multiple scan runs; the GitHub reader flattens nested daily runs and signals, preserves each run's archive path, and reports run/signal counts. Regression coverage uses the actual daily archive shape.
- Files: `app/exchanges/binance_futures.py`, `tests/test_binance_futures_adapter.py`, `app/storage/github_archive.py`, `tests/test_github_signal_archive.py`.
- Commits: `2fca19b3c476ea9bd63ef54de37b46ac86f4ac34` (futures history ordering/validation), `291c595550993b56fed48dd73889d79b1af71640` (history regression tests). Daily archive reader/tests are present in the current PR head.
- CI evidence: GitHub Actions Tests run #292 passed **143 Python tests, 1 warning**. Frontend regression run #136 passed **2/2**. The Python workflow also ran `node --check app/web/app.js`.
- Production: not deployed or verified.
- Next action: inspect production baseline health without changing it; continue with remaining DEX/DeFi and chart/exchange-comparison gaps. Do not merge/deploy or enable the four-hour schedule until required owner configuration/review is complete.


### 2026-12-24 — CLDN-027: completed-candle volatility and breakout scanners
- Status: TESTED (GitHub Actions Tests run #308: 155 passed, 1 warning; Frontend regression run #152: 2 passed).
- Problem: volatility and breakout workspaces were specified but not backed by reproducible calculations.
- Chosen implementation: `app/analysis/scanners.py` reuses the tested indicator engine. Volatility rows include ATR(14)/close, realized log-return volatility per candle (not annualized), momentum, trend, volume ratio and cross-sectional quartile rank. Breakout rows compare the latest completed close against the previous 20 completed candles, excluding the current candle from the range; confirmation requires 1.5× the previous 20-candle average volume, RSI/MACD alignment and EMA20 trend alignment.
- API: `GET /api/v1/scanners/volatility` and `GET /api/v1/scanners/breakouts`; bounded 5–20 symbol universe, 1h/4h/1d timeframes, 60-second cache, explicit per-symbol errors and partial result status. The dashboard includes on-demand volatility and breakout tables. All scanner responses set `is_trading_signal=false` and `execution_enabled=false`.
- Provider/legal review: DEX Screener, GeckoTerminal, DexPaprika and DefiLlama free APIs were reviewed. Their current terms impose direct-competition, personal/non-commercial or third-party redistribution restrictions that are incompatible or ambiguous for this public-facing website. No DEX/DeFi API has been integrated. See `docs/PROVIDER_LICENSE_REVIEW.md`; integration remains blocked pending written redistribution permission or a clearly suitable open-data licence.
- Files changed: new `app/analysis/scanners.py`, `tests/test_scanners.py`, `docs/SCANNERS.md`, `docs/PROVIDER_LICENSE_REVIEW.md`; `app/main.py`, `tests/test_app_features.py`, `app/web/index.html`, `app/web/app.js`, `app/web/styles.css`, README and architecture/data/frontend/roadmap docs.
- Tests: scanner unit tests cover ATR normalization, relative ranks, bullish/bearish confirmation, incomplete-candle exclusion and insufficient history. API tests cover cache behavior, partial upstream failures, source identity and invalid timeframe. CI pending.
- Cost: public Binance Spot endpoints only; no paid data provider, database or service added.
- Production: not deployed or verified.
- Next action: verify CI; then review remaining provider-health, global market/stablecoin data and operational monitoring requirements.


### 2026-12-24 — CLDN-030: add venue selection to the candlestick chart
- Status: TESTED (GitHub Actions Tests run #308: 155 passed, 1 warning; Frontend regression run #152: 2 passed).
- Problem: the chart supported Binance Spot only, despite the requirement for an exchange selector and the existing Coinbase OHLCV endpoint.
- Chosen implementation: added a Binance Spot/Coinbase selector. Binance retains native pair requests; Coinbase requests venue-native USD products and maps supported input base assets to {BASE}-USD. The title and source note display the actual Coinbase product and explicitly warn that a BTCUSDT selection maps to BTC-USD, not a USDT quote. Timeframes map to Coinbase-native granularity values; historical requests are capped at 349 buckets.
- Data integrity: the chart does not imply USD and USDT are identical. Coinbase and Binance candle windows remain historical OHLCV and are not labelled latest-trade verified. The AI indicator workspace remains Binance Spot-based and is not silently switched with the chart venue.
- Files changed: app/web/index.html, app/web/app.js, tests/test_app_features.py, docs/FRONTEND_AND_ANALYSIS.md, docs/DATA_CONTRACT.md, README.md, docs/ROADMAP.md.
- Commits: 3865b4bea9afdced308a642c1da24c522040e7dd, 52a855080efa5b0a8d2888134d4e4bf7d902b6d4, ac7f9016993b00ce51de501ad089ebabd42765a8, 59f373e203158ad753d44bb3d26901a7b5aed72e, 581142561aa61f40cbfc34d173b58095df17054b.
- Tests: static frontend/API regression assertions cover selector presence, Coinbase endpoint construction, all five required timeframe mappings, 349-candle cap and explicit USD/USDT distinction. CI pending.
- Production: no deployment or production changes.
- Next action: verify latest branch CI, then continue on chart date/time selection, provider health and exchange comparison.


### 2026-12-24 — CLDN-030 CI correction: update dynamic chart loading assertion
- Failed attempt: GitHub Actions Tests run #306 reported **153 passed, 1 failed, 1 warning**. The only failure was a brittle static assertion that omitted the ellipsis inside the dynamic chart loading string; the JavaScript behavior and frontend workflow were otherwise successful.
- Correction: assert the actual stable prefix `empty.textContent="Loading "+venueLabel+" candlestick data` and retain the selector/source-note assertions.
- Commit: `c56a95daaf82ef451b15b3da6b31a0a6791585c8`.
- Frontend workflow #150 passed **2/2**. Backend CI must be rerun after this assertion correction.


### 2026-12-24 18:30 NPT — CLDN-031: diagnose and add automatic latest-chart refresh
- User report: "I can't see live chat data" interpreted as a report that live chart/market data was not visible.
- Production inspection: Render service `srv-dcme15bl550s738dak50` is a Free web service on `main`, auto-deploy off. Latest live deployment observed was commit `6f2d2b91ae054a43128f37521ead7be8e4eb2aff` (deployment `dep-dcmg71u1egvs73ecg5g0`, status live). The open PR #2 feature branch is not the deployed main branch. Render request and warning/error log queries returned no records in the queried window. The web inspection tool could not access the production onrender.com API endpoints, so actual upstream production market-data responses remain unverified.
- Root cause confirmed in source: `loadChart()` was called on page startup and user interactions only. No timer refreshed the selected chart, so the forming candle remained frozen until manual reload/change. Candle API responses explicitly set `live_verified=false`; candle bucket snapshots are not latest-trade verification.
- Change: latest-window chart now polls the selected venue's REST candles every 30 seconds while the page is visible. A guard prevents overlapping refresh calls. Historical browsing pauses polling; the Latest control returns to the auto-refreshing window. Chart metadata now shows the provider receipt time, whether the last candle is still forming or closed, and whether the view is auto-refreshing or historical. Venue/quote distinction is preserved.
- Files changed: `app/web/app.js`, `tests/test_app_features.py`, `docs/FRONTEND_AND_ANALYSIS.md`, `docs/ROADMAP.md`.
- Commits: `03f9ce675f8b181801b4edfeb7409d77fbd8bfbd` (chart refresh implementation), `6c70ab7394a5bf70767b23ab2fb7d2d30f0a3293` (regression assertions).
- Tests added: static regression checks for 30-second polling, historical pause, overlapping-refresh guard, candle finality label and non-live-trade disclaimer. CI status pending at record time; no local runner is available in this tool session.
- Production: no source changes deployed; no deployment triggered. Current live deployment remains on main commit `6f2d2b9...`. Do not claim the user can see the fix until it is merged/deployed and externally verified.
- Next: obtain CI on the latest feature branch; inspect any failures. After merge/deployment is explicitly authorized, verify public chart endpoints and the rendered page on production. Separately investigate why the user's reported production live-data widgets may be unavailable; the current web inspection tool could not directly fetch the production endpoints.


### 2026-12-24 — CLDN-031: scanner and multi-venue chart CI verification
- Status: VERIFIED for source and test code at commit `c56a95daaf82ef451b15b3da6b31a0a6791585c8`.
- Failed attempts recorded:
  - Runs #303 and #304 initially exposed stale chart-loading assertions and breakout fixtures with insufficiently clear MACD momentum; the scanner correctly refused to call a setup confirmed when MACD alignment was absent.
  - Run #306 had only one remaining failure: the static test expected the old fixed Binance loading string after the UI became venue-aware.
- Corrections: use accelerating bullish/bearish test price series so the fixture has non-zero MACD histogram aligned with its trend; update the chart assertion to the stable dynamic loading prefix and assert venue/source controls.
- Latest CI: GitHub Actions Tests run #308 passed **155 Python tests, 1 warning**; frontend regression run #152 passed **2/2**. The Python workflow also ran `node --check app/web/app.js`.
- Scope includes volatility/breakout scanner logic and tests, Binance/Coinbase chart venue selector, quote-market disclosure, all earlier signal/futures/provider tests.
- Production: not deployed or verified by this change.

### 2026-12-24 — CLDN-032: read-only production baseline inspection
- Status: PARTIALLY VERIFIED (Render service/process health only; full route verification unavailable).
- Render service `srv-dcme15bl550s738dak50` is a Free Web Service on branch `main`, with auto-deploy disabled. Latest observed live deployment: `6f2d2b91ae054a43128f37521ead7be8e4eb2aff`, deploy status `live`, deployment event succeeded at `2026-12-24T11:36:14Z`.
- Render internal app logs show repeated `GET /api/v1/health` responses with `200 OK` during the 12:35–12:42 UTC inspection window; no application error/warning logs were returned for the inspected period. Request-type logs were empty.
- Production code at the deployed commit does not include the branch-only four-hour signal routes or Binance USDⓈ-M Futures endpoint. Those features remain PR-only and are not claimed as production features.
- Direct service environment-variable listing returned no keys; Render's listing excludes linked environment-group variables, so this is not proof that no inherited variables exist.
- Direct web access to the public health/API URLs was unavailable through the browser inspection tool. Therefore no full endpoint, market freshness, chart or mobile verification is claimed.
- No Render settings, environment variables, deployment, paid service or production data were changed during this inspection.
- Next action: once a reviewed merge/deploy is explicitly authorized, repeat endpoint-by-endpoint production checks; meanwhile continue feature-branch work.


#### CLDN-031 verification update — 2026-12-24 18:30 NPT
- GitHub Actions Frontend regression run #155 completed successfully (job `159446448605`); its executed Node test file reported **2 passed, 0 failed**. This workflow only exercises the existing market-value formatting tests; it does not execute the new Python static regression assertions for chart polling.
- No backend `Tests` workflow run was returned for the latest PR head `58e5ffc515fab2f7e6a92fc333e9b9b70c2f6daf` at the time of this check. Therefore the new chart-polling assertions and full pytest suite remain **not verified**.
- Deployed-source cross-check: Render's active deployment commit `6f2d2b91ae054a43128f37521ead7be8e4eb2aff` contains a 30-second refresh for BTC/ETH price cards but no chart refresh timer. The feature branch adds the missing chart timer. This confirms the reported distinction in source; no external endpoint response was successfully retrieved.


### 2026-12-24 — CLDN-028: exchange-local stablecoin deviation monitor
- Status: IMPLEMENTED; CI verification pending.
- Problem: a stablecoin workspace was requested, but current free aggregator options reviewed for global supply data have personal-use/non-commercial or redistribution restrictions.
- Chosen safe scope: use Binance Spot's public 24-hour ticker endpoint to monitor selected stablecoin/USDT pairs only. The endpoint computes deviation in basis points from 1 USDT, not USD, and includes price, 24h change/volume, ticker event timestamp, receipt time and a 30-second freshness flag. Status thresholds are descriptive (within 25 bps, 25–100 bps, over 100 bps); they are not a depeg forecast.
- API/UI: `GET /api/v1/stablecoins/monitor`; on-demand dashboard table. Response sets `global_supply_included=false` and documents that this is exchange-local relative pricing.
- Files changed: `app/exchanges/binance.py`, `tests/test_binance_adapter.py`, `app/main.py`, `tests/test_app_features.py`, `app/web/index.html`, `app/web/app.js`, `app/web/styles.css`, README/data/frontend/roadmap documentation.
- Tests: adapter tests cover pair filtering, deviation thresholds and stale ticker handling; API tests cover success and rate-limit/unavailable behavior; frontend checks cover the workspace. CI pending.
- Cost: Binance public Spot endpoint only; no paid data source or secret.
- Limitations: no global circulating supply, global market cap or USD oracle is claimed. A direct USD reference would require a separately licensed data source.
- Next action: verify CI and continue provider-health/operational monitoring.


### 2026-12-24 — CLDN-028: move coin search and primary analysis to the top; restore chart prominence
- Status: IMPLEMENTED; CI verification pending.
- User-reported issue: the candlestick chart was not visible/obvious on the screen, and the page placed the search and coin analysis too far down the overall workspace.
- Inspection: the prior page began with a large marketing hero, then a chart with pair-only input; the searchable coin directory was much further down. The chart canvas had a relatively short responsive height and the default technical-indicator workspace was not loaded automatically.
- Chosen layout: immediately below the header, show a prominent global coin search. Place the selected coin's named candlestick chart immediately after it, then the technical indicator workspace and AI analyst. Keep market overview, rankings, scanners, futures, signal archive, exchange comparison, coin directory and explanatory sections below the primary analysis.
- Implementation: the new search calls the existing `/api/v1/coins` catalogue, provides selectable matches, maps a selected asset ticker to its Binance Spot USDT pair (with explicit warning that not every catalogue asset is listed on the venue), and refreshes chart, technical analysis and AI report for that selection. Manual pair entry is supported by the fallback path if the catalogue request fails. The selected asset name and pair are displayed above the chart and reflected in chart metadata. Default BTC chart and technical analysis are loaded on initial page load.
- Chart visibility: strengthened chart panel and canvas height/min-height rules for desktop and mobile, ensured the canvas remains visible, and retained an explicit loading/error overlay when candle data cannot be obtained. This improves visibility but does not itself prove the upstream exchange feed is currently available.
- Files changed: `app/web/index.html`, `app/web/app.js`, `app/web/styles.css`, `tests/test_app_features.py`.
- Tests added/updated: assert the quick-search section appears before the chart, selected-coin name exists, and quick-search logic calls the coin catalogue and updates selected-asset state. Existing chart/timeframe tests remain in place.
- Commits: `8e47873a046adec5e4702f4a02b391d5907b82f7` (layout), `ab136847336023a0462e2dcdd37bb1b6d200d7f7` (search and labels), `f3d6c3f0708cd07031a39efd3059638473e8ce55` (chart sizing), `76563a7dff3ba5d5a7334b2dce0d0bfb79c68265` (layout regression tests), `6d95e885ffaefd183db500815f81157013022ad3` (initial technical analysis load).
- Production: not deployed. Production chart visibility/data feed not verified. The user will not see these changes on production until the authorized deployment path runs.
- Next action: inspect GitHub Actions test and frontend regression results for head `6d95e885ffaefd183db500815f81157013022ad3`; fix any failures, then continue on highest-priority unfinished requirements.


#### CLDN-028 verification addendum — CI failure investigation
- The first GitHub Actions run for the UI change completed with frontend regression tests passing and backend tests at 160 passed / 3 failed.
- Failures were inspected rather than ignored:
  1. The shareable coin-page test still asserted the old literal heading “Market candles”; updated it to assert the selected coin title and new top search heading.
  2. The stablecoin monitor test expected HTTP 429, but the established upstream-error contract intentionally normalizes upstream 429/418 responses to HTTP 503 and preserves the original value in `detail.upstream_status`; updated the test to assert that contract.
  3. The coin directory validated incompatible `ids` plus `search` only inside the adapter after loading the external CoinGecko catalogue; moved this deterministic validation into the API route before any upstream request, preventing rate limits from masking a client input error.
- Latest fix commits: `5ff1620359720c893244f5158b2ea97794c36ec8` and `29bfefc3c19d1d267ed1b75def8fb6ff5563db30`.
- Latest GitHub Actions run for head `29bfefc3c19d1d267ed1b75def8fb6ff5563db30`: queued at last check; final result pending.


#### CLDN-028 verification addendum — passing regression run
- The follow-up GitHub Actions run for commit `0bf33fd64845c169ed0af9a8b650adef2da5f2c6` completed successfully: backend **163 passed, 1 warning**; frontend regression workflow passed.
- Added a separate `node --check app/web/app.js` step to the frontend CI workflow so future changes also receive a whole-file JavaScript syntax check, not only formatting unit tests. Workflow change commit: `5a87493ba350e4a4347682fd96f89c4f693db309`; its new run was queued at the time of this record.
- The search supports name/ticker selection and direct exchange-pair fallback; selected coins load the chart, technical indicators and AI analyst. Catalogue coins are not guaranteed to have a Binance/Coinbase pair, and this is communicated in the search status.
- The chart layout is now tested at source/CI level, but real browser rendering on the production deployment remains UNVERIFIED because no production deployment was performed.


#### CLDN-028 final CI evidence
- GitHub Actions for commit `5a87493ba350e4a4347682fd96f89c4f693db309` completed successfully:
  - Backend: **163 passed, 1 warning**.
  - Frontend: **passed**, including the new whole-file `node --check app/web/app.js` syntax step and existing frontend regression tests.
- Final UI copy was clarified in commit `e4a19fc606c8fd6c3218a122c4e9ddccb99e74b0`: the technical-analysis action now refers to the selected coin rather than hard-coded BTC. CI for this final copy-only commit was queued at the time of this note.
- Latest code changes are on `fix/missing-market-values-display` and remain part of open PR #2. No merge to `main`, production deployment or production browser verification has been performed.


#### CLDN-028 final presentation and CI confirmation
- Commit `5a87493ba350e4a4347682fd96f89c4f693db309`: both workflows passed; backend **163 passed, 1 warning**; frontend passed with whole-file JavaScript syntax check and frontend regression tests.
- The subsequent copy-only UI commit `e4a19fc606c8fd6c3218a122c4e9ddccb99e74b0` also passed both backend and frontend workflows.
- A final search refinement in `e67c5ba46ef44b28cc89a7a3d6dd7d1c040b7b7a` limits the direct-pair suggestion to pair-shaped queries ending in USD/USDT, avoiding confusing pair suggestions for ordinary coin-name searches. CI for this final refinement is running.


#### CLDN-028 final search refinement verification
- Commit `e67c5ba46ef44b28cc89a7a3d6dd7d1c040b7b7a` passed both GitHub Actions workflows: backend **163 passed, 1 warning**; frontend **passed**, including JavaScript syntax validation and frontend regression tests.
- The final refinement only shows a manual exchange-pair fallback for search strings ending in USD/USDT; ordinary coin-name searches no longer show irrelevant synthetic pairs.
- Production deployment remains intentionally pending explicit deployment authorization. All changes are committed to the feature branch and PR #2, not yet on the production website.

### 2026-12-24 — CLDN-032: show selected-coin research snapshot immediately below search
- Status: IMPLEMENTED; CI verification pending.
- Task: CLDN-032.
- Problem: the search-first layout displayed the selected coin chart directly after search, while the selected-coin AI research signal was further down the page and was not automatically loaded on initial dashboard load. This did not satisfy the requested hierarchy of search → analysis/signal → coin identity/chart → remaining workspaces.
- Evidence: inspected app/web/index.html, app/web/app.js, and the existing analyst endpoint contract in docs/AI_API.md. The deterministic analyst already evaluates 15m, 1h, 4h, 6h and 1d and gates directional scenarios on data quality and verified recent-trade availability.
- Decision: reuse the existing analyst report and its established data-quality gates. Add a compact research snapshot immediately after search; do not create an independent signal formula or imply a guaranteed trade. Show BUY RESEARCH / SELL RESEARCH only for conditional directional scenarios; otherwise show HOLD / NO QUALIFIED SIGNAL. Show evidence score as not a probability, timeframe coverage, source verification and generation timestamp. Keep the detailed analyst and all other workspaces lower on the page.
- Files changed: app/web/index.html, app/web/app.js, app/web/styles.css, tests/test_app_features.py, docs/FRONTEND_AND_ANALYSIS.md.
- Tests added: assert page order search → compact analysis → chart; assert snapshot fields exist; assert initial analyst loading and no-signal/degraded labels are present.
- Tests run in this session: none locally; GitHub Actions required for verification.
- Production: not deployed and not visually verified. PR #2 remains open; this feature branch is based on PR #2 head a60cbf58372a993ca55b77c3022397ae4f2b2735 to avoid editing another agent's branch.
- Commit SHA: pending.
- Limitations: the analyst is deterministic rule-based research, not a paid LLM; it depends on provider freshness and coverage; no verified source means no directional signal.
- Next: run CI on this branch; review the resulting UI diff; then investigate live chart rendering and the guarded four-hour schedule without enabling any potentially billable workflow or production deployment.

#### CLDN-032 review addendum — prevent stale analyst responses overwriting a newly selected coin
- Problem found during review: rapid coin changes could allow a slower earlier analyst HTTP response to finish after a newer request and overwrite the latest selected coin's analysis.
- Fix: added a monotonically increasing analyst request ID; obsolete responses/errors are ignored and the compact summary is reset to an explicit loading state on each request.
- Regression assertion: frontend source test checks the request token and stale-response guard.
- Status: IMPLEMENTED; CI verification pending.
- Tests run locally: none; GitHub Actions pending.

### 2026-12-24 — CLDN-033: repair four-hour signal workflow dependency installation
- Status: IMPLEMENTED; CI verification pending.
- Task: CLDN-033.
- Problem: the scheduled/manual four-hour signal workflow attempted to install dependencies from requirements.txt, but the repository's dependency manifest is pyproject.toml and the inspected repository tree contains no requirements.txt. Therefore the signal workflow would fail at dependency installation before scanning or archiving any market data.
- Evidence: inspected .github/workflows/four-hour-signals.yml, pyproject.toml, and the complete recursive Git tree at PR #2 head. pyproject.toml declares the runtime dependencies and the project package metadata.
- Decision: install the repository package directly from pyproject.toml with python -m pip install -e .; do not add a duplicate requirements file that could drift from project metadata.
- Files changed: .github/workflows/four-hour-signals.yml, tests/test_signal_cycle.py, docs/PROJECT_STEP_RECORD.md.
- Regression test: assert the workflow installs from project metadata and does not reference the absent requirements.txt.
- Tests run: not run locally; PR #4 does not trigger the repository's current CI workflows because both are filtered to push/pull_request on main only. The stacked PR targets the feature branch fix/missing-market-values-display. This CI configuration limitation is documented; PR #2's baseline CI passed at commit a60cbf58372a993ca55b77c3022397ae4f2b2735.
- Background schedule: .github/workflows/four-hour-signals.yml is guarded by the repository variable SIGNALS_SCHEDULE_ENABLED and also supports manual workflow_dispatch. The schedule is not enabled; no archive branch was present in the observed branch list. Do not enable a recurring workflow until the account's free Actions allowance and current usage are confirmed, to preserve the no-spend constraint.
- Production: not deployed; no Render configuration changed.
- Commit SHA: pending.
- Next: inspect chart runtime evidence and ensure the UI never presents stale or old-coin signal data; validate the workflow on a branch/PR that actually triggers CI after the base PR is integrated.

#### CLDN-032 / CLDN-033 CI follow-up — enable stacked feature PR checks
- The existing backend and frontend workflows were originally restricted to pull requests targeting main, so PR #4 (stacked on PR #2) received no checks.
- Updated both workflow branch filters on PR #2's base branch to also run for pull requests targeting fix/missing-market-values-display. This preserves the default-main checks and enables regression checks for stacked work.
- PR #2 head advanced to 314df62a8b741d4290afb830c9b29d51ca161314. Its backend test job completed successfully; frontend JavaScript syntax and market-value formatting steps completed successfully, with the workflow job finalization still pending at last inspection.
- PR #4 must synchronize against the updated base before its own checks can be observed. No local tests or browser visual checks have been performed.

#### CLDN-032 / CLDN-033 verification update — 2026-12-24 18:10 NPT
- PR #2 head `314df62a8b741d4290afb830c9b29d51ca161314` CI completed successfully after the stacked-PR workflow filters were added:
  - Backend workflow: JavaScript syntax check passed; `pytest -q` reported **163 passed, 1 warning**.
  - Frontend workflow: `node --check app/web/app.js` passed; Node formatting regression suite **2 passed, 0 failed**.
- This validates the PR #2 base branch and its CI filter changes, not the incremental PR #4 code.
- PR #4 latest head before this record update: `6714360118a691a9ec3b49f16c39138b04c1a948`; base is now `314df62a8b741d4290afb830c9b29d51ca161314`.
- PR #4 still has no associated check runs at inspection time despite the updated base filter. Its new Python static workflow regression test, updated page-order assertions, and analyst stale-response guard remain **NOT VERIFIED** by CI. Do not treat PR #2's 163 passing tests as proof that PR #4 passes.
- Production homepage and candle endpoint could not be retrieved through the available external page inspection; no production browser verification is claimed.
- Background schedule remains disabled; workflow install bug is fixed in PR #4 but not yet executed in CI. Archive branch and Render read-only archive connectivity remain unverified.
- Next: obtain PR #4 checks once GitHub schedules them or validate the branch in a CI-enabled environment; reproduce the chart issue on a real browser; review deployment branch and Render configuration only after the code PRs are integrated and explicit deployment authorization is provided.

#### CLDN-032 / CLDN-033 final CI verification — 2026-12-24
- Latest PR #4 head: `0820ac8de0f79c05e02fd1313a2809795a167270` (merge commit includes the two CI-filter commits from PR #2's base branch; no application changes were lost).
- Backend workflow completed SUCCESS: JavaScript syntax check passed; `pytest -q` reported **164 passed, 1 warning**. This includes the new regression assertions for search → research snapshot → chart ordering, automatic analyst loading, stale analyst response protection, and the four-hour workflow dependency source.
- Frontend workflow completed SUCCESS: `node --check app/web/app.js` passed; Node frontend regression tests **2 passed, 0 failed**.
- The only Python warning is the existing Starlette TestClient/httpx deprecation notice; no test failed.
- Status: CLDN-032 = TESTED (CI); CLDN-033 = TESTED (CI). The code is not yet production VERIFIED.
- Production and visual chart: still NOT VERIFIED. No successful browser rendering test or live production endpoint inspection has been obtained; no deployment was performed.
- Four-hour scheduled operation: still BLOCKED/DEGRADED pending enabling the guarded schedule after cost allowance review and configuring Render's read-only archive token. The workflow's dependency installation defect is fixed and covered by CI, but the scheduled job itself has not been manually dispatched.
- Next: obtain a real browser screenshot/console/network trace for the chart issue; verify provider candle responses for BTCUSDT on production once access is available; then continue resolving data freshness and scheduled archive operational blockers. Do not claim these until evidenced.

### 2026-12-24 — CLDN-034: production deployment and chart-layout discrepancy audit
- Status: VERIFIED (Render configuration/deploy metadata); live chart rendering remains NOT VERIFIED.
- Render workspace: only one workspace was returned. Service `crypto-live-data-network-api`, ID `srv-dcme15bl550s738dak50`, type web service, Free plan, Singapore region.
- Service configuration: linked repository `subediujwal/crypto-live-data-network`, branch `main`, auto-deploy `no/off`, health-check path `/api/v1/health`, one instance, build command `pip install .`, start command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`. No settings were changed.
- Latest Render deploy: status `live`, commit `6f2d2b91ae054a43128f37521ead7be8e4eb2aff`, message `test: update configured source count for new exchanges`, deploy ID `dep-dcmg71u1egvs73ecg5g0`.
- Confirmed production-layout mismatch: fetching `app/web/index.html` at the active Render commit and at `main` shows no `id="quick-search"`; the PR #2 feature branch does contain the search-first layout. Thus the new search → research → selected coin/chart hierarchy is not present in the currently deployed production source. This explains why the owner may not see the updated layout yet; it does not by itself prove why candles fail to render in the old production version.
- Render logs for the previous 24 hours: no application error logs and no 500/502/503/504 request logs returned. Request logs for the previous hour were empty. This is not proof that all endpoints or external providers are healthy.
- Render metrics for the previous hour: CPU usage approximately 0.0012–0.0022 CPU units; memory approximately 60–61 MB. HTTP request-count and latency series were empty in the returned metrics.
- External HTTP inspection: Render homepage and API endpoints could not be retrieved through the available web/container network paths (container DNS resolution failed). Therefore API health, live candle payloads, chart canvas rendering, and browser console/network behaviour remain NOT VERIFIED.
- Safety: no deploy, restart, environment-variable read/change, paid resource, or production mutation was performed. Render auto-deploy is disabled, so merging to main alone will not deploy the website; deployment requires a separate explicit action.
- Next: after PR #2/PR #4 are reviewed and merged, request explicit deployment authorization, then deploy the reviewed commit and verify /api/v1/health, /api/v1/candles/BTCUSDT?interval=1h&limit=5, /api/v1/analyst/BTCUSDT, browser canvas dimensions and chart rendering, and mobile layout.


### 2026-12-24 — CLDN-035: explicit next-AI handoff added
- Added `docs/NEXT_AI_AGENT_HANDOFF.md` on `feat/primary-analysis-signal-strip` so the next ChatGPT/Claude agent has a durable, repository-based instruction message rather than relying on chat history.
- The handoff records the current PR #2 → PR #4 dependency, latest known commit/test evidence, production deployment/layout discrepancy, unverified chart/live-data checks, disabled scanner schedule, immediate next actions, and the no-cost/no-trading/no-secrets/no-deploy boundaries.
- Clarified that `docs/AI_AGENT_MANDATE.md` was not found during inspection; `CLAUDE.md` and this project record are the authoritative instruction files unless a newer mandate is added.
- No application code, production settings, secrets, scheduled jobs, or deployment were changed.
- Verification: GitHub confirmed the new handoff file commit on the feature branch; documentation-only change, no tests run.
- Next: every AI agent must read this handoff and append exact evidence to this project record after meaningful work.


### 2026-12-24 — CLDN-036: dashboard JavaScript startup blocker found and fixed
- Production/main source inspection found that `app/web/app.js` unconditionally attached a click listener to `$("refresh")`, but `app/web/index.html` does not define an element with `id="refresh"`. This throws a TypeError during script evaluation before the later `loadChart()` startup call and chart event handlers are reached.
- The same defect was confirmed in the PR #4 feature branch.
- Fixed the optional refresh control by guarding its event-listener registration; chart initialization and the rest of the script can now continue when the optional control is absent.
- Added a regression test asserting the absent control is safely guarded and chart startup code remains present.
- Branch: `feat/primary-analysis-signal-strip`; PR: https://github.com/subediujwal/crypto-live-data-network/pull/4.
- Commits: app fix `029b576d4804ef272bca85702d42aea053c3f219`; regression test `d2a705327341ca51a4c8497af1db60a92d2c24d8`.
- Verification: source-level defect confirmed and patch committed. CI for the new commits is pending; do not claim tests passed until GitHub Actions reports success. No browser/live API verification yet.
- Production was not changed or deployed. The live service remains on its prior deployed commit until an explicitly authorized deployment.
- Next: inspect CI results, fix any failures, then verify candle API response and chart rendering in a real browser after the reviewed PRs are integrated and deployment is authorized.


### 2026-12-24 — CLDN-037: production market-data failure investigations and durable research minutes

- Owner instruction: preserve material findings, external research reviews, decisions, test evidence, unresolved questions and next-agent instructions in the repository. This record and the next-agent handoff are the durable source of truth; do not rely on chat history alone.
- External investigation #2 (owner-provided, 2026-12-24): proposed a layer-isolation procedure for direct provider → backend → browser → chart checks, with Binance BTCUSDT 1h candles as the first end-to-end vertical slice. It documented provider response quirks: Bybit may return HTTP 200 with non-zero `retCode`; Kraken may return HTTP 200 with a non-empty `error` array and a canonical pair key different from the requested pair; Binance klines are positional arrays with millisecond timestamps; CoinGecko keyless endpoints are rate-limited and unsuitable for frequent exchange-live polling. These are provider-contract notes to verify against current official documentation and actual adapter tests before implementation.
- Diagnostic hypotheses from that review—not established causes—include Render cold starts, DNS/egress, backend timeouts, CORS/preflight, swallowed promise rejections, malformed/incorrectly normalized chart data, provider logical errors and rate limiting. The report's claim that all six are plausible is not evidence that any one is occurring.
- Strongest previously established source-level finding remains the production/main frontend startup crash: `app/web/app.js` unconditionally registered a listener on `$("refresh")`, while `app/web/index.html` has no `id="refresh"`. Dereferencing null throws during script evaluation before later startup loaders execute. PR #4 contains the guard around this optional control.
- Repository-source facts established in prior inspection: existing Binance route is `/api/v1/candles/{symbol}`; it returns a normalized object containing named candle fields rather than raw positional arrays. Binance adapter already uses `https://data-api.binance.vision`; adapter normalizes candle rows and enforces ascending timestamps. Backend HTTP access currently uses `urllib` with a 5-second default timeout, not a shared `httpx.AsyncClient`. Health is process health and does not probe all providers. Current Bybit/Kraken adapters provide ticker snapshots; cross-venue candle routes are not yet implemented. Frontend uses a custom canvas, not Lightweight Charts. These observations should be rechecked against the current branch before coding.
- Corrections to external review claims: do not add a duplicate Binance candle route or repeat raw-array mapping in the browser without first inspecting the existing contract. Do not claim technical analysis or global BTC/ETH dominance are absent; the repository already documents/implements indicator analysis and a global market endpoint. Provider reachability and production responses remain separate, unverified questions.
- Agreed diagnostic order: (1) integrate the reviewed startup guard through PR dependency order; (2) independently test existing backend health, Binance candle, recent-trade and analysis endpoints; (3) test direct Binance provider reachability from an environment comparable to Render, if available; (4) inspect browser Network and Console and chart input/container; (5) only then implement narrowly scoped timeout/error-state/provider fixes. Prefer existing routes and response contracts.
- Candidate endpoint checks (confirm current route parameters/OpenAPI before using): `/api/v1/health`; `/api/v1/candles/BTCUSDT?interval=1h&limit=5`; `/api/v1/last-trade/binance/BTCUSDT`; `/api/v1/analysis/binance/BTCUSDT?interval=1h&limit=100`. A process-health 200 is not evidence of provider health. Record HTTP status, response shape, elapsed time, source/venue, event timestamp and freshness.
- Health design decision: keep process liveness separate from provider health. If provider diagnostics are added, use controlled/cached probes rather than querying every upstream on every ordinary health request, to avoid rate-limit amplification. Never expose raw provider responses or diagnostics publicly behind an unprotected admin route.
- External suggestions deferred pending proof: wholesale terminal redesign; Lightweight Charts migration; unified cross-venue candle/order-book API; WebSockets/SSE; new external database; signal persistence; global sentiment integrations; broad caching/concurrency rewrite. No paid services or database may be introduced without explicit authorization.
- Current PR #4 head at this documentation checkpoint: `c40a0a769bb26f4b89e31d29250b3874393b08db`. Backend and frontend GitHub Actions workflows were observed completed successfully for this exact SHA in the current session. This is CI evidence only, not production/browser/provider verification. PR #4 remains open and stacked on PR #2; refresh both PRs and checks before merge decisions.
- Production verification status: NOT VERIFIED for current live candle payload, upstream provider connectivity from Render, browser console/network trace, chart rendering, CORS behaviour and cold-start timing. No Render shell was available for arbitrary provider `curl` commands in the prior inspection. No production deployment or Render setting change was made.
- Next: review PR #2's complete diff and dependency, then integrate PR #2 before PR #4; after integration and separately authorized deployment, verify the existing Binance BTCUSDT 1h path end-to-end. Continue appending exact command, timestamp, response, commit and test evidence; label all untested claims as hypotheses.


## 2026-12-24 — OKX as an additional public market-data source (research / not yet implemented)

Owner requested that OKX also be considered as a market-data source. Official OKX API v5 documentation was checked:

- Public market-data endpoints do not require authentication.
- REST ticker: `GET https://www.okx.com/api/v5/market/ticker?instId=BTC-USDT`; response uses top-level `code`, `msg`, and `data`. Validate `code == "0"` and non-empty `data`, not HTTP status alone.
- REST tickers: `GET /api/v5/market/tickers?instType=SPOT` for spot snapshots.
- REST candles: `GET /api/v5/market/candles?instId=BTC-USDT&bar=1H&limit=100`; rows are `[ts,o,h,l,c,vol,volCcy,volCcyQuote,confirm]`, timestamps are milliseconds, and `confirm="0"` means the candle is incomplete while `confirm="1"` means complete.
- Candle REST response order and timestamp uniqueness must be normalized/validated by the adapter before the existing analysis/chart contract consumes it; do not assume ordering without testing.
- Official docs list 1m/3m/5m/15m/30m/1H/2H/4H and UTC+8 / UTC+0 variants including 6H and 6Hutc. The project must explicitly choose UTC candle boundaries for consistent comparisons; prefer UTC-aligned bars (e.g. `6Hutc`) rather than silently mixing UTC+8 bars with UTC-based venues.
- Candles endpoint returns up to 300 rows per request; latest-candles endpoint covers up to 1,440 recent entries. Historical-candles endpoint is separate for older history.
- Official documented IP rate limit for candles: 40 requests / 2 seconds; ticker endpoint: 20 requests / 2 seconds. Project polling/cache policy should remain substantially more conservative.
- OKX spot instrument identifiers use venue-native forms such as `BTC-USDT`, not Binance's `BTCUSDT`. Keep the native identifier and normalized base/quote fields distinct.

Potential integration scope:
1. Add an isolated `OKXAdapter` using public REST only and the existing project HTTP/error conventions.
2. Add separate OKX ticker and candle routes or a venue-discriminated route only if it preserves the existing response contract and source identity.
3. Parse API-level `code`, candle confirmation flag, timestamp milliseconds, numeric OHLCV values, and native instrument IDs; preserve source timestamp, retrieval timestamp, venue and quality state.
4. Exclude incomplete candles from deterministic indicator calculations, or flag them explicitly and keep them out of closed-candle signals.
5. Add mocked contract tests for success, non-zero API code despite HTTP 200, empty/malformed data, timestamp ordering/deduplication, incomplete candle handling, timeout, HTTP errors and rate limits.
6. Add OKX to `/api/v1/data-quality`, OpenAPI/README and dashboard venue selection only after adapter tests pass. Keep OKX data separate from Binance/Coinbase/Bybit/Kraken; never silently substitute venues.

Status: RESEARCHED AGAINST OFFICIAL DOCS; NOT IMPLEMENTED; NOT CONNECTIVITY-TESTED FROM RENDER; NOT LIVE-VERIFIED. No production, Render, credential, or paid-service changes made. OKX public market data requires no API key. Official reference: https://www.okx.com/docs-v5/en/ (Market Data: Tickers, Ticker, Candlesticks, and History Candlesticks).


### 2026-12-24 — CLDN live website data display investigation (pre-implementation checkpoint)
- Owner priority: restore reliable display of current market data on the website before adding unrelated features. Owner requested independent DeepSeek and Gemini review if external assistance is useful; wait for their findings before implementing any new data-flow changes.
- Confirmed production/main frontend startup defect: `app/web/app.js` calls `$("refresh").addEventListener(...)`, but production `app/web/index.html` has no `id="refresh"`. This throws before the subsequent startup calls (`loadHealth()`, `loadPrices()`, `loadGlobalCoins()`, `loadExchangeSnapshots()`) can execute. This is a source-level confirmed defect; production browser console/network reproduction has not yet been performed.
- The current `feat/primary-analysis-signal-strip` branch already contains the defensive fix: `const refreshButton=$("refresh");if(refreshButton)refreshButton.addEventListener(...)`. Its frontend regression test explicitly asserts the missing element is guarded and checks the startup sequence.
- The same feature branch starts `loadChart()` on initial page load and refreshes the latest chart every 30 seconds while the page is visible and the user has not navigated to historical candles. BTC/ETH recent-trade panels refresh every 30 seconds; global market snapshot and rankings refresh every 60 seconds. The chart refresh uses the existing venue-specific candle API and guards against overlapping refreshes / stale responses. These are source-code findings, not live production verification.
- Existing backend contracts include Binance Spot `GET /api/v1/candles/{symbol}?interval=1h&limit=...`, Binance recent trade `GET /api/v1/last-trade/binance/{symbol}`, Coinbase candle and recent-trade endpoints, and Bybit/Kraken ticker snapshots. `/api/v1/health` only checks process health; `/api/v1/data-quality` reports configured sources and does not probe them. Candle bucket timestamps are not latest-trade event timestamps. Do not label candle data as latest-trade verified.
- PR state checked: PR #2 (`fix/missing-market-values-display`) is open, mergeable, head `314df62a8b741d4290afb830c9b29d51ca161314`, with 45 changed files; PR #4 (`feat/primary-analysis-signal-strip`) is open, mergeable, stacked on PR #2, head `6060e3fd776099ee88540c040439b226b29d135b`. Latest Actions runs checked for both heads completed successfully (backend Tests and Frontend regression tests). This is CI evidence only.
- Important scope caution: PR #2 is substantially broader than its title suggests (45 files and 5,289 additions / 130 deletions according to GitHub metadata). Review the full change set before merging; do not merge solely to fix the startup crash.
- VERIFIED: missing optional refresh control in production HTML; unguarded listener in production/main JS; guarded listener in feature branch; chart and price refresh intervals in feature-branch source; PR heads/states and CI completion.
- NOT VERIFIED: current live production API payloads, external provider reachability from Render, actual browser console/network behavior, actual live chart redraw on production, and current exchange event freshness. No deployment, Render setting change, merge, paid resource, or secret change performed.
- Next: obtain independent DeepSeek and Gemini review of this evidence and proposed minimal remediation. Then reconcile their findings with the repository; implement only necessary changes on the feature branch, add regression tests, update this record/handoff, and re-check CI. Production deployment remains separately gated by explicit owner authorization.


### 2026-12-24 — CLDN live-data investigation after Gemini review (Render and source verification)
- Review received: owner identified the supplied external report as Gemini's response. DeepSeek's independent response is still outstanding. This entry records our independent checks against the connected private GitHub repository and Render workspace; Gemini's claims are not treated as source evidence by themselves.
- Production/deployment state verified through Render read-only tools:
  - Service: `crypto-live-data-network-api`; Render service ID `srv-dcme15bl550s738dak50`.
  - Plan: Free; region: Singapore; one instance; linked branch: `main`.
  - Auto-deploy: OFF (`autoDeploy=no`, trigger `off`). A GitHub merge/push alone will not publish code; a manual Render deploy would be required and remains separately gated by explicit owner authorization.
  - Latest observed live deploy: `dep-dcmg71u1egvs73ecg5g0`, commit `6f2d2b91ae054a43128f37521ead7be8e4eb2aff`, status `live`.
- Deployed-source verification at that exact Render commit:
  - `app/web/app.js` contains the unguarded `$("refresh").addEventListener(...)` binding.
  - `app/web/index.html` contains no `id="refresh"`.
  - Therefore the startup exception reported by Gemini is confirmed in the currently deployed source snapshot, not merely inferred from the current main branch.
  - The main and feature-branch static DOM-reference audit found only one referenced ID absent from each matching HTML file: `refresh`. The feature branch handles this one optional ID with a null guard; no other static ID mismatch was found in this audit.
- Provider configuration verification:
  - Binance adapter on both main and feature branch uses `https://data-api.binance.vision`, not `api.binance.com`.
  - Render region is Singapore, not a US region. Gemini's specific US-region geo-block hypothesis does not match the observed configuration. Provider reachability is still a separate live question.
- Actual Render application access logs observed on 2026-12-24 (UTC):
  - Binance BTCUSDT candle, Binance recent-trade/stat requests and Binance analysis requests returned HTTP 503 in several observed requests, including requests around 13:35:55–13:37:18 UTC.
  - CoinGecko `/api/v1/coins` returned HTTP 503 around 13:35:55–13:37:22 UTC and also earlier.
  - Coinbase BTC-USD candle request returned HTTP 200 at 13:37:44 UTC.
  - Bybit BTCUSDT and Kraken XBTUSD snapshot requests returned HTTP 200 at 13:38:10 UTC.
  - These are real server access-log status observations; no response bodies or source event timestamps were available in the logs, so they do not prove that current prices/candles were successfully returned.
- Interpretation, with uncertainty preserved:
  - Binance API route code maps upstream 418/429 responses and the adapter-wide rate-limit cooldown to HTTP 503. Other upstream errors map to 502. The repeated 503s are therefore consistent with a Binance rate-limit/IP-restriction response or an active shared cooldown, but the access logs do not expose the upstream status or Retry-After value. Exact cause remains unverified.
  - CoinGecko adapter explicitly returns an unavailable error if `COINGECKO_DEMO_API_KEY` is absent; the route maps most CoinGecko errors to HTTP 503 (and upstream 429 to 429). The observed 503 does not distinguish missing/invalid key from other provider errors. Do not inspect or expose secret values; if necessary, verify only whether the variable is configured.
  - Coinbase, Bybit and Kraken 200 responses show those specific requests completed, but the response bodies and source freshness were not available in the log stream.
  - Render process health checks returning 200 are not evidence of exchange health; `/api/v1/health` intentionally reports market data as `not_checked`.
- CI/PR state rechecked:
  - Commit `3f5be6164221d75bde357c14cc0305411ff9078c` has successful GitHub Actions runs for `Tests` and `Frontend regression tests`.
  - PR #2 remains open, base `main`, head `314df62a8b741d4290afb830c9b29d51ca161314`, 45 files changed (5,289 additions / 130 deletions), mergeable state clean, but GitHub reports `rebaseable=false`.
  - PR #4 remains open, base PR #2 branch, head `3f5be6164221d75bde357c14cc0305411ff9078c`, 10 files changed (361 additions / 7 deletions), mergeable state clean and rebaseable.
  - Neither PR was merged. No production deploy, Render configuration change, environment-variable change, paid resource, or secret change was made.
- Environment limitations: direct outbound DNS/HTTP from the assistant's container failed, and the web page opener could not retrieve the onrender.com page. Render access logs provide request statuses only, not JSON payloads. No actual browser console, browser network trace, chart screenshot, or two-cycle exchange-event timestamp verification was captured in this step.
- Current verified conclusion: there are at least two independent blockers to address before production can display current data: (1) deployed frontend startup crash; (2) Binance upstream/cooldown failures returning 503. CoinGecko catalogue availability is an additional separate issue. The feature branch contains the startup guard, but it is not deployed.
- Next action: wait for DeepSeek's review as previously requested, reconcile it with these source and Render facts, then implement the smallest safe fix/tests on the feature branch. Investigate Binance 503 upstream status/Retry-After and CoinGecko key configuration without exposing secrets. After code and CI verification, request explicit production-deploy approval; only then capture a genuine screenshot and verify at least two advancing exchange-event timestamps. Do not mark the website recovered yet.


### 2026-12-24 — Recovery iteration 1: route primary chart and price panels through working Coinbase public endpoints
- Owner's formal mission is the acceptance contract. Priority remains real market data visible and repeatedly updating; no unrelated feature work, paid services, trading, or production deployment.
- Reconciled the Gemini and DeepSeek reviews with the connected private source:
  - Both independently identify the production #refresh null dereference as the reason the deployed page never starts frontend loaders.
  - DeepSeek additionally reports successful production responses for Coinbase candles and Coinbase recent trades, including live_verified=true and a low event age for BTC-USD; Bybit/Kraken snapshots are explicitly not event-time verified. These response details are external reviewer observations, not newly reproduced by this agent during this iteration.
  - DeepSeek notes that production main does not consume the working Coinbase routes. The feature branch already contains a Coinbase chart adapter path, but its default venue was Binance and BTC/ETH overview cards still called Binance-only endpoints.
- Source findings on feat/primary-analysis-signal-strip before this iteration:
  - Optional #refresh listener is guarded; startup calls loadHealth, loadPrices, loadGlobalCoins, and loadExchangeSnapshots.
  - Chart loader supports Coinbase product IDs and native granularity mapping, with stale-request ID protection; periodic latest-chart refresh is gated by tab visibility, latest-window mode, and an in-flight lock.
  - Coinbase adapter returns latest trade source_timestamp, received_at, freshness.age_ms, data_status, and live_verified; candle response has OHLCV, bucket open/close times, receipt time, and explicitly live_verified=false.
  - The overview price cards were still hardwired to Binance recent trades/stats; the chart dropdown default was Binance even though Coinbase route was known to work.
- Changes made on feature branch:
  1. app/web/app.js — changed BTC and ETH overview price cards to request Coinbase BTC-USD and ETH-USD recent trades with a 30-second event freshness threshold. Each card now shows provider-native product ID, LIVE-VERIFIED / STALE / NOT LIVE-VERIFIED / UNAVAILABLE state, exchange event timestamp, service receipt timestamp, and event age. Failed requests clear the prior displayed price instead of leaving an old value on screen. Existing in-flight guard prevents overlapping price refreshes.
     - Commit: 911820986cda16937fa2f5a1c3ef9bd81fbe5014.
  2. app/web/index.html — overview card labels explicitly state USD / Coinbase, and chart venue defaults to Coinbase while Binance remains selectable as a separate provider.
     - Commit: 1a2cb9832a0b62e9b44e5c7da7e251c600f75009.
  3. Added tests/frontend_market_data.test.cjs — checks Coinbase native endpoint routing, verified/stale/unavailable price rendering, in-flight overlap protection, optional refresh-button guard, startup loader wiring, and Coinbase chart default.
     - Commit: 75f0dd0da2f6c4549c805b62cb3f9741efc204b5.
  4. Updated .github/workflows/frontend-regression.yml to run the new market-data regression tests.
     - Commit: 42446b1205ea040065df3db0c790d6b61717596a.
  5. Updated .github/workflows/tests.yml to run frontend market-data regression tests alongside backend pytest suite.
     - Commit: 8b5c9378ca6ff5c7e23aa84b45bcdfd07913c1cd.
- Verification status:
  - Source review confirms the app routes BTC/ETH cards through Coinbase event-time verified trade endpoints and the chart default is Coinbase BTC-USD (the UI explains the USD quote rather than implying BTC-USDT).
  - The new GitHub Actions frontend regression run for commit 8b5c9378ca6ff5c7e23aa84b45bcdfd07913c1cd was observed queued (run ID 51597854069); its job was still queued at the time of the check. No pass/fail result is claimed yet.
  - The assistant's direct web opener could not access the Render API endpoints in this session. No production browser screenshot, live payload, event-time pair of successive requests, or live deployment has been verified by this iteration.
  - No production deployment, merge, Render configuration change, environment-variable change, secret change, or paid resource occurred.
- Current conclusion: this iteration addresses the confirmed frontend provider-selection gap on the feature branch. It does not yet prove the branch builds, the two Coinbase product routes both return current data from Render, the chart renders in a browser, or the production site is repaired. CoinGecko/global catalogue and Binance-specific research remain separate degraded areas; they must not block BTC/ETH + Coinbase chart verification.
- Next loop:
  1. Wait for and inspect the Actions run on the exact current branch head; fix any failing tests and repeat.
  2. Inspect CI workflow trigger behavior for the stacked PR; ensure backend tests run on this PR head (not only frontend workflow).
  3. If needed, add a small backend API contract test asserting Coinbase product ID, event-time freshness fields, and explicit candle timestamp semantics.
  4. Obtain live payloads for BTC-USD and ETH-USD recent trades and BTC-USD 1h candles from the Render service, record status/latency/source timestamps/received_at, and repeat the trade request after at least 30 seconds to verify event timestamp progression.
  5. A production browser verification requires a deployment of this branch or a reviewed merge; Render auto-deploy is OFF. Stop and request the owner's separate explicit production-deploy approval before triggering any deploy. Only after approval, verify the live page, capture the unmodified screenshot, add it under docs/evidence/, and update this record and handoff.
- Mission status: IN PROGRESS. Acceptance criteria not met; no final screenshot exists.


### 2026-12-24 — Recovery iteration 1, CI feedback and documentation correction
- CI initially exposed two outdated assertions in tests/test_app_features.py after the intentional provider switch:
  - The old dashboard test required Promise.allSettled and Binance stats fallback, which no longer describes the new Coinbase event-time verified recent-trade flow.
  - The old chart selector test required Binance to be selected by default.
- Corrected those tests to assert Coinbase BTC-USD / ETH-USD recent-trade routes, 30-second freshness metadata, explicit LIVE-VERIFIED / STALE / UNAVAILABLE states, clearing the prior price on failure, and Coinbase as the default chart venue.
  - Test update commit: 96021740b7cb1e383ab9e638284d29423a78f299.
- Added a static frontend DOM reference regression check: every literal ID used through the getElementById helper must exist in index.html except the intentionally optional refresh ID, which must remain null-guarded.
  - Test file commit: eb67621972601549a4bd8f4646d0dbab52df3c98 (the final combined test changes are included in head 96021740b7cb1e383ab9e638284d29423a78f299).
- Expanded the frontend regression workflow to install project test dependencies and run backend pytest plus Node frontend tests. The standard test workflow now also runs frontend regressions. Workflow branch filters were adjusted so the feature branch receives push CI.
  - Workflow commits: 95889156ea0d1549bd3a03952f07920fa0cdc159 and 070022d22b6d433b2d9854e3112305339ce41c9b; combined backend workflow update: 831e5f6d5da6f96692b862cb9bb4cdaf70dce958.
- Exact code/test head CI result:
  - GitHub Actions backend job run 51598213114: pytest 165 passed, 1 warning; frontend market-data Node tests 7 passed, 0 failed; JavaScript syntax check passed.
  - GitHub Actions frontend job run 51598213102: backend regression suite, JS syntax, and Node frontend regression tests all passed.
  - A separate earlier run on the pre-correction commit failed 2 old backend assertions (165 tests otherwise not yet reached); those exact expectations were updated and the later exact-code-head runs passed. No application runtime failure was identified by those assertions; they were outdated test expectations for the new provider default/routing.
- Documentation updated to reflect the actual dashboard data source split:
  - docs/FRONTEND_AND_ANALYSIS.md now documents Coinbase as default chart provider and Coinbase BTC/ETH recent trades for overview prices, with event-time freshness states; analysis remains Binance Spot.
  - docs/ARCHITECTURE.md and docs/DATA_CONTRACT.md now describe the dashboard's Coinbase data path and the distinction between event timestamps and candle bucket times.
  - Commits: 5390f2d8af15d7a8917444abcb2a1a425e28c1eb, e9694b5201026bd375b610a758d666d037365f4d, e9746d47d890a02f938f8209b05ae73d1c7bffa1.
- Current feature-branch source changes are committed; latest docs head at this point is e9746d47d890a02f938f8209b05ae73d1c7bffa1. CI for the final documentation head must still be rechecked.
- Still unverified: no current Render response bodies captured in this session; no direct production browser console/network trace; no browser screenshot; no two successive production trade timestamps captured to prove progression; no production deploy. The assistant's web opener cannot access the private Render API host in this environment.
- Render auto-deploy is OFF and production currently tracks main. Do not trigger a deploy or merge PRs without explicit owner approval.
- Mission status remains IN PROGRESS. Code tests passing is not acceptance completion. Next: confirm CI on latest docs head; obtain live Coinbase BTC-USD and ETH-USD trade responses and BTC-USD 1h candles from Render; repeat trade request after at least 30 seconds and verify exchange event timestamp advancement; obtain explicit deployment authorization before any production deployment; then inspect the production browser, verify rendered values and automatic updates, and only then save an unmodified screenshot under docs/evidence/.


### 2026-12-24 — Recovery iteration 2: browser timeout, freshness aging, chart provenance and live-log audit
- Re-read `CLAUDE.md`, README, project record, architecture, data contract and frontend documentation before editing. No root `AGENTS.md` exists on this branch.
- Confirmed current Render service metadata read-only: Free plan, Singapore region, one instance, branch `main`, auto-deploy OFF, production URL unchanged. Latest live deployment remains commit `6f2d2b91ae054a43128f37521ead7be8e4eb2aff`. No Render settings, environment variables, deployment or production changes were made.
- Render application access logs for 2026-12-24 13:30–14:00 UTC show provider-specific behaviour (these are route status lines only; response bodies and upstream status codes are not in the logs):
  - Binance `GET /api/v1/candles/BTCUSDT` returned HTTP 503 in observed requests at 13:35:55 and 13:37:18 UTC.
  - Binance `GET /api/v1/last-trade/binance/BTCUSDT` returned HTTP 503 at 13:35:55 UTC; ETHUSDT returned HTTP 503 at 13:37:18 UTC.
  - Coinbase `GET /api/v1/candles/coinbase/BTC-USD` returned HTTP 200 at 13:36:33 and 13:37:44 UTC.
  - Coinbase `GET /api/v1/last-trade/coinbase/BTC-USD` returned HTTP 200 at 13:36:33 and 13:44:04 UTC. The logs do not expose source timestamps or response bodies; this does NOT prove event-time freshness or timestamp advancement. No ETH-USD Coinbase route request was found in the inspected log window.
  - Bybit BTC/ETH snapshots and Kraken XBTUSD/ETHUSD snapshots returned HTTP 200 in observed requests. CoinGecko `/api/v1/coins` returned HTTP 503 in observed requests.
  - The Render app log search for `/static/app.js` showed the production asset was requested, but production browser JS errors and response bodies are not recorded in these logs.
- Changes committed on `feat/primary-analysis-signal-strip`:
  1. `app/web/app.js` — shared API fetch helper now aborts after 15 seconds and reports a timeout. Superseded chart requests are aborted; request IDs still prevent stale responses from rendering. Chart responses are rejected if venue, native symbol, timeframe, OHLCV values, timestamp order, or `received_at` do not match the expected contract. Coinbase trade event age is recalculated every second from the exchange `source_timestamp`; the price card switches to STALE when the event-time threshold expires, and a failed fetch clears the prior price. Returning to a visible tab triggers an immediate refresh. Implementation commits: `baf150f73928aa5f3e391c4d6cf9ed167a274eea` and `352f58d3e2c797736d935ae8f077042446c35c4e`.
  2. `tests/frontend_market_data.test.cjs` — added request timeout/caller cancellation checks, continuously aging event-time freshness check, chart request/provenance checks, and an executable full-dashboard startup smoke test with the optional `#refresh` element absent. Test changes are included in code/test head `ee028036cecf5b55f2dc47b2bbd1532cacc3dafa`.
  3. `tests/test_app_features.py` — added Coinbase provider-failure tests for upstream 429, 451 and 503 plus timeout/degraded response behaviour. Tests are included in code/test head `ee028036cecf5b55f2dc47b2bbd1532cacc3dafa`.
  4. `.github/workflows/tests.yml` and `.github/workflows/frontend-regression.yml` — narrowed push triggers to `main`, `fix/missing-market-values-display`, and `feat/primary-analysis-signal-strip`; removed duplicate Python/backend suite execution from the frontend-only workflow. This reduces duplicated CI minutes while preserving backend + frontend coverage on the working branch. Workflow commits: `bf531c71ceb98bc75e31ccdc32fee679efc29d27` and `22f25fb3b9fd091c95a7a89fc73615f94bf8439c`.
  5. `docs/FRONTEND_AND_ANALYSIS.md` — documented timeout, cancellation, chart validation, continuous event-age display, and tab-resume refresh. Documentation commit: `42953f4076473da88b7a5cb7e05566301f821330`.
- CI attempt log:
  - First attempt on head `5c34ae62472d6db86fabf4b45506499aec6ca328` failed: pytest import missing in the new parametrized test; frontend stale-trade fixture used a recent event timestamp while expecting STALE. The failure was recorded and corrected, not hidden.
  - Corrected Python test import and stale event fixture; latest code/test head `ee028036cecf5b55f2dc47b2bbd1532cacc3dafa` passed GitHub Actions: backend `169 passed, 1 warning` and frontend `12 passed, 0 failed`; JavaScript syntax check passed. Workflow run IDs: backend `51599564351`, frontend `51599564239`. The warning is the existing test/dependency warning; no test failed.
  - These checks apply to the code/test head before the subsequent documentation-only commit. Re-check CI on the latest documentation/record/handoff head before declaring the branch fully green.
- PR state at this checkpoint: PR #2 remains open, 45 files, head `314df62a8b741d4290afb830c9b29d51ca161314`; PR #4 remains open, 14 files, head `ee028036cecf5b55f2dc47b2bbd1532cacc3dafa`, based on `fix/missing-market-values-display` (PR #2). PR #4 is mergeable/clean and its latest code/test checks passed. No PR was merged.
- Production is still NOT RECOVERED: Render serves `main` at the old deployed commit, and `#refresh` startup failure remains on production main. Production UI browser rendering, pageerror count, visible chart, BTC/ETH displayed prices, ETH Coinbase response, two consecutive advancing exchange event timestamps, and screenshot are NOT VERIFIED. Coinbase route HTTP 200 alone is not freshness proof.
- Root cause status: the missing `#refresh` listener is the confirmed production frontend startup blocker. The feature branch already guards it. Provider-specific production degradation remains: Binance routes return 503 and CoinGecko catalogue returns 503 in logs; exact upstream status/body and causes remain UNKNOWN. Coinbase BTC-USD trade/candle routes returned 200, making Coinbase the best verified candidate source for the dashboard's primary price/chart path, but payload freshness and browser rendering still require direct verification.
- No merge, deployment, Render configuration change, secret change, paid resource, or production mutation occurred. Render auto-deploy is OFF; separate explicit deployment approval is still required.
- Next loop: recheck CI on the newest documentation head; inspect the final diff and current PR metadata; obtain response bodies and event timestamps for Coinbase BTC-USD and ETH-USD trades and BTC-USD 1h candles from an authorized live HTTP/browser environment; repeat trade requests after >=30 seconds and compare `source_timestamp`; if any data is stale/unavailable, continue remediation. Production browser acceptance and screenshot remain blocked until the owner explicitly authorizes a production deployment.
- Mission status: IN PROGRESS. Acceptance criteria are not met; no final screenshot exists.

### 2026-12-24 — correction after independent PR #5 merge
- A separate isolated hotfix PR #5 was merged to `main` while this recovery work was continuing. This changes the source-control state and supersedes the earlier wording above that said the current `main` source still contained the missing-`#refresh` crash.
- PR #5: https://github.com/subediujwal/crypto-live-data-network/pull/5; title `Fix production dashboard market data with Coinbase`; merged via squash as `8932b84bdecae1b4fdaf5479202d2dd7f0d5e018`. Its 9-file change guards the optional `#refresh` listener, switches BTC/ETH overview prices to Coinbase recent trades, defaults the chart to Coinbase, and adds basic 30-second polling. PR #5 reports its own CI passed on its PR head.
- Current `main` branch head is `dce34639e8ef829f705a458d555eb18e979b2112`. Direct source inspection confirms `app/web/app.js` now guards the optional `#refresh` button and calls Coinbase recent-trade routes; `app/web/index.html` still intentionally has no `id="refresh"`. Main therefore contains the merged hotfix.
- Production has NOT received that hotfix: Render service remains on deployed commit `6f2d2b91ae054a43128f37521ead7be8e4eb2aff`, older than PR #5 merge. Render service branch is `main`, Free plan, Singapore, auto-deploy OFF. The deployed production asset still has the old unguarded `#refresh` listener. The production startup crash therefore remains until a separately approved manual deployment.
- PR #2 is now open but `mergeable=false`, `mergeable_state=dirty`; it has 45 changed files and its head `314df62a8b741d4290afb830c9b29d51ca161314` is three commits behind current main. Do not merge it in this state. PR #4 remains open, 14 changed files, based on PR #2's branch, and currently reports `mergeable=true`, `mergeable_state=clean`; it must not be treated as a clean direct-to-main release because its base is still the conflicted PR #2 branch.
- The working feature branch is heavily diverged from current main in commit history (GitHub compare reports 386 commits ahead and 3 behind). Do not blindly merge, retarget, force-push, or rebase it. Preserve the branch and resolve release sequencing deliberately after reviewing the new main hotfix and PR #2 conflict.
- Latest feature-branch documentation/handoff head before this correction was `f517543c2161eab4b7c98f667c4564d822c4f761`. GitHub Actions completed successfully on that exact head: backend 169 passed / 1 warning; frontend 12 passed / 0 failed; JS syntax passed. Runs `51599795448` and `51599795255`.
- Current production remains NOT VERIFIED: no production browser run, no Coinbase BTC/ETH response bodies or event timestamps, no two-cycle event timestamp progression, and no screenshot. The Render access-log statuses recorded in the prior iteration remain route-level status evidence only.
- Next: preserve all branches; do not merge PR #2/#4 or deploy. Reconcile the already-merged PR #5 with the feature branch's additional safeguards and PR #2 conflict. Obtain explicit deployment approval before deploying current main. After deployment, verify production startup, Coinbase BTC/ETH trades and BTC-USD candles, event-age status, two successive `source_timestamp` values at least 30 seconds apart, chart refresh, visible error states, and a genuine screenshot. Continue if any acceptance criterion fails.
- Mission remains IN PROGRESS.

### 2026-12-24 — recovery iteration 3: finality contract and CI cost reduction
- Added a final chart contract guard in `app/web/app.js`: every candle must include an explicit boolean `is_closed` field before it can be rendered. This prevents a malformed/incomplete provider response from being silently labelled as a closed candle. Commit `fc7637e57bbeb1545c2ce68f149e45228b6d3453`.
- Added a frontend regression assertion for required candle finality metadata. Test commit `012543f097f4426e009405e339e8e42bf0a65c83`.
- Reduced duplicate GitHub Actions usage: branch push triggers now run only on `main`; feature branches are tested by their pull-request synchronize event. Backend test workflow still runs pytest + frontend Node tests; frontend-only workflow runs JS syntax + Node tests. Workflow commits `dad7c3c2d32f57a03fd08634b8ad2679b251f1af` and `69024b5f1bb4a8cffe33ede7eee0c0d9b4bd457f`.
- Latest feature branch/PR #4 head `69024b5f1bb4a8cffe33ede7eee0c0d9b4bd457f` passed the single PR-triggered CI pair: backend pytest `169 passed, 1 warning`; frontend Node `12 passed, 0 failed`; JavaScript syntax passed. Runs: `51600366196` (Tests) and `51600366156` (Frontend regression tests).
- Rechecked the exact production deployment commit, not just current `main`: deployed commit `6f2d2b91ae054a43128f37521ead7be8e4eb2aff` still contains `$("refresh").addEventListener(...)` while the deployed HTML lacks `id="refresh"`. This confirms the production startup crash remains in the currently running deployment.
- Rechecked source-control state after PR #5 merge: current main head `dce34639e8ef829f705a458d555eb18e979b2112` contains the guarded Coinbase hotfix; Render has not deployed it. PR #2 remains dirty/unmergeable after main advanced; PR #4 remains clean only relative to PR #2 as its base. No merges/rebases/force-pushes performed.
- No production deploy, screenshot, live response body, event timestamp progression, or rendered browser evidence was produced. No Render settings/secrets or paid resources were changed.
- Mission status remains IN PROGRESS. Next gate is owner authorization for a manual Render deployment of the already-merged main hotfix (or an explicit decision to wait). After deployment, test live Coinbase BTC/ETH trade JSON and BTC-USD 1h candle JSON, compare two `source_timestamp` values at least 30 seconds apart, verify browser display and auto-refresh, and capture an unmodified screenshot only after every acceptance criterion passes.