# Top 10,000 Refresh and Snapshot Read-Safety Audit

**Audit date:** 2026-12-25  
**Repository:** `subediujwal/crypto-live-data-network`  
**Merged PR:** [#54 — Make Top 10,000 status and snapshot reads side-effect free](https://github.com/subediujwal/crypto-live-data-network/pull/54)  
**Merge commit:** `7214a3b8794b4da4767aa32d3efd592faa8c01b2`  
**Status:** Merged and CI-verified. Not deployed to production.

## 1. Executive result

The Top 10,000 refresh/status flow has been separated into read-only inspection, cache-only snapshot retrieval, and explicit refresh initiation.

The two expensive GET behaviours found in the audit have been removed:

1. The status GET no longer starts a 100-page CoinLore background collection.
2. The direct snapshot GET no longer performs a synchronous 100-page provider fetch when the cache is cold or expired.

The website now checks status and explicitly sends the refresh POST when the user opens the Top 10,000 workspace and the state is idle. The retry button uses the same POST helper. Status/progress polling remains GET-only.

## 2. Issue, root cause and impact

### Issue A — status GET started provider work

Before the fix, `GET /api/v1/coins/top-market-cap-10000/status` called `start_background_refresh()` whenever a complete cached snapshot was unavailable.

**Root cause:** the route mixed observation (reading refresh state) with a side effect (starting a provider collection).

**Impact:** browser polling, visibility checks, monitoring clients or other status consumers could unintentionally initiate approximately 100 sequential CoinLore page requests. Repeated status reads could therefore cause upstream work that the caller did not intend.

### Issue B — snapshot GET could block on a full collection

Before the fix, `GET /api/v1/coins/top-market-cap-10000` called `get_top_market_cap()`. On a cold or expired cache, that method could synchronously fetch all 100 pages while holding the adapter's full-fetch lock.

**Root cause:** the public snapshot GET used a fetch-or-cache method instead of a cache-only read contract.

**Impact:** a GET request could remain open while the provider collection ran, and a status/snapshot read could wait behind the long-held fetch lock.

### Related race in the status ready path

The old status route first checked refresh state, then called the synchronous snapshot getter. If the cache expired between those operations, the supposedly lightweight status request could fall through to the full 100-page fetch.

## 3. Changes merged

### Adapter foundation

- Added `get_cached_top_market_cap()`.
- It returns only a complete, unexpired cache entry.
- It reports `cache_status` and `cache_age_seconds`.
- It reads the last published cache tuple without acquiring the lock held by the synchronous full fetch.
- It does not call the provider, start a refresh, or wait for the full-fetch lock.

### API contracts

- `GET /api/v1/coins/top-market-cap-10000/status` calls `refresh_status()` only.
- If state is ready, it attaches a fresh cached snapshot using the cache-only accessor.
- If the cache expires between the status and snapshot reads, it re-reads status rather than calling the synchronous getter.
- `GET /api/v1/coins/top-market-cap-10000` returns a fresh cached snapshot only.
- If no complete fresh snapshot exists, the direct GET returns HTTP 202 with `status: not_ready`, current refresh state, and instructions to use the explicit refresh flow. While a refresh is already running, it supplies a short `Retry-After` hint.
- `POST /api/v1/coins/top-market-cap-10000/refresh` remains the explicit start/retry action and preserves the existing failed-refresh cooldown and HTTP 429 metadata.

### Frontend

- The directory first reads the status endpoint.
- When the status is idle, the directory flow explicitly calls the POST refresh endpoint.
- The retry button reuses the same refresh helper.
- Status/progress polling and visibility-change checks remain GET-only.
- Partial progress rendering, the failed-refresh retry wait, and ready-cache behaviour are preserved.

## 4. Regression coverage

The merged PR updated these test files:

- `tests/test_coinlore_adapter.py`
  - Cache-only accessor returns fresh data.
  - Expired or missing cache returns no snapshot.
  - Cache-only read does not wait on the long-held full-fetch lock.
- `tests/test_app_features.py`
  - Direct snapshot GET returns a cached result without invoking the synchronous getter.
  - Direct snapshot GET returns HTTP 202 when no complete cache exists and does not start or fetch.
  - Status GET is read-only.
  - Ready status returns the cached snapshot without invoking the synchronous getter.
- `tests/frontend_market_data.test.cjs`
  - Frontend reads status first.
  - Idle status explicitly starts refresh through the POST helper.
  - The existing retry path remains covered.

## 5. Verification evidence

Both CI runs completed successfully, including every configured job step.

| Verification | Exact run | Result |
|---|---:|---|
| PR #54 exact-head CI | `51674948094` | Passed |
| Merged-main CI | `51675054999` | Passed |
| Backend pytest | Both runs | 200 passed, 1 warning |
| Frontend JavaScript syntax | Both runs | Passed |
| Frontend market-data tests | Both runs | 21 passed, 0 failed |

The backend warning is a Starlette/httpx TestClient deprecation warning. It did not fail the test run. The runner also emitted non-blocking Node/punycode deprecation notices.

## 6. Final diff scope

PR #54 changed exactly these 10 files:

- `app/exchanges/coinlore.py`
- `app/main.py`
- `app/web/app.js`
- `tests/test_coinlore_adapter.py`
- `tests/test_app_features.py`
- `tests/frontend_market_data.test.cjs`
- `docs/PROJECT_STEP_RECORD.md`
- `docs/NEXT_AI_AGENT_HANDOFF.md`
- `docs/ROADMAP.md`
- `docs/research/API_REQUEST_BUDGET_REVIEW.md`

The implementation preserves the existing bounded single-flight candle caches, the forced hourly research cooldown, the failed Top 10,000 retry cooldown, and partial refresh reporting. No duplicate cache framework or per-client rate limiter was added.

A separate duplicate implementation attempt, PR #55, was closed without merging after PR #54 had already merged the same scope. This avoided duplicate code and conflicting histories.

## 7. Remaining risks and next work

1. **Process-local cache:** the Top 10,000 cache is not durable. Render Free sleep/restart can clear it, so the first subsequent request may receive HTTP 202 until the owner explicitly starts a new refresh.
2. **HTTP 202 client contract:** direct snapshot API consumers must handle `202 not_ready` and follow the status/POST flow. They must not assume every GET immediately returns 10,000 rows.
3. **Global request budget:** a shared application-level request budget and lightweight upstream metrics are still open work.
4. **Per-client limits:** remain deferred until the trusted Render proxy chain and client-IP extraction are verified. Do not trust arbitrary `X-Forwarded-For` values.
5. **Provider and access-model release gate:** the hosted service's public/private choice and CoinPaprika licensing fit remain unresolved.
6. **Production verification:** the change is in GitHub `main`, not in the verified production deployment. Render auto-deploy remains disabled and explicit deployment approval is required.

## 8. Deployment and safety

- No production deployment was performed.
- No Render service settings, environment variables, secrets, IP allowlists, schedules, or paid resources were changed.
- No exchange credentials, account endpoints, trading orders, wallets, or automated trading capability were introduced.
- The change is read-only market-data infrastructure and refresh orchestration only.

## 9. Audit conclusion

**PASS — implementation merged and CI verified.**

The root cause was fixed at the API/adapter boundary, the frontend now initiates provider work through the explicit refresh action, and regression tests protect the read-only/cache-only contracts. The remaining request-budget and release-gate items are recorded above and in the project handoff.


## Frontend product decision — 2026-12-25

The website now uses Global Coin Search as its primary coin-discovery path. GET /api/v1/coins searches the global CoinLore catalogue independently of the 10,000-asset market-cap snapshot and returns up to 20 provider-ranked matches; each result opens a /asset/{coin_id} research profile. The Top 10,000 directory and its Top Gainers/Top Losers pages were therefore removed from the frontend to avoid duplicating coin discovery and to reduce the need to request/cache a 100-page ranking. The backend Top 10,000 endpoints and cache remain intact for optional future jobs.

The freed website workspace is replaced by a five-timeframe analyst interface using the existing analyst API. It displays conditional BUY/bullish and SELL/bearish scenarios only when the API returns an eligible report, including entry range, trigger, invalidation, targets, risk/reward, evidence score, timeframe coverage, venue observations and data-quality reasons. The endpoint remains private-mode-only. In public mode the interface explicitly reports the access gate and withholds scenarios; the access restriction must not be bypassed by embedding credentials into browser code or making the endpoint public without a separate access-model decision.

No production deployment or Render environment change is included in this branch.
