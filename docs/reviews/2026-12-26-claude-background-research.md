# Hourly research background execution and PR review, 2026-12-26 (Claude)

## IMPLEMENTED on this branch
`app/main.py::get_hourly_research_report` held one lock across five sequential market
fetches inside a sync request handler (High, from code reading; not load tested).
Generation now runs single-flight on a background thread (`app/background_job.py`),
and the endpoint and health check are async. Expired reports under 2 h old are
returned as `stale` with live-trade flags withdrawn. With no usable report the
request waits up to 25 s, then returns 503 with `Retry-After: 15`.

## Limitations
- State is process-local and lost on restart. Multiple processes would each generate.
- A run older than 10 minutes is abandoned on the next request and replaced; its late
  result is discarded. At most 2 abandoned threads are kept. A hang that holds a shared
  lock (for example a `TTLCache` per-key load) can also hang the replacement, so
  provider timeouts remain the first defence.
- A run where every market fails still replaces an older good report (unchanged behaviour).
- Overlaps PRs #117, #118 and #121, which edit the same function. Pick one before merging.

## Review findings (not changed here)
1. PR #147, `request_budget.py` (High): the budget is global. Reproduced: after 120
   `GET /api/v1/candles/BTCUSDT` budget consumptions, the next
   `last-trade/coinbase` consumption is rejected. One caller can block everyone,
   including homepage prices. #147 alone does not fix this. Proposed: per-client
   limits under the global cap, once Render's forwarded-address header behaviour is
   verified. Regression test: client B still succeeds after client A is exhausted.
2. PR #146 and #149 (High for integration): `git merge-tree` reports a content
   conflict in `app/web/coin-detail.js`.
3. PR #149, `resolveVerifiedSignalPair` (Medium, NOT VERIFIED live): it rejects a
   search that returns 20 rows, the provider cap. Common tickers such as ETH may
   always hit it and show no signal. Check with real search results; matching by a
   verified fixed CoinLore ID would avoid the search.
4. PR #145 review comment about `signal_eligible`: `git grep` finds no such check in
   the #145 or #149 `app/` code.

Reproduction for finding 1:

    from app.request_budget import GlobalRequestBudgetMiddleware as M
    m = M(None)
    r = m._rule_for("/api/v1/candles/BTCUSDT", "GET")
    sum(m._consume(r)[0] for _ in range(120))   # 120
    m._consume(m._rule_for("/api/v1/last-trade/coinbase/BTC-USD", "GET"))[0]   # False
