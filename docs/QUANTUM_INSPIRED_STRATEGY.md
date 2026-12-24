# Binance Futures Hybrid Classical and Quantum-Inspired Research Framework

**Status: research specification only — not a live strategy, validated edge, or execution system.**

This framework adds a research track to Crypto Live Data Network. Classical statistics and deterministic risk checks remain the primary analysis layer. Quantum-inspired combinatorial optimizers are an optional, periodic research layer; they do not generate price predictions and cannot override risk constraints.

## 1. Non-negotiable operating boundary

- The project remains read-only and research-only. Do not create, submit, amend, cancel, or simulate live exchange orders; do not enable trading permissions, withdrawals, or account access.
- No exchange secrets, API keys, paid services, subscriptions, hosted quantum solvers, or cloud hardware are permitted. Prefer public market-data endpoints and local CPU experiments.
- This document does not authorize a 5x leverage setting or any position sizing in a real account. Leverage, Kelly fractions, liquidation buffers, and risk budgets are scenario variables for offline research only.
- Every feature and result must preserve venue, native symbol, contract type, interval, source event time, service receipt time, freshness, candle completion, and availability state. Missing values stay null; stale or incomplete observations cannot qualify a live-verified result.
- No model may turn a data-quality failure into a directional signal. Risk gates have veto power over all alpha and optimizer outputs.

## 2. Classical foundation: survival, risk and execution research

### 2.1 Fractional Kelly as a comparison metric

The supplied shorthand (f^* = (edge / odds) \times \lambda) is not a complete general Kelly formula. For a binary payoff with net win/loss odds (b), win probability (p), and loss probability (q=1-p), the classical fraction is (f^*=(bp-q)/b). For continuous futures returns, estimate sizing from a defensible return distribution and account for fees, funding, slippage, parameter uncertainty and tail losses.

Research variants: full Kelly, 1/2 Kelly, 1/3 Kelly and 1/4 Kelly. Treat these as offline comparisons only. Use walk-forward estimates and shrink or reject unstable edge estimates. A fractional-Kelly output must never exceed a separately specified risk budget. The example 5x leverage ceiling in the supplied proposal is not adopted as a project default.

### 2.2 VaR, expected shortfall / CVaR and drawdown

For portfolio loss (L), define VaR at confidence level \(\alpha\) as the \(\alpha\)-quantile of the loss distribution, and CVaR / expected shortfall as the expected loss in the tail beyond VaR (with a consistent treatment of discrete distributions). Compare:
- historical simulation;
- volatility/regime-conditioned historical simulation;
- block bootstrap preserving serial dependence;
- classical Monte Carlo with heavy-tail and jump scenarios;
- quasi-Monte Carlo (QMC) as a deterministic low-discrepancy sampling benchmark.

Do not assume normally distributed returns for liquidation cascades. Report tail sample counts, confidence intervals, sensitivity to lookback, and model failure states. Any breach of a configured research risk threshold invalidates a candidate allocation, regardless of signal score.

### 2.3 Execution-cost research: Almgren–Chriss and nonlinear impact

Estimate execution cost from venue-native order-book depth, spread, volatility and trade flow. The classical Almgren–Chriss framework separates temporary and permanent market impact and balances execution cost against inventory risk. Its familiar hyperbolic-sine schedule follows from particular linear-impact assumptions; it is not a universal Binance execution law.

Test square-root impact as a separate empirical hypothesis, not a fixed truth:
\[
I \approx Y\,\sigma\sqrt{Q/V}
\]
where \(Q\) is order size, \(V\) is market volume over the chosen horizon, \(\sigma\) is volatility and \(Y\) must be calibrated per venue, contract, horizon and regime. Compare passive, urgency-aware, linear-TWAP and Almgren–Chriss-style trajectories using historical book/trade data where available. No execution or order-placement code is in scope.

## 3. Binance USD-M Futures feature research

Keep futures data separate from Binance Spot and from every other venue. Candidate public data families to investigate and validate against the current official API documentation:

| Feature family | Candidate observations | Research use | Required caveat |
|---|---|---|---|
| Price / basis | Futures klines, mark price, index price, premium index | Returns, basis and volatility regime | Contract and mark/index semantics must remain explicit |
| Funding | Funding-rate history, next funding estimate where documented | Funding z-score and carry context | Realized funding timestamps differ from estimates |
| Open interest | Current OI and historical OI series | Position build-up / unwind | Historical endpoint cadence and lookback limits may constrain coverage |
| Taker flow | Taker buy/sell volume or taker long/short ratio | Aggressive-flow imbalance | Provider field definitions and aggregation intervals must be verified |
| Long/short ratios | Global accounts, top accounts, top positions | Crowding / positioning context | Ratios are not directional truth and may be sampled/aggregated |
| Order book | Depth snapshots and diff streams, best bid/ask | Spread, depth, imbalance, liquidity | Reconstruct sequence correctly; snapshots alone are not a continuous book |
| Liquidations | Public force-order stream where available | Cascade-risk observations | Stream coverage, aggregation and missing-event semantics must be documented |
| Trades | Aggregate trades / trade stream | Taker pressure and realized impact | Deduplicate and align event time; preserve gaps and reconnects |

