# Shared Request-Budget Foundation Audit

**Audit date:** 2026-12-25  
**Repository:** `subediujwal/crypto-live-data-network`  
**Branch:** `feat/shared-request-budget`  
**Pull request:** [#59 — Add shared process-local request budgets and metrics](https://github.com/subediujwal/crypto-live-data-network/pull/59)  
**Audited head:** `bf5d701a45896c1a68806e6dc0fd96bb9b1f6c13`  
**Status:** Exact-head push CI passed; PR merge pending. Not deployed.

## 1. Executive result

Added an application-level admission safeguard for expensive API route groups. Requests that exceed a route group's process-local token budget receive HTTP 429 with a `Retry-After` header. Aggregate counters and remaining token capacity are visible only through a private-mode endpoint protected by the existing HTTP Basic middleware.

The implementation deliberately avoids client-IP keys and forwarded headers. All visitors handled by one application process share the same route-group buckets.

## 2. Baseline and findings

The current-main audit found existing controls but no shared application-level admission budget:

- Per-symbol candle analysis caches use a 15-second TTL and single-flight loading.
- CoinLore uses a one-request-per-second pacing lock, section/search/catalogue caches, Top 10,000 single-flight refresh and provider-aware retry cooldown.
- Top 10,000 status GET is read-only; the snapshot GET is cache-only and returns HTTP 202 when no complete fresh cache exists.
- Hourly research has a process-local cache and a five-minute forced-refresh cooldown.
- Access control supports opt-in private mode, but production remains publicly reachable until the owner chooses and configures a mode.
- Multiple high-cost public route groups still had no application-level admission ceiling.

### Root cause and impact

The route-level caches and adapter locks protected some upstream calls, but they did not provide a common ceiling for expensive API requests. Visitors could repeatedly initiate cold coin research, analysis, research-summary, market and directory requests. Forced hourly regeneration also remained callable in public mode, even though it had an internal cooldown.

Per-client rate limiting was not added because the trusted Render proxy chain and client-IP extraction are not verified. Trusting arbitrary `X-Forwarded-For` values could let clients spoof identity or evade limits.

## 3. Implementation

### Shared token buckets

Added `app/request_budget.py` with thread-safe token buckets and fixed, low-cardinality route labels. Current burst/refill limits:

| Route group | Burst | Full refill window |
|---|---:|---:|
| Coin research | 6 | 60 seconds |
| Cold hourly report generation | 2 | 60 seconds |
| Multi-timeframe analysis | 20 | 60 seconds |
| Research summary | 30 | 60 seconds |
| Binance Futures research | 20 | 60 seconds |
| Single-timeframe analysis | 30 | 60 seconds |
| Direct market/ticker/trade/candle routes | 90 | 60 seconds |
| Coin directory/search | 30 | 60 seconds |
| Top 100 rankings | 12 | 60 seconds |

Cached hourly report reads do not consume a token. The hourly budget is charged only when a cold/expired report is about to be generated.

### Preserve existing stronger controls

- Forced hourly regeneration now requires `APP_ACCESS_MODE=private`; the existing Basic-auth middleware authenticates the request. Its existing five-minute process-global cooldown remains the force-operation limiter.
- Top 10,000 refresh is not double-throttled by the generic middleware. The adapter already enforces single-flight refresh and provider-aware retry cooldown. Excluding it preserves the exact provider `Retry-After` metadata.
- Top 10,000 status GET and cache-only snapshot GET remain outside the budget because they do not initiate provider work.

### Rejection and metrics contracts

- Budget exhaustion returns HTTP 429 with `Retry-After`, a fixed route-group label, shared-process scope and a safe retry instruction.
- `GET /api/v1/operations/request-budget` returns aggregate admitted/rejected counts and token availability only when `APP_ACCESS_MODE=private`. Existing HTTP Basic authentication protects the endpoint.
- Metrics do not retain symbols, query strings, client IPs, forwarded headers or credentials.

## 4. Regression coverage

Added tests for:

- Token exhaustion, refill timing and Retry-After calculation.
- Fixed route-group classification and excluded adapter-managed/read-only routes.
- Shared limits across requests that present different spoofed forwarded-IP values.
- Read-only Top 10,000 status and cache-only GET exclusion.
- Cold-only hourly generation budgeting; cached hourly reads remain available.
- Private-only, authenticated metrics.
- Public-mode denial of forced hourly regeneration.
- Test isolation for process-local global bucket state.
- Existing forced-hourly tests now use authenticated private-mode requests.

## 5. Verification evidence

The first exact-head attempt exposed real regressions and was not accepted:

- Failed run: `51675729743`
- Backend: 8 failed, 198 passed, 1 warning.
- Root causes: cached hourly GETs were being charged, Top 10,000 refresh middleware masked adapter Retry-After, global bucket state leaked across tests, and force tests were not authenticated after the private-mode gate.
- These findings and corrections are also recorded in `docs/PROJECT_STEP_RECORD.md`.

After corrections, exact audited head `bf5d701a45896c1a68806e6dc0fd96bb9b1f6c13` passed:

| Verification | Run | Result |
|---|---:|---|
| GitHub Actions push CI on exact PR head | `51676022665` | Passed |
| Backend pytest | Same run | 207 passed, 1 warning |
| Frontend JavaScript syntax | Same run | Passed |
| Frontend market-data regressions | Same run | 21 passed, 0 failed |

The remaining warning is the existing Starlette/httpx TestClient deprecation warning. Node also emitted a non-blocking punycode deprecation notice.

## 6. Final diff scope

- `app/request_budget.py`
- `app/main.py`
- `tests/test_request_budget.py`
- `tests/test_hourly_research_proxy.py`
- `tests/conftest.py`
- `README.md`
- `docs/ACCESS_CONTROL.md`
- `docs/ROADMAP.md`
- `docs/research/API_REQUEST_BUDGET_REVIEW.md`
- `docs/PROJECT_STEP_RECORD.md`
- `docs/NEXT_AI_AGENT_HANDOFF.md`
- This audit report.

## 7. Limitations and remaining work

1. **Single-process scope:** buckets and counters reset on restart/sleep and are not shared across multiple Render instances.
2. **Shared visitor capacity:** all visitors share each route-group bucket; one busy visitor can temporarily affect others.
3. **Not durable quota accounting:** the budget is an admission safeguard, not a durable provider quota ledger or availability guarantee.
4. **Per-client limits:** deferred until the trusted Render proxy chain is verified.
5. **Operational telemetry:** durable metrics, structured logs, latency and provider failure-class metrics remain open.
6. **Release gates:** website access model and CoinPaprika licensing fit remain unresolved.
7. **Production:** Render auto-deploy remains disabled; no production deployment was performed.

## 8. Safety and deployment

- No Render service settings, environment variables, secrets, IP allowlists, schedules, paid resources or subscriptions changed.
- No provider credentials, exchange account endpoints, wallet access, order placement or automated trading were introduced.
- The implementation is read-only API admission control and aggregate diagnostics only.
- Production deployment remains separate and requires explicit owner approval.

## 9. Audit conclusion

**PASS — exact-head CI verified; PR merge pending.**

The first implementation was rejected after CI exposed regressions. The route policy was corrected to preserve cached reads and provider-specific cooldown responses, test isolation was added, and the corrected exact head passed all configured CI checks. Do not describe this as deployed or merged until the PR merge and any post-merge verification are recorded.
