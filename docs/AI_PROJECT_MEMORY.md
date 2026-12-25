# AI Project Memory — Crypto Live Data Network

Last updated: 2026-12-25

## Purpose
The owner confirms this is a non-commercial project whose central purpose is to provide ChatGPT with timely, verifiable, source-attributed cryptocurrency market information for better research and decision support. It is not a trading bot, commercial data feed, or paid redistribution service. Non-commercial intent does not automatically grant provider redistribution rights.

## Ownership and workflow
ChatGPT is the primary technical owner. Inspect current repository state, instructions, project memory, checklist, and handoff before each task. Reuse existing implementations; do not duplicate completed work. Make focused changes, add regression tests, run relevant checks, independently inspect the diff, and record exact evidence and blockers. GitHub is the primary source of truth. Keep work on feature/documentation branches; do not merge or deploy production without explicit authorization.

## Hard restrictions
- No spending, paid services, subscriptions, upgrades, or recurring costs.
- No production deployment or production merge without explicit approval.
- No exchange API secrets, passwords, tokens or credentials in chat, source, logs, or frontend code.
- No automatic trading, order placement, or exchange account access.
- Never weaken freshness, provenance, source separation, rate-limit or failure handling to make data appear healthy.
- Do not call cached, stale, estimated, fallback, aggregated, or unavailable data verified live.
- Health checks prove process health only, not upstream feed freshness.
- Public provider data display/redistribution requires a separate terms/licensing review; non-commercial purpose is not an automatic licence.

## Current repository
- GitHub: https://github.com/subediujwal/crypto-live-data-network (private).
- Default branch: main.
- Production API: https://crypto-live-data-network-api.onrender.com.
- Production deployment has historically been behind main; recheck actual deployment before any live claims.
- Render auto-deploy has been documented as disabled for the API; verify current configuration read-only before relying on it.
- A separate public React/Vite website repository exists: subediujwal/New-research. Do not confuse it with the API repository's packaged FastAPI dashboard.

## Current verified state at 2026-12-25 continuation
- GitHub repository access is working through the connected GitHub integration.
- Global Coin Search already exists inside section#markets in the API repository, with text and numeric provider-ID search, pagination, loading/empty/error states, and separate-tab coin profiles. Do not duplicate it; ambiguous ticker identity regression remains open.
- Main Technical Analysis route still calls Binance get_klines() without explicit Binance server time in _get_binance_analysis_payload(). The API response lacks latest completed-candle close/finality metadata and the frontend does not show complete source/cache/freshness details.
- Candidate branch fix/technical-analysis-hourly-ui contains server-time completion checks, completion metadata, hourly UI provenance/cache wording, and tests/test_technical_analysis_finality.py. It is 17 commits ahead and 8 behind main; review/reconcile before use. It is not verified or merge-ready.
- PR #88 remains open/draft. Latest documented code head 91e08d081a9ba730de340be1b5a63d6d76bd5d07; exact-head Actions run 51710218500 failed before steps (zero steps/no logs). Full test suite and real FastAPI BUY/SELL/HOLD integration remain unverified. Do not merge or deploy.
- The expected memory file was absent on main at audit time; this file is created on a continuation documentation branch.

## Next actions
1. Review PR #88 exact diff; resolve runner/CI availability without paid changes; run complete backend/FastAPI/frontend/compile checks on exact head.
2. Review fix/technical-analysis-hourly-ui against current main; reconcile changes, inspect tests and run exact-head checks before proposing merge.
3. Complete Technical Analysis UI/API finality, continuity, timestamp and error-state verification.
4. Repair Hourly Analysis truthfulness, hourly boundaries, cache/persistence and failure states.
5. Continue the remaining website checklist and separate New-research tasks in order.
6. Resolve provider licensing and access model before public release.
7. Verify live provider freshness and browser rendering separately from repository tests. Deployment requires explicit owner approval.

## Evidence discipline
Use VERIFIED / NOT VERIFIED / BLOCKED / DEGRADED / NOT STARTED accurately. Record exact branch, commit, workflow run, commands, output, provider source and timestamps. Never claim tests, live checks, deployment, or repository commits that did not occur.