Before implementing any endpoint, confirm current endpoint availability, weight limits, symbol scope, retention, update cadence and field definitions in the official Binance USD-M Futures documentation. If a field cannot be obtained reliably from a free public source, mark it unavailable; do not substitute Spot data or fabricate a futures proxy.

### Feature pipelines

**Risk pipeline:** realized volatility, downside volatility, drawdown, tail quantiles, expected shortfall, volatility/regime state, liquidity stress and data-quality state.

**Derivatives pipeline:** funding level and z-score, basis, OI level/change, taker imbalance, long/short ratios, spread/depth imbalance, and liquidation-event intensity where a documented feed exists.

All features must be causal and point-in-time aligned. Use only fully closed candles for candle-derived indicators. For mixed-frequency inputs, join backward/as-of by event time with explicit maximum-age limits; never forward-fill across an outage as if it were fresh. Store feature version, input references, calculation time and quality flags.

## 4. Candidate alpha hypotheses — research only

Build and test independently before combining:
1. liquidation-cascade exhaustion / reversal, only if reliable event and book data exist;
2. funding extremes with subsequent mean reversion, conditioned on basis, volatility and trend;
3. OU / spread mean reversion on demonstrably stationary, economically coherent pairs;
4. taker-flow imbalance conditional on depth and spread;
5. regime-aware volatility and liquidity filters.

These are hypotheses, not endorsed signals. Include no-trade / abstention as a valid outcome. Avoid data-mining across thousands of assets without multiple-testing controls and an untouched holdout.

## 5. Quantum-inspired optimization research layer

### 5.1 Periodic portfolio / rebalance selection as QUBO

Use binary decision variables only after a feasible classical formulation exists. For example, \(z_{i,t}\in\{0,1\}\) can encode whether candidate sleeve \(i\) is selected for rebalance at review time \(t\). A prototype objective can combine expected net contribution, turnover/cost, covariance risk and a cardinality penalty:
\[
\min_z\; -\mu^Tz + \gamma z^T\Sigma z + c^Tz
       + \rho(\mathbf{1}^Tz-K)^2.
\]
This is a research template, not a complete futures portfolio model. Scale and discretization, leverage, gross/net exposure, concentration, funding, contract multipliers and risk limits must be encoded or enforced by an independent feasibility validator. Penalty weights must be stress-tested; an optimizer must never be allowed to trade off a hard safety limit against expected return.

Benchmark classical baselines first: exhaustive search for small cases, greedy/local search, simulated annealing, tabu search and mixed-integer / quadratic solvers where practical. Then test a local QAOA simulator or quantum-inspired annealer on the same frozen instances. QAOA is a hybrid variational algorithm; do not describe it as quantum tunnelling. Quantum annealing is a distinct approach. No quantum speedup or investment performance advantage is assumed.

### 5.2 Tail scenario generation

Start with classical historical/block-bootstrap and quasi-Monte Carlo scenario generators. Compare tail quantiles, CVaR stability, calibration, runtime and reproducibility. Quantum amplitude estimation has a theoretical quadratic query-complexity improvement under specific oracle and fault-tolerance assumptions; this is not a drop-in fourfold sample reduction on ordinary hardware and is not a demonstrated benefit for this project. Quantum hardware is out of scope under the no-cost constraint.

### 5.3 Quantum-walk cascade score

Treat graph/quantum-walk modelling as a low-priority exploratory research question. First build and validate a classical state-transition / graph baseline using observed depth depletion, spread widening, trade intensity and liquidation events. Only compare quantum-walk-inspired transition kernels if there is sufficient event coverage and a reproducible out-of-sample improvement. The resulting score may be an offline stress indicator only; it must not trigger an actual kill-switch or control an account.

## 6. Validation gates and proposed metrics

The supplied thresholds (14-day Sharpe ≥ 1.2, Deflated Sharpe ≥ 0.5, annualized Sharpe > 2, maximum drawdown < 15%, or a 5x ceiling) are **user-provided research hypotheses, not independently verified industry standards or evidence of profitability**. They are not accepted as deployment authorization.

