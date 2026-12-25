# All-market signal scanner — implementation plan

**Status:** API and responsive scanner UI implemented on the feature branch; not production released and not fully verified.

## Initial market universe

The first supported universe is every Binance Spot market that is:
- actively trading (`status=TRADING`);
- permitted for Spot trading;
- quoted in USDT.

The universe is discovered from Binance at runtime. The exact venue symbol is preserved. Inactive, non-USDT and Spot-restricted markets are excluded. Leveraged-token suffix exclusions (UP/DOWN/BULL/BEAR) remain a naming heuristic and require provider metadata review.

## Implemented API layers

1. `GET /api/v1/scanner/binance-spot/universe` — dynamic point-in-time eligible universe and exclusion reasons.
2. `GET /api/v1/scanner/binance-spot/screen` — obtains one Binance venue-wide `/api/v3/ticker/24hr` snapshot, joins it to every eligible universe symbol, reports missing ticker rows, and ranks matched pairs by rolling 24-hour quote volume.
3. `GET /api/v1/scanner/binance-spot/research-batch?offset=N&batch_size=2&screen_generated_at=<generated_at>` — runs existing strict three-timeframe signal research over a bounded slice of the ranked screen. Batch size is capped at three. The exact `screen_generated_at` token is required (missing token -> HTTP 422; stale token -> HTTP 409). The response includes a caller-managed `next_offset` cursor, per-symbol report or unavailable reason, and batch coverage.

The ticker adapter validates rows, skips malformed/duplicate symbols, preserves source URL and receipt time, and explicitly marks rolling ticker statistics as `live_verified=false`. The 24-hour screen is activity ranking, not a directional signal.

## Remaining implementation and release work

- The feature branch now includes a responsive scanner workspace with ranked market rows, ticker gaps, distinct complete/incomplete/unavailable/pending coverage cards, per-symbol evidence reasons, and user-triggered research batches. Pair selection first resolves the base asset to an exact numeric CoinLore ID and opens its detailed `/asset/{id}` profile in a separate tab. If the profile is unavailable, it falls back to `/coin/{symbol}` with Binance Spot candles. USD-quoted pair charts continue to use Coinbase.
- The UI aggregates outcomes across batches and restores cursor/results from sessionStorage only when the exact same screen snapshot is returned. This is browser-tab session persistence, not cross-tab or durable server storage. Users can request one batch manually or start a paced full-universe browser loop: one batch (two pairs in the current UI) every 15 seconds, roughly four requests/minute, below the six/minute shared API budget. The tab must remain open; the loop stops on errors, cursor anomalies or user pause. It is not a server-side background worker.
- Shared process-local request budgets bound public load: screen endpoint 2 requests/minute and research-batch endpoint 6 requests/minute. Honor Retry-After; no tight-loop retries.
- Add aggregate scan-run status/coverage across multiple batch calls, including durable last-success time if an allowed free-tier mechanism is feasible.
- Review leveraged-token classification against exchange metadata.
- Add more exchanges only with distinct venue-native identities and attribution.
- Execute exact-head CI, full backend/frontend tests, browser checks, and real production-region endpoint checks before release.

## Safety, limits and operational behavior

- Research only: no exchange credentials, account endpoints, orders or automated trading.
- No paid APIs, infrastructure, spending, or plan upgrades.
- Binance requests share the adapter's serialized request gate and cooldown. 403/418/429/451 restrictions must stop requests; never bypass a restriction through another venue.
- The screen snapshot is cached for up to six hours in process memory to keep paged research on one stable ranking; it is not durable across restarts or multiple instances. Each batch submits the screen generated_at value; the API returns HTTP 409 if the snapshot changed, preventing silent cursor drift.
- The detailed research endpoint is request-driven, not a background worker. It processes at most three symbols per request to bound provider load and response duration. The caller must persist and submit the cursor to resume.
- Existing signal eligibility remains strict: completed Binance Spot 1h/4h/1d candles plus a fresh same-symbol Binance trade. Incomplete evidence remains HOLD/unavailable; never fabricate BUY/SELL.
- Do not claim all coins have verified directional signals merely because they were included in the broad screen.
- No production merge/deployment is performed by this implementation branch.

## Required verification before release

- Unit tests for dynamic universe filtering, malformed/duplicate ticker rows, missing ticker coverage, ranking, cursor progression, batch bounds, partial provider failures, rate-limit cooldown and honest coverage.
- Full backend pytest and frontend tests on the exact PR head.
- Browser-smoke test at mobile and desktop widths.
- Verify all public endpoints against the live Render deployment before claiming live market coverage.


## Latest implementation checkpoint — 2026-12-25

- Scanner UI duplicate-definition defect was found and removed. One scanner state/render/load implementation and one navigation entry remain.
- Added per-symbol incomplete HOLD reasons and separate coverage totals for complete, incomplete, unavailable and pending outcomes. Session restore clamps offsets to the current screen size.
- Pair rows open the venue pair chart in a separate tab; USDT pairs use Binance Spot candles. USD pairs retain Coinbase candles.
- Research-batch now requires the screen timestamp. Shared process-local budgets are 2/minute for screen and 6/minute for batches.
- Static JavaScript syntax and an isolated scanner UI logic harness passed. Exact Actions run 51778314992 for code head b59173906ec7a47603d168e23b78c77b341b06c3 failed without steps or logs (steps=null, log 404 BlobNotFound); full test suites remain NOT VERIFIED. Browser checks and live endpoint checks remain pending.
- No merge or production deployment. Render autoDeploy remains disabled.


