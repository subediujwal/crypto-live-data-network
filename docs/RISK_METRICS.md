# Historical risk metrics (`app/analysis/risk.py`)

A library only: no API route or UI uses it yet. It describes a supplied sample and gives no probability of future results.

## Inputs
Simple fractional returns, each at least -1, **net of costs the caller applied**. The engine models no fees, spread, slippage or funding.

- `period_metrics`: evenly spaced returns, including flat (0.0) periods.
- `trade_metrics`: one return per closed trade, equal notional, closing order.

## Definitions
| Metric | Definition |
|---|---|
| Equity | `E0 = 1`, `Et = Et-1 * (1 + rt)` |
| Maximum drawdown | `max(1 - Et / max(E0..Et))`, a positive fraction |
| Sharpe | `mean(r - rf) / stdev(r - rf, n-1) * sqrt(A)` |
| Sortino | `mean(r - rf) / sqrt(sum(min(r - rf, 0)^2) / n) * sqrt(A)` |
| Profit factor | sum of gains / absolute sum of losses |
| Expectancy | mean trade return |
| VaR | loss `L = -r`; the `ceil(c*n)`-th smallest loss |
| CVaR | `VaR + sum(max(L - VaR, 0)) / (n*(1-c))` |

`A` is `periods_per_year`. Without it, ratios are per period (`annualized: false`). Use 365 for daily crypto data and 8760 for hourly. `rf` is per period, default 0.

## Uncertainty
- Win rate: Wilson score interval.
- Mean return and expectancy: seeded percentile bootstrap, 2000 resamples.
- Sharpe: standard error `sqrt((1 + SR^2/2) / n)` (Lo 2002, per period, then scaled).
- `small_sample` when `n < 30`; VaR `reliable: false` when `n*(1-c) < 5`. Both thresholds are conventions, not guarantees.
- Maximum drawdown, Sortino, profit factor, VaR and CVaR have **no interval**.

## Assumptions and limits
- Intervals and `sqrt(A)` scaling assume independent, identically distributed returns. Crypto returns show volatility clustering, so real uncertainty is probably larger. A block bootstrap is not implemented.
- Historical VaR and CVaR cannot show a loss larger than any in the sample. They cover one period and can be negative if the tail holds gains.
- Drawdown is measured at observation points, so intraperiod falls are missed.
- Undefined metrics are `None` with a reason in `undefined`, never 0 or infinity.