Required evaluation:
- point-in-time walk-forward splits, purged/embargoed where labels overlap;
- maker/taker fee schedules and historical funding cash flows;
- venue-specific spread, slippage, nonlinear market impact and latency assumptions;
- contract multiplier, tick/step size, maintenance margin, isolated/cross margin liquidation logic and mark-price triggers;
- partial fills, gaps, reconnects, outages and rejected/unavailable data;
- survivorship bias, delisted contracts, look-ahead leakage and multiple-testing / Deflated Sharpe controls;
- out-of-sample net returns, turnover, hit rate, tail loss, VaR/CVaR breach rate, drawdown, exposure, liquidation distance and confidence intervals;
- benchmark comparison against simple no-alpha, buy/hold where relevant, and classical optimizers.

A 14-day Sharpe is too short to establish robust edge on its own. Report sample size and uncertainty; require multiple market regimes and a longer untouched out-of-sample period. All performance remains paper research. No live deployment gate is defined because live trading is explicitly out of scope.

## 7. Implementation order

1. **Data audit:** verify free public USD-M Futures endpoint coverage, rate limits, timestamp semantics and historical retention. Add adapters only for verified endpoints.
2. **Causal feature store:** version and timestamp the two feature pipelines; test closed-candle and as-of alignment.
3. **Classical risk notebook/module:** implement VaR/CVaR, drawdown, fractional-Kelly comparisons, funding-aware PnL and stress scenarios with deterministic fixtures.
4. **Execution-cost research:** calibrate spread/depth and impact models from recorded public market data; compare TWAP and AC-style schedules offline.
5. **Alpha research:** evaluate low-correlation hypotheses individually with strict walk-forward and multiple-testing controls.
6. **QUBO baseline:** build a small reproducible portfolio/rebalance instance; benchmark classical solvers before QAOA / quantum-inspired variants.
7. **QMC / graph experiments:** only after sufficient data and classical baselines exist; no external paid hardware or solver.
8. **Research dashboard:** present source freshness, coverage, assumptions, model versions, baseline comparisons and explicit unavailable states. Do not add automatic polling; compute only when the research workspace is opened or a user requests a run.

## 8. Research acceptance criteria

A component is not considered implemented merely because it is described here. It must have:
- documented free source and endpoint contract;
- deterministic unit tests and malformed/stale/gap fixtures;
- no look-ahead and completed-candle tests;
- provenance and freshness metadata;
- baseline comparison and out-of-sample evaluation;
- reproducible parameters, seeds and output records;
- explicit statement of limitations and unavailable inputs.

## 9. Phase 0 implementation status — initial read-only USD-M Futures feed

The repository now includes `BinanceFuturesResearchAdapter` and an on-demand API route:

`GET /api/v1/research/binance-futures/{symbol}?interval=1h&limit=100`

The adapter currently requests these public USD-M Futures endpoints sequentially:
- `GET /fapi/v1/time`
- `GET /fapi/v1/premiumIndex` — mark/index price, latest funding rate and next funding time
- `GET /fapi/v1/fundingRate` — funding history
- `GET /fapi/v1/openInterest` and `GET /futures/data/openInterestHist`
- `GET /futures/data/takerlongshortRatio`
- `GET /futures/data/globalLongShortAccountRatio`
- `GET /fapi/v1/depth?limit=20`
- `GET /fapi/v1/klines` — only completed candles, classified using Binance server time

The browser now exposes a Binance Futures Research workspace with symbol, interval and candle-count controls. Opening the workspace performs no fetch; the user must press Load Futures research. The snapshot is on-demand, cached for 60 seconds per symbol/interval/limit, and concurrent requests for the same key share one refresh. It contains section-level source URL, source timestamp, service receipt time, freshness, availability and errors. It calculates descriptive features only: mark/index basis, funding history z-score, open-interest value change, taker-flow imbalance, global account long/short ratio, best-book spread, top-depth imbalance and realized volatility from completed candles. It does not create an alpha score or trade signal.

Top-trader account/position endpoints are intentionally excluded because Binance's current USD-M documentation marks them as requiring an API key. The liquidation-event WebSocket stream is also not implemented in this first REST snapshot. The data-quality inventory labels the new adapter as configured, not connectivity-verified. The API is not automatically polled by the browser.

Official endpoint contract: [Binance USD-M Futures Market Data REST API](https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api). The current docs describe the public funding, mark-price, open-interest, taker ratio, global long/short ratio, order-book and kline routes. The top-trader ratio pages show an API-key header requirement.

**Current status:** the read-only Futures data adapter, API route and manually triggered research workspace are merged in PR #34 at `4e7c9cb5dd4631429df5b60c22bb3a4261becd74`, with exact-head CI passing. The production service has not yet been updated. No futures alpha, Kelly sizing, CVaR gate, execution optimizer, QUBO/QAOA, quantum Monte Carlo, quantum walk, or trading function is claimed as implemented or validated. The production site does not yet include this Futures API; deployment remains a separate step.
