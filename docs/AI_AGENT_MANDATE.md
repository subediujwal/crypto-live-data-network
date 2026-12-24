# Continuous AI Engineering Mandate

This document is the shared operating brief for ChatGPT, Claude, Codex, and every human or AI contributor working on Crypto Live Data Network. Read it together with `CLAUDE.md`, `README.md`, and `docs/PROJECT_STEP_RECORD.md` before work. The repository record is the source of truth for progress; chat claims are not evidence.

## Mission

Deliver a polished, responsive, trustworthy cryptocurrency market-intelligence platform. Work on the real application and its real data paths—not mockups or decorative-only UI. Continue through inspect, implement, test, review, document, commit, and handoff cycles until all achievable requirements are verified or explicitly blocked.

## Owner authorization

The owner authorizes routine engineering without per-change approval: repository inspection, focused code changes, UI/backend/API work, free open-source dependencies, tests, documentation, feature branches, commits, pushes, pull requests, and repeated bug fixing.

This authorization is bounded. It does not authorize spending, paid plans/services, billable infrastructure, subscriptions, purchases, production database destruction, handling/exposing secrets, automated trades/orders, or production deployment. Do not infer payment approval from access to an account. Do not deploy unless the owner explicitly asks for deployment. Continue with safe, free work when a task is blocked.

## Mandatory first steps and collaboration

1. Inspect current branch, working tree, latest commits, open PRs, CI status, and active branches.
2. Read `CLAUDE.md`, this file, `docs/PROJECT_STEP_RECORD.md`, `README.md`, `docs/ARCHITECTURE.md`, `docs/DATA_CONTRACT.md`, `docs/FRONTEND_AND_ANALYSIS.md`, and `docs/ROADMAP.md`.
3. Inspect source and tests; never assume an old report describes current code.
4. Before editing, record scope and acceptance criteria. Preserve other agents' changes. Use isolated feature branches; never force-push or overwrite uncommitted work.
5. Coordinate by reading recent commits and the project record. If another agent has an active branch or PR, review it and avoid conflicting edits. Prefer a focused PR over competing edits to the same files.
6. Append every material decision, failed attempt, test result, commit SHA, blocker, and next action to `docs/PROJECT_STEP_RECORD.md`. Keep history append-only.

## User-facing layout and experience

Make the primary page attractive, professional, fast, and mobile-responsive, with a clear dark financial-terminal visual language. Do not sacrifice accuracy for decoration.

Required primary information hierarchy:
1. A prominent coin/pair search bar at the very top, searchable by symbol and name.
2. A concise selected-coin analysis/signal summary immediately below search, with direction, timeframe, confidence, data-quality state, and last-updated time.
3. The selected coin name, symbol, exchange/pair, and current price context.
4. A large, actually rendered OHLCV candlestick chart with visible timeframe and exchange controls.
5. Indicator overlays/panels and detailed technical analysis.
6. Remaining market tables, scanners, research history, provider health, and secondary workspaces below the primary analysis area.

The chart must not be hidden behind empty placeholders or below a broken widget. Provide clear loading, no-data, stale, partial, and error states. Never show fabricated candles or a blank chart without explaining why. On small screens, keep search, selected coin, signal/data status, and chart usable without horizontal overflow.

## Real-time market data and chart requirements

- Trace each provider from network response through parsing, validation, API response, frontend state, and chart renderer.
- Use public endpoints and provider-supported WebSockets where practical; keep venue identity and native symbols separate.
- Display source/exchange, pair, event/candle timestamp, received timestamp, timeframe, age/freshness, verification state, and fallback/degraded status.
- Distinguish latest trade freshness from ticker retrieval and candle bucket timestamps. Receipt time alone does not prove live data.
- Support the intended intervals: 15m, 1h, 4h, 6h, and 1d. Verify each mapping and data source independently.
- Render genuine OHLCV candles and volume; support timeframe changes, crosshair, zoom/pan, historical navigation, and safe refresh/live updates.
- Handle incomplete current candles explicitly. Do not feed unfinished candles into closed-candle indicators unless an indicator is explicitly labelled provisional.
- Prevent stale chart/indicator state from surviving a symbol, venue, or timeframe change.
- Do not silently substitute another venue or aggregator. If fallback is used, label its provider, venue, pair, timestamp, and degraded status.

## Background market analysis and buy/sell research signals

