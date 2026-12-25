# Independent AI Proposal Review — 2026-12-25

## Scope and method

Reviewed the proposal supplied by the project owner against the existing `claude/integrated-feed-reliability` branch in:

- `subediujwal/crypto-live-data-network`
- `subediujwal/New-research`

This was a repository/source review plus official documentation spot-check. No code, secrets, Render settings, deployments, or production branches were changed. No live production HTTP response or end-user browser trace was obtained during this review.

## Executive decision

The proposal contains useful principles, especially explicit freshness metadata and a deterministic API contract. However, its implementation examples must **not** be copied as-is. The repositories already implement a substantial portion of the proposed source-aware API, including latest-trade routes and freshness checks. The proposal also assumes a Custom GPT Actions path that is no longer a valid forward-looking plan as of 2026-12-25: OpenAI's current official documentation says the standard Custom GPT retirement date was 2026-12-11, and custom actions do not transfer during migration. Any replacement must be selected based on the user's actual ChatGPT plan/workspace capabilities.

## Existing work found

### API repository

Branch: `claude/integrated-feed-reliability`

Verified files:
- `app/main.py` — FastAPI service, source-specific exchange adapters, health endpoint, request budgets, access control, and research endpoints.
- `app/exchanges/coinlore_mcp.py` — existing read-only CoinLore MCP Streamable HTTP client.
- `tests/test_coinlore_mcp.py` — tests for structured MCP responses, SSE parsing, cache behaviour, retry-after handling, and invalid IDs.
- `.github/workflows/tests.yml` — CI workflow for backend and frontend tests.
- `.github/workflows/hourly-research.yml` — manually triggered workflow that writes research JSON to the repository; it is not a scheduled ticker collector.
- `README.md` — documents `/api/v1/last-trade/binance/{symbol}`, `/api/v1/last-trade/coinbase/{product_id}`, `/api/v1/research/summary/{symbol}`, multi-timeframe analysis, and explicit timestamp/freshness limitations.

The README explicitly states that the price ticker endpoint is not event-time verified, while recent-trade endpoints use exchange event-time freshness checks. It also states that the implementation does not treat the Binance price ticker or candle timestamps as proof of a latest trade.

### Website repository

Branch: `claude/integrated-feed-reliability`

Verified files:
- `backend/main.py` is a stub whose overview/source endpoints return `UNAVAILABLE`; it is not a working bridge to the separate API.
- `.github/workflows/website-build.yml` tests and builds the frontend and has a deployed-site smoke test on pushes to the `website` branch.
- The existing website/API separation remains an integration gap; this proposal does not itself resolve it.

## Technical corrections to the supplied proposal

1. **Do not use Binance `/api/v3/ticker/24hr` closeTime as a latest-trade event timestamp.** A rolling 24-hour ticker is a statistics response, not a substitute for an individual trade event. Use the existing recent-trade route or a documented trade/aggregate-trade event timestamp for event-time freshness.

2. **Do not use Binance `/api/v3/time` as the event timestamp for a price.** It provides server clock time. It can support clock-skew checks and candle-window validation, but cannot prove when a particular returned price was traded.

3. **Do not add a duplicate `/v1/ticker` implementation until mapping existing endpoints.** First assess whether a stable AI-facing contract can wrap the existing `/api/v1/last-trade/binance/{symbol}` and `/api/v1/research/summary/{symbol}` endpoints while preserving venue, product type, source timestamp, receipt timestamp, age, quality state, and error semantics.

4. **The proposed snapshot workflow is incomplete for Render.** Committing `data/snapshot.json` to GitHub does not automatically make it available to a running or sleeping Render service. The design must specify a concrete read path (for example, immutable published artifact/static URL, object storage with an approved free tier, or an explicit fetch from GitHub at service startup) and account for cold starts, stale cache, repository write permissions, and commit churn. No persistent snapshot architecture was verified as present.

5. **Do not call a price `live_verified=true` merely because it has a server receipt time.** Server receipt proves when this service received a payload, not the age or authenticity of the upstream market event. The freshness contract must distinguish source event time, provider publication/update time, service receipt time, and snapshot age. Unknown event time must remain unverified.

