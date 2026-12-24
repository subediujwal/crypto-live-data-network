# Shared Global Request-Budget Audit

**Audit date:** 2026-12-25  
**Repository:** `subediujwal/crypto-live-data-network`  
**Merged PR:** [#61 — Add shared global request budgets for expensive API routes](https://github.com/subediujwal/crypto-live-data-network/pull/61)  
**Merge commit:** `a63da10131946aa80dc4ed5e12a7550db1df1429`  
**Status:** Merged and CI-verified. Not deployed to production.

## 1. Executive result

Current `main` now has a process-local sliding-window request-budget middleware for selected expensive GET route families. Budgets are shared across all visitors on one application process, use no client-IP or forwarded-header identity, and return HTTP 429 with `Retry-After` and RateLimit headers when exhausted.

Access control is outermost in the middleware stack. In private mode, unauthenticated requests are rejected before they consume a shared budget.

## 2. Issue, root cause and impact

The preceding request-budget review found that adapter-level caches, locks and cooldowns protected selected data sources but there was no shared application admission ceiling for several expensive research and directory endpoints.

**Root cause:** route-level caches and adapter locks did not bound the aggregate number of incoming expensive requests across all visitors.

**Impact:** repeated cold coin research, Futures research, analysis and directory calls could create unnecessary upstream work or serialize visitors behind shared provider locks. Per-client limiting could not safely be based on arbitrary `X-Forwarded-For` because the trusted Render proxy chain had not been verified.

## 3. Merged implementation

Added `app/request_budget.py` and registered `GlobalRequestBudgetMiddleware` in `app/main.py`.

| Route family | Shared sliding-window limit |
|---|---:|
| Coin research profile | 6 requests / 60 seconds |
| Binance Futures research | 12 / 60 seconds |
| Single-timeframe analysis, multi-timeframe analysis, research summary and assistant market analysis combined | 30 / 60 seconds |
| Coin directory search | 60 / 60 seconds |
| CoinPaprika Top 100 | 12 / 60 seconds |

The analysis endpoints share one named budget because they use overlapping candle/trade resources. Duplicate route rules with the same name share one deque.

When a budget is exhausted, the middleware returns HTTP 429, `Retry-After`, `RateLimit-Limit`, `RateLimit-Remaining`, `RateLimit-Reset`, and a JSON explanation identifying the shared budget.

Health, Top 10,000 status polling, cache-only Top 10,000 snapshot reads, and endpoints with their own refresh cooldowns are excluded.

## 4. Security and ordering

- No client IP or `X-Forwarded-For` value is used.
- `AccessControlMiddleware` is added after the budget middleware so Starlette places access control outermost.
- Private-mode unauthenticated requests are rejected before budget accounting.
- The budgets are coarse shared cost controls, not user-specific quotas, durable provider accounting or Basic-auth brute-force protection.

## 5. Regression coverage and evidence

PR #61 added tests for:

- One shared budget across clients presenting different client addresses.
- Multiple analysis routes sharing one named allowance.
- Sliding-window expiration.
- Private access control rejecting unauthenticated requests before budget consumption.
- Default route coverage and explicit exclusions for health/status/refresh endpoints.

Both exact PR-head and merged-main GitHub Actions runs passed:

| Verification | Run | Result |
|---|---:|---|
| PR-head CI | `51676233055` | Passed |
| Merged-main CI | `51676188223` | Passed |
| Backend pytest | Both runs | 205 passed, 1 warning |
| Frontend JavaScript syntax | Both runs | Passed |
| Frontend market-data tests | Both runs | 22 passed, 0 failed |

The warning is the existing Starlette/httpx TestClient deprecation warning. Node also emitted a non-blocking punycode deprecation notice.

## 6. Final diff scope

PR #61 changed:

- `app/main.py`
- `app/request_budget.py`
- `app/web/app.js`
- `tests/test_request_budget.py`
- `tests/frontend_market_data.test.cjs`
- `docs/ACCESS_CONTROL.md`
- `docs/ARCHITECTURE.md`
- `docs/NEXT_AI_AGENT_HANDOFF.md`
- `docs/PROJECT_STEP_RECORD.md`
- `docs/ROADMAP.md`
- `docs/research/API_REQUEST_BUDGET_REVIEW.md`

A later duplicate implementation PR #59 was closed without merging after the current-main implementation was found. Its separate token-bucket middleware was not merged, avoiding duplicate foundations.

## 7. Remaining risks and follow-up

1. **Process-local:** event queues reset on restart/sleep and are not shared across workers or multiple instances.
2. **Shared capacity:** one visitor can exhaust a route family for everyone.
3. **No durable metrics:** the current middleware does not expose aggregate admitted/rejected counters or a private operational metrics endpoint.
4. **Force-operation access:** forced hourly report regeneration still relies on its existing process-local five-minute cooldown; private-mode-only access has not been added.
5. **Per-client limits:** remain deferred until the trusted Render proxy chain is verified.
6. **Provider quotas:** these budgets do not replace provider-specific quotas or durable accounting.
7. **Production:** Render auto-deploy is disabled and production deployment has not been authorized.

## 8. Deployment and safety

- No Render settings, environment variables, secrets, IP allowlists, paid resources or subscriptions changed.
- No provider credentials, exchange account endpoints, wallet access, order placement or automated trading were introduced.
- The implementation is API admission control only.
- Production deployment remains separate and requires explicit owner approval.

## 9. Audit conclusion

**PASS — merged and CI-verified.**

The application now has bounded shared admission budgets for selected expensive route families, preserves access-control ordering, and returns explicit retry metadata. The remaining operational metrics, force-operation access review, durable quota accounting and per-client identity work are recorded as follow-up rather than being claimed complete.