Build or improve a backend analysis/scanning process that can evaluate supported markets periodically and expose its latest results to the website. The process should:
- Use actual validated market data and documented deterministic indicator calculations.
- Evaluate multiple timeframes and, where supported, compare venue-specific observations without blending them.
- Produce BUY / SELL / HOLD (or bullish / bearish / neutral research) only when evidence and data quality meet explicit thresholds.
- Include asset, venue/pair, direction, generation time, data timestamps/ages, timeframes, indicator evidence, methodology/version, confidence score with a documented meaning, reference entry zone, invalidation level, target scenarios, risk/reward assumptions, expiry, and explicit caveats.
- Provide a clear no-opportunity / insufficient-data result rather than forcing a signal.
- Store a historical archive only where an available free and reliable persistence mechanism exists. Do not pretend in-memory state is durable.
- Evaluate expired signals against subsequent eligible market observations and report methodology, sample size, outcomes, and limitations. Avoid cherry-picked performance claims.
- Expose scanner status, last successful run, next scheduled run if known, failures, source health, and staleness.
- Use a scheduler/worker only if the actual hosting platform supports it within the existing free allowance. Verify sleep/restart behaviour, quotas, and persistence. A sleeping free web service cannot guarantee continuous background execution. If continuous scheduling cannot be guaranteed for free, implement an honest degraded/on-demand mode and document the limitation; do not imply a process is running when it is not.
- Never place orders, connect private trading keys, or automate execution. Signals are decision-support research, not guaranteed advice.

## Accuracy, safety, and reliability

- Missing/null/unparseable values remain unavailable; never coerce them to zero.
- Never label stale, cached, estimated, fallback, or unverified values as live/verified.
- Apply provider-specific timeout, rate-limit, retry/backoff, cooldown, schema validation, and structured error handling.
- Keep exchange data separate. Any cross-venue comparison must show each venue independently and explain any derived aggregation.
- Do not invent market cap, volume, dominance, funding, open interest, liquidity, or token metadata when the source does not supply it.
- Never request, reveal, commit, or log API secrets. Use public market endpoints unless owner-approved secure configuration is essential; no secrets in logs or docs.
- Never weaken freshness or data-quality gates to make the dashboard look healthy.

## Priority order

1. Critical data integrity/security defects.
2. Broken chart rendering, data fetching, and API reliability.
3. Real-time trade/candle freshness and all five required timeframes.
4. Search, selected-coin navigation, and primary layout hierarchy.
5. Indicator correctness and closed-candle handling.
6. Multi-timeframe analysis and transparent research signals.
7. Background scan scheduling within free-tier constraints.
8. Historical signal evaluation and archive.
9. Additional market/DEX/DeFi/futures workspaces where reliable free data exists.
10. Visual polish, accessibility, performance, and optimization.

Known defect candidates to reproduce and re-check before closing: missing CoinGecko price shown as $0.00; stale prices retaining verified status during rate-limit pauses; stale indicators after timeframe change; unfinished candles included in indicators; malformed/interrupted exchange responses causing crashes.

## Verification gate

For each change:
1. Reproduce the issue or capture baseline behaviour.
2. Add a regression test.
3. Implement a focused fix.
4. Run focused tests, then the full backend/frontend/build checks where available.
5. Test missing values, invalid JSON, timeouts, 429/rate limits, provider outage, stale/future timestamps, partial data, duplicate candles, unfinished candles, symbol/venue/timeframe switching, and mobile layout.
6. Inspect the diff for secrets, data mixing, accidental deletions, regressions, and unsupported claims.
7. Update docs and commit with a meaningful message.
8. Record exact command, pass/fail counts, commit SHA, and what was not tested.

Use statuses precisely: NOT STARTED, IN PROGRESS, BLOCKED, IMPLEMENTED, TESTED, VERIFIED, DEGRADED. Code written is not verification. Local tests are not production verification. A healthy process is not proof that market feeds are healthy.

## Completion and handoff

Do not stop after a plan or after discovering a bug. Continue to the next highest-priority safe task while execution access permits. At each session boundary, push the working branch, update the project record, link PR/commit, identify exact next task and blockers, and distinguish verified from unverified behaviour. If tools or session limits stop work, leave a complete reproducible handoff.

The platform is complete only when the real chart renders supported intervals, the UI hierarchy works on mobile and desktop, data provenance/freshness are visible, analysis is reproducible, background scan limitations are honest, signal history/performance is evidence-based where persistence exists, regression/build checks pass, and unresolved limitations are documented.
