# AI Project Memory — Crypto Live Data Network

Last updated: 2026-12-25

## Purpose and restrictions
Provide ChatGPT with timely, verifiable, source-attributed cryptocurrency market information for research and decision support. Research only: no automatic trading, exchange account access, or order placement. No spending, paid resources, production merge/deployment without explicit owner approval, or secrets in source/logs/chat. Never label stale, cached, fallback, simulated or incomplete data as verified live.

## Existing prediction foundation on main
- GET /api/v1/analysis/signal/{symbol}: public three-timeframe conditional signal requiring completed Binance Spot 1h/4h/1d candles verified against Binance server time plus a fresh same-venue trade event. It emits conditional scenarios and evidence scores, explicitly not probabilities.
- GET /api/v1/analysis/analyst/{symbol}: private-mode-only five-timeframe report (15m/1h/4h/6h/1d), quote-aware multi-venue trade comparison and conditional scenarios. Its scores are evidence weights, not calibrated probabilities.
- Existing Market Research & Signals UI already renders the conditional scenarios and labels evidence scores as not probabilities.
- PR #96 has draft multi-coin homepage signals; PR #97 has draft hourly research transparency fixes. Do not duplicate these features or assume they are deployed.

## Forecast calibration branch
- Feature branch: feat/forecast-calibration-foundation-20261225.
- Added app/analysis/forecast_calibration.py: strict out-of-sample record validation, Brier score, log loss, expected calibration error, reliability bins and observed frequencies.
- Added tests/test_forecast_calibration.py. Tests are authored but exact-head execution is NOT VERIFIED.
- No forecast ledger, persistent storage, model probability generation, walk-forward backtest, or calibrated multi-horizon output exists yet. Until sufficient independent out-of-sample evidence is stored and validated, probabilities must remain unavailable.

## Current user-visible deployment evidence
Owner screenshots show production still displaying a Top 10,000 market directory stuck at 0/100 pages and Hourly Research HTTP 503 / not scheduled. This is observed UI evidence, not a diagnosis. Main source and draft PRs do not prove production deployment or live data health.

## Next actions
1. Execute calibration unit tests and full backend suite on exact feature head.
2. Design free/private durable forecast ledger and immutable point-in-time forecast records.
3. Build leakage-safe walk-forward replay and compare with simple baselines.
4. Evaluate 1h/4h/24h/7d independently; gate output on sample count, calibration error and data quality.
5. Build dashboard/history only after forecast probabilities are genuinely calibrated.
6. Separately resolve production 10k directory and hourly report failures; verify live provider and browser behavior without deploying until explicitly approved.

## Evidence discipline
Record exact refs, commits, test commands/results, timestamps, sources and limitations. A score is not a probability; a conditional scenario is not a prediction; a test file is not a test pass.


## Exact-head CI checkpoint — 2026-12-25
- PR #99 exact-head pull_request workflow run 51761943436 reached completed/failure, but the job exposed zero steps (`steps: []`) and no job logs. This is a runner/setup failure before test execution, not a Python test failure and not a test pass.
- The calibration unit tests remain NOT VERIFIED. Retry only through the existing free CI configuration; do not upgrade or purchase runner capacity.