## 2026-12-25 — Pair-profile routing and fallback correction

- Found a mismatch in scanner row navigation: the handler searched CoinLore using the full Binance pair (for example BTCUSDT), while CoinLore indexes the base asset ticker (BTC). This prevented valid detailed profiles from resolving.
- Corrected lookup to strip the USDT quote and require an exact base-symbol match plus numeric CoinLore ID. On success, open `/asset/{id}` in a new tab. If no exact profile exists or lookup fails, open `/coin/{symbol}` instead so the Binance Spot pair candlestick chart remains available.
- Fixed the numeric-ID regex in the scanner handler; aligned the `/coin/{symbol}` route, chart input, and scanner symbol validation to support up to 30-character Binance symbols.
- Executed the actual scanner frontend regression test callback in an isolated V8 harness: PASS for cursor persistence, reason rendering, exact BTC base-asset profile resolution, and fallback to ETHUSDT pair chart. Scanner structural assertions also passed. app.js and frontend test syntax parsing pass.
- Latest exact-head Actions run `51778812969` targeted `565dd8ab1fb5fe63b32de9b6337ae9abf12f04c9` and failed; job `160073156664` returned steps=null, and log retrieval returned 404 BlobNotFound. No test command output exists; CI remains NOT VERIFIED.


## 2026-12-25 — User-started full-universe research loop

- Added Run full research and Pause controls. A user explicitly starts the browser-side loop; it requests up to three pairs per batch at 15-second intervals (about four batches/minute, below the shared six/minute API budget). Manual next-batch remains available.
- Loop stops on any failed batch, HTTP 409 snapshot mismatch, cursor non-advancement, or user pause. It resumes from the sessionStorage cursor when the user starts it again. No background worker, auto-start on page load or server-side scheduled scan is introduced; the browser tab must remain open.
- Added regression coverage for a two-batch full scan, the 15-second pacing, pause after the current batch, and the existing snapshot/reason/profile/chart behaviors. Actual test callbacks passed in an isolated V8 harness; full Node/Python test suites remain blocked by GitHub Actions runner provisioning and unavailable local clone.


## 2026-12-25 — Full-scan cursor integrity guard

- The browser now validates every batch response before persisting results or advancing the cursor: next_offset must advance within the ranked list, returned report/unavailable symbols must exactly cover the cursor interval without duplicates, report statuses must be complete/incomplete, and a finished cursor must reach the end of the list.
- Invalid/incomplete batch responses leave the cursor and result map unchanged; the full-scan loop stops on the resulting error rather than skipping a coin. Session restore derives completion from the bounded cursor.
- The current UI requests two symbols per batch, at most four batches/minute during a user-started full scan. The API accepts up to three per request and shared global budget remains six requests/minute.
- Added a frontend regression for incomplete batch coverage and no cursor advance. Isolated V8 harness passed the invalid-cursor test and the full-scan two-batch/pause test. Complete project suites remain pending CI runner availability.


## 2026-12-25 — Provider restriction stop behavior

- Research-batch API now surfaces `provider_restricted` and numeric `retry_after_seconds` when a per-symbol HTTP exception reports Binance 403/418/429/451. Per-symbol unavailable entries preserve the original upstream status and Retry-After value.
- The browser stops the user-started full scan on provider restrictions, keeps the current batch cursor (so unavailable symbols can be retried later), stores visible per-symbol outcomes, and instructs the user to wait or wait until source access recovers. No automatic retry or venue bypass.
- Added API regression for 429 + Retry-After and frontend regression for stopping full scan while retaining cursor. Isolated frontend test callbacks pass; complete pytest/Node suite remains blocked by Actions runner failure.


## 2026-12-25 — Stop-on-restriction refinement

- The research-batch loop stops immediately after the first Binance 403/418/429/451 response. It does not make another per-symbol upstream request in that batch.
- Remaining symbols already selected for the current batch are returned as unavailable with reason `not_attempted_after_provider_restriction`, preserving exact response coverage without implying research occurred. The browser retains the batch cursor and pauses the full scan.
- Regression: `test_research_batch_stops_after_first_provider_restriction`.

## 2026-12-25 — Restriction-safe cursor position

- When a batch encounters a Binance restriction, the API cursor now points to the first restricted symbol, not beyond the batch. The API stops requesting additional symbols, reports the remaining slice as not attempted, and returns `finished=false`.
- The browser validates all outcomes in the selected slice while keeping its resumable cursor at the restricted symbol. Previously completed symbols before the restriction remain recorded; the restricted symbol can be retried after the cooldown.

## 2026-12-25 — Cursor bounds and browser-session integrity
- API rejects offsets greater than the current ranked-market count with HTTP 422.
- Browser session restoration requires an integer cursor between zero and the ranked-market count. Invalid/fractional saved cursor state is discarded and the session starts at zero.