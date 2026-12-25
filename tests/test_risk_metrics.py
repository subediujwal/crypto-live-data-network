"""Reference values are worked by hand from the definitions in docs/RISK_METRICS.md."""
from math import sqrt

import pytest

from app.analysis.risk import (bootstrap_mean_interval, max_drawdown, period_metrics,
                               trade_metrics, value_at_risk, wilson_interval)

# Equity: 1.1, 1.045, 1.0659, 1.033923, 1.04426223
RETURNS = [0.10, -0.05, 0.02, -0.03, 0.01]


def approx(value):
    return pytest.approx(value, rel=1e-9, abs=1e-12)


def test_max_drawdown_reference():
    result = max_drawdown(RETURNS)
    assert result["max_drawdown"] == approx(1 - 1.033923 / 1.1)
    assert (result["peak_index"], result["trough_index"]) == (1, 4)
    assert result["final_equity"] == approx(1.04426223)


def test_drawdown_counts_the_starting_capital_as_a_peak():
    assert max_drawdown([-0.2])["max_drawdown"] == approx(0.2)


def test_total_loss_is_full_drawdown_and_never_recovers():
    result = max_drawdown([-1.0, 5.0])
    assert result["max_drawdown"] == 1.0 and result["final_equity"] == 0.0


def test_sharpe_and_sortino_reference():
    # mean 0.01; squared deviations sum 0.0134; downside squares sum 0.0034
    result = period_metrics(RETURNS)
    assert result["sharpe_ratio"] == approx(0.01 / sqrt(0.0134 / 4))
    assert result["sortino_ratio"] == approx(0.01 / sqrt(0.0034 / 5))
    assert result["sharpe_standard_error"] == approx(sqrt((1 + (0.0001 / 0.00335) / 2) / 5))
    assert result["annualized"] is False and result["small_sample"] is True


def test_annualisation_and_risk_free_rate():
    # excess mean at rf=0.01 is zero
    assert period_metrics(RETURNS, risk_free_per_period=0.01)["sharpe_ratio"] == pytest.approx(0, abs=1e-12)
    daily = period_metrics(RETURNS)
    yearly = period_metrics(RETURNS, periods_per_year=365)
    for key in ("sharpe_ratio", "sortino_ratio", "sharpe_standard_error"):
        assert yearly[key] == approx(daily[key] * sqrt(365))


def test_flat_hold_series_has_undefined_ratios_not_zero():
    result = period_metrics([0.0] * 40)
    assert result["sharpe_ratio"] is None and result["sortino_ratio"] is None
    assert set(result["undefined"]) == {"sharpe", "sortino"}
    assert result["drawdown"]["max_drawdown"] == 0 and result["small_sample"] is False


def test_single_observation():
    result = period_metrics([0.01])
    assert result["sharpe_ratio"] is None and result["mean_return_interval"] is None


@pytest.mark.parametrize("confidence,var,cvar", [
    # sorted losses: -0.10, -0.02, -0.01, 0.03, 0.05
    (0.8, 0.03, 0.03 + 0.02 / 1.0),
    (0.7, 0.03, 0.03 + 0.02 / 1.5),  # fractional tail
    (0.6, -0.01, -0.01 + (0.04 + 0.06) / 2.0),
    (0.95, 0.05, 0.05),
])
def test_var_cvar_reference(confidence, var, cvar):
    result = value_at_risk(RETURNS, confidence)
    assert result["var"] == approx(var) and result["cvar"] == approx(cvar)
    assert result["reliable"] is False


def test_var_rank_is_exact_and_tail_reliability_is_reported():
    returns = [-i / 1000 for i in range(1, 101)]  # losses 0.001 .. 0.100
    result = value_at_risk(returns, 0.95)
    assert result["var"] == approx(0.095)
    assert result["cvar"] == approx((0.096 + 0.097 + 0.098 + 0.099 + 0.100) / 5)
    assert result["tail_observations"] == 5 and result["reliable"] is True


def test_trade_metrics_reference():
    result = trade_metrics(RETURNS)
    assert result["expectancy"] == approx(0.01)
    assert result["profit_factor"] == approx(0.13 / 0.08)
    dist = result["distribution"]
    assert (dist["wins"], dist["losses"], dist["breakeven"]) == (3, 2, 0)
    assert dist["average_win"] == approx(0.13 / 3) and dist["average_loss"] == approx(-0.04)
    assert dist["payoff_ratio"] == approx((0.13 / 3) / 0.04)
    assert dist["median_return"] == 0.01
    assert (dist["largest_win"], dist["largest_loss"]) == (0.10, -0.05)


def test_runs_and_breakeven():
    dist = trade_metrics([0.1, 0.1, 0.0, -0.1, -0.1, -0.1, 0.1])["distribution"]
    assert (dist["max_consecutive_wins"], dist["max_consecutive_losses"], dist["breakeven"]) == (2, 3, 1)


@pytest.mark.parametrize("trades,factor", [([0.1, 0.2], None), ([-0.1, -0.2], 0.0), ([0.0], None)])
def test_one_sided_samples(trades, factor):
    result = trade_metrics(trades)
    assert result["profit_factor"] == factor
    assert result["distribution"]["payoff_ratio"] is None


def test_wilson_reference():
    # p=0.6, n=5, z=1.959963984540054
    z = 1.959963984540054
    denominator = 1 + z * z / 5
    centre = (0.6 + z * z / 10) / denominator
    half = z * sqrt(0.6 * 0.4 / 5 + z * z / 100) / denominator
    assert wilson_interval(3, 5) == (approx(centre - half), approx(centre + half))
    assert wilson_interval(3, 5) == (pytest.approx(0.2307, abs=1e-4), pytest.approx(0.8824, abs=1e-4))
    assert wilson_interval(0, 5)[0] == 0 and wilson_interval(5, 5)[1] == pytest.approx(1)


def test_bootstrap_is_reproducible_and_brackets_the_mean():
    first = bootstrap_mean_interval(RETURNS, seed=7)
    assert first == bootstrap_mean_interval(RETURNS, seed=7)
    assert min(RETURNS) <= first[0] < 0.01 < first[1] <= max(RETURNS)
    assert bootstrap_mean_interval([0.02] * 10) == (approx(0.02), approx(0.02))


@pytest.mark.parametrize("bad", [[], None, "0.1", [None], ["0.1"], [True], [float("nan")],
                                 [float("inf")], [-1.01], [10**400]])
@pytest.mark.parametrize("function", [max_drawdown, period_metrics, trade_metrics, value_at_risk])
def test_invalid_returns_are_rejected(function, bad):
    with pytest.raises(ValueError):
        function(bad)


@pytest.mark.parametrize("call", [
    lambda: value_at_risk(RETURNS, 0), lambda: value_at_risk(RETURNS, 1),
    lambda: period_metrics(RETURNS, periods_per_year=0),
    lambda: period_metrics(RETURNS, periods_per_year=float("nan")),
    lambda: wilson_interval(6, 5), lambda: wilson_interval(1.5, 5),
    lambda: bootstrap_mean_interval(RETURNS, resamples=10),
    lambda: max_drawdown([1e308, 1e308]),
])
def test_invalid_parameters_are_rejected(call):
    with pytest.raises(ValueError):
        call()