6. **Do not assume the supplied OpenAPI Action setup is a viable current ChatGPT route.** OpenAI's current official documentation says Custom GPTs reached their standard retirement date on 2026-12-11, and custom actions do not transfer through migration. The user's current account/workspace availability must be checked in-product. A custom MCP server may be a possible route only if the user's plan/workspace supports custom integrations; this must not be assumed for the current Free account.

7. **The existing API already contains an MCP client, not necessarily a project-owned MCP server.** `app/exchanges/coinlore_mcp.py` calls CoinLore's MCP endpoint as an upstream data provider. This does not make the project's own API available to ChatGPT as an MCP tool. A separate, owner-controlled MCP server or supported app integration would still need to be designed and tested.

8. **GitHub Actions schedule reliability and free-tier limits require current verification.** The proposed 10-minute cron is not a real-time guarantee. The workflow must expose collection completion time, source event time, failures, and last successful update, and must never silently reuse old data as fresh.

## Recommended next steps (in order)

### P0 — Integration feasibility, no deployment

- Check current ChatGPT account/workspace UI for the supported custom app/MCP connection path and whether it is available to this account.
- Select one existing canonical API contract; avoid introducing a duplicate ticker schema.
- Define a read-only tool contract for latest Binance trade and research summary. Preserve spot/futures identity and quote currency.
- Document authentication and CORS requirements without exposing secrets or changing public/private access.
- Produce a minimal OpenAPI or MCP interface specification only after confirming the target ChatGPT integration route.

### P0 — Freshness contract and tests

- Audit the exact response bodies from existing Binance and Coinbase recent-trade routes.
- Assert source event timestamp is present, service receipt timestamp is captured, age is non-negative, future skew is bounded, and stale/unverified states are deterministic.
- Add tests for missing timestamps, malformed timestamps, future timestamps, stale observations, upstream errors, and symbol/venue mismatches.
- Keep separate states for process health, upstream reachability, event freshness, and data provenance.

### P1 — Shared website/API data path

- Decide whether the website should call the API directly or both should read a shared snapshot.
- If snapshots are selected, specify and test their durable location and retrieval lifecycle. Do not rely on Render's ephemeral filesystem.
- Verify CORS from the actual website origin and test on the owner's iPhone/Safari.
- Do not trigger production deployment without explicit owner authorization.

### P1 — Verification and handoff

- Run CI on the exact feature-branch head, not just a previous commit.
- Probe production endpoints from a permitted external runner and record status, response schema, source event timestamp, and repeated timestamp advancement.
- Update the project handoff with remaining owner-only configuration steps.

## OpenAI documentation spot-check

As checked on 2026-12-25:
- OpenAI Help Center, “Custom GPT retirement and migration FAQ”: https://help.openai.com/en/articles/20001519-custom-gpt-retirement-and-migration-faq
- OpenAI developer documentation, “GPT Actions”: https://developers.openai.com/api/docs/actions/introduction
- OpenAI Help Center, “Configuring actions in GPTs”: https://help.openai.com/en/articles/9442513-configuring-actions-in-gpts

The current documentation states the standard Custom GPT retirement date is December 11, 2026; custom actions do not transfer automatically through migration. Do not plan a new long-lived integration around creating a new Custom GPT Action without checking the account/workspace's current options.

## Binance timestamp references

- Binance Spot WebSocket streams document aggregate-trade messages with event time `E` and trade time `T`: https://github.com/binance/binance-spot-api-docs/blob/master/web-socket-streams.md
- Binance Spot REST API documents recent aggregate trades with trade timestamp `T`: https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md

Use the appropriate event timestamp for the specific feed. Do not substitute a server clock or rolling-statistics close time.

## Verification status

- [x] Inspected API feature-branch source files and README.
- [x] Inspected website feature-branch backend stub and CI workflow.
- [x] Identified existing MCP client and existing latest-trade API routes from repository source/documentation.
- [x] Checked current OpenAI retirement/migration documentation.
- [x] Checked Binance official timestamp semantics.
- [ ] Ran the full test suite on the exact feature-branch head in this review.
- [ ] Verified live production endpoint responses from an external permitted network.
- [ ] Verified ChatGPT custom MCP/app availability in the owner's account.
- [ ] Implemented or deployed any integration changes.

**Conclusion:** The independent proposal is a useful design input, not a tested deliverable. The next correct step is to reuse and harden the existing source-aware latest-trade/research endpoints, then build the ChatGPT-facing adapter that is actually supported by the owner's account. No production changes were made.
