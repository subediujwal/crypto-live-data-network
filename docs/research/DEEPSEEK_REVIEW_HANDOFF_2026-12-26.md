# DeepSeek Engineering Review Handoff — 2026-12-26

Repository: subediujwal/crypto-live-data-network

## Review scope

Please independently review these dependent draft pull requests:

- PR #134: https://github.com/subediujwal/crypto-live-data-network/pull/134
- PR #135: https://github.com/subediujwal/crypto-live-data-network/pull/135

PR #134 adds a provider-gated global asset-universe shortlist and a pure 1h/4h/1d technical-ranking helper. PR #135 adds bounded orchestration for deep analysis of a ranked shortlist. PR #135 is based on PR #134 and must not be merged independently into main before its parent.

## Questions to answer

1. Does asset selection preserve exact discovered/selected/invalid/duplicate accounting and avoid duplicate-symbol market mapping?
2. Does the technical helper validate exchange identity, receipt age, exchange-server-time completion, candle continuity, finality and OHLCV consistency correctly?
3. Are score components mathematically bounded, deterministic and clearly labelled as heuristic rather than probability?
4. Does the batch helper enforce the 20-candidate and 4-worker caps, preserve deterministic output order, and isolate callback errors without losing accounting?
5. Identify race conditions, resource leaks, unbounded waits, duplicate requests or unsafe retries.
6. Identify any mismatch between tests and actual runtime/provider payload schemas.
7. Propose the smallest safe next step to wire shortlist -> candle retrieval -> technical ranking without enabling restricted providers or generating unsupported signals.

## Required review format

For each finding provide:
- Severity: critical/high/medium/low
- Exact file and function
- Reproduction or failing test
- Why it matters
- Minimal fix

Do not claim a live 10,000-asset scan. Do not enable Binance provider flags, add paid services, alter secrets, merge, deploy, or add order execution. All BUY/SELL publication must remain disabled until fresh same-venue event-time trade verification and the existing signal engine are explicitly integrated.

## Current known limitations

- No live provider scan or measured 10,000-asset coverage has been established.
- PR #135's tests are authored but have not yet run on its exact head.
- The batch helper is an in-process primitive, not a persistent queue or resumable worker.
- Durable storage, scan history, dashboard progress and final signal verification remain outstanding.
