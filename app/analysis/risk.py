"""Dependency-free historical risk metrics for research reports.

Returns are simple fractional returns (0.05 means +5%), net of whatever costs
the caller has applied. Definitions and assumptions: docs/RISK_METRICS.md.
Every figure describes the supplied sample only. None of them is a probability
of a future outcome. An undefined metric is None, with a reason in
``undefined``; nothing is replaced by zero or infinity.
"""
from __future__ import annotations

from fractions import Fraction
from math import ceil, fsum, isfinite, sqrt
from numbers import Real
from random import Random
from statistics import NormalDist, median, stdev

SMALL_SAMPLE = 30
MIN_TAIL_OBSERVATIONS = 5


def _finite(value, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"{name} must be a real number.")
    try:
        result = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} is out of range.") from exc
    if not isfinite(result):
        raise ValueError(f"{name} must be finite.")
    return result


def _returns(values) -> list[float]:
    if not isinstance(values, (list, tuple)) or not values:
        raise ValueError("A non-empty list of returns is required.")
    data = [_finite(v, "Each return") for v in values]
    if any(v < -1 for v in data):
        raise ValueError("A simple return cannot be below -1 (a loss of more than 100%).")
    return data


def _level(value) -> float:
    level = _finite(value, "confidence")
    if not 0 < level < 1:
        raise ValueError("confidence must be strictly between 0 and 1.")
    return level


def max_drawdown(returns) -> dict:
    """Largest fall from a running equity peak, compounding from 1.0.

    Indexes count observations: 0 is the starting capital, k is after return k.
    """
    equity = peak = 1.0
    peak_index = 0
    worst, worst_peak, worst_trough = 0.0, 0, 0
    for index, value in enumerate(_returns(returns), 1):
        equity *= 1 + value
        if not isfinite(equity):
            raise ValueError("Compounded equity is out of range.")
        if equity > peak:
            peak, peak_index = equity, index
        drawdown = 1 - equity / peak
        if drawdown > worst:
            worst, worst_peak, worst_trough = drawdown, peak_index, index
    return {"max_drawdown": worst, "peak_index": worst_peak,
            "trough_index": worst_trough, "final_equity": equity}


def value_at_risk(returns, confidence: float = 0.95) -> dict:
    """Historical VaR and CVaR of the loss L = -return, for one period.

    VaR is the smallest observed loss whose empirical CDF is >= confidence.
    CVaR = VaR + sum(max(L - VaR, 0)) / (n * (1 - confidence)).
    Both are positive for losses and can be negative if the tail holds gains.
    """
    level = _level(confidence)
    losses = sorted(-v for v in _returns(returns))
    n = len(losses)
    # Decimal arithmetic avoids ceil() jumping a rank through binary rounding.
    exact = Fraction(str(level))
    var = losses[ceil(exact * n) - 1]
    tail = float(n * (1 - exact))
    cvar = var + fsum(max(loss - var, 0.0) for loss in losses) / tail
    return {"confidence": level, "var": var, "cvar": cvar,
            "tail_observations": tail, "reliable": tail >= MIN_TAIL_OBSERVATIONS}


def wilson_interval(successes: int, trials: int, confidence: float = 0.95) -> tuple[float, float]:
    """Wilson score interval for a proportion, assuming independent trials."""
    if any(isinstance(v, bool) or not isinstance(v, int) for v in (successes, trials)):
        raise ValueError("successes and trials must be integers.")
    if trials < 1 or not 0 <= successes <= trials:
        raise ValueError("Require 0 <= successes <= trials and trials >= 1.")
    z = NormalDist().inv_cdf((1 + _level(confidence)) / 2)
    p = successes / trials
    denominator = 1 + z * z / trials
    centre = (p + z * z / (2 * trials)) / denominator
    half = z * sqrt(p * (1 - p) / trials + z * z / (4 * trials * trials)) / denominator
    # The bounds are exactly 0 or 1 at the extremes; avoid rounding residue.
    low = 0.0 if successes == 0 else max(0.0, centre - half)
    high = 1.0 if successes == trials else min(1.0, centre + half)
    return low, high


def bootstrap_mean_interval(returns, confidence: float = 0.95, *,
                            resamples: int = 2000, seed: int = 0) -> tuple[float, float] | None:
    """Seeded percentile bootstrap for the mean (assumes i.i.d. observations)."""
    data = _returns(returns)
    level = _level(confidence)
    if isinstance(resamples, bool) or not isinstance(resamples, int) or resamples < 100:
        raise ValueError("resamples must be an integer of at least 100.")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer.")
    n = len(data)
    if n < 2:
        return None
    rng = Random(seed)
    means = sorted(fsum(rng.choices(data, k=n)) / n for _ in range(resamples))
    low = int((1 - level) / 2 * resamples)
    return means[low], means[resamples - 1 - low]


def period_metrics(returns, *, periods_per_year: float | None = None,
                   risk_free_per_period: float = 0.0, confidence: float = 0.95,
                   seed: int = 0) -> dict:
    """Metrics for an evenly spaced series of periodic strategy returns.

    Include flat periods as 0.0; dropping them inflates annualised ratios.
    """
    data = _returns(returns)
    n = len(data)
    rf = _finite(risk_free_per_period, "risk_free_per_period")
    if periods_per_year is not None and _finite(periods_per_year, "periods_per_year") <= 0:
        raise ValueError("periods_per_year must be positive.")
    scale = sqrt(periods_per_year) if periods_per_year is not None else 1.0
    excess = [v - rf for v in data]
    mean_excess = fsum(excess) / n
    undefined = {}

    sharpe = sharpe_se = None
    if n < 2:
        undefined["sharpe"] = "At least two returns are required."
    elif min(data) == max(data):
        undefined["sharpe"] = "Returns have zero variance."
    else:
        per_period = mean_excess / stdev(excess)
        sharpe = per_period * scale
        # Lo (2002), i.i.d. returns.
        sharpe_se = sqrt((1 + per_period ** 2 / 2) / n) * scale

    downside = sqrt(fsum(min(v, 0.0) ** 2 for v in excess) / n)
    sortino = None
    if downside == 0:
        undefined["sortino"] = "No return fell below the risk-free target."
    else:
        sortino = mean_excess / downside * scale

    return {
        "sample_size": n, "small_sample": n < SMALL_SAMPLE,
        "periods_per_year": periods_per_year, "annualized": periods_per_year is not None,
        "risk_free_per_period": rf,
        "mean_return": fsum(data) / n,
        "mean_return_interval": bootstrap_mean_interval(data, confidence, seed=seed),
        "interval_confidence": confidence, "bootstrap_seed": seed,
        "sharpe_ratio": sharpe, "sharpe_standard_error": sharpe_se,
        "sortino_ratio": sortino,
        "drawdown": max_drawdown(data),
        "value_at_risk": value_at_risk(data, confidence),
        "undefined": undefined,
    }


def _longest_run(data, predicate) -> int:
    best = current = 0
    for value in data:
        current = current + 1 if predicate(value) else 0
        best = max(best, current)
    return best


def trade_metrics(trade_returns, *, confidence: float = 0.95, seed: int = 0) -> dict:
    """Profit factor, expectancy and win/loss distribution of closed trades.

    Each value is one trade's net return on equal notional, in closing order.
    A return of exactly zero is breakeven: neither a win nor a loss.
    """
    data = _returns(trade_returns)
    n = len(data)
    wins = [v for v in data if v > 0]
    losses = [v for v in data if v < 0]
    undefined = {}

    profit_factor = None
    if losses:
        profit_factor = fsum(wins) / -fsum(losses)
    else:
        undefined["profit_factor"] = "There are no losing trades."
    average_win = fsum(wins) / len(wins) if wins else None
    average_loss = fsum(losses) / len(losses) if losses else None
    payoff_ratio = average_win / -average_loss if wins and losses else None
    if payoff_ratio is None:
        undefined["payoff_ratio"] = "Both a winning and a losing trade are required."

    return {
        "sample_size": n, "small_sample": n < SMALL_SAMPLE,
        "expectancy": fsum(data) / n,
        "expectancy_interval": bootstrap_mean_interval(data, confidence, seed=seed),
        "profit_factor": profit_factor,
        "distribution": {
            "wins": len(wins), "losses": len(losses), "breakeven": n - len(wins) - len(losses),
            "win_rate": len(wins) / n,
            "win_rate_interval": wilson_interval(len(wins), n, confidence),
            "average_win": average_win, "average_loss": average_loss,
            "largest_win": max(wins, default=None), "largest_loss": min(losses, default=None),
            "median_return": median(data), "payoff_ratio": payoff_ratio,
            "max_consecutive_wins": _longest_run(data, lambda v: v > 0),
            "max_consecutive_losses": _longest_run(data, lambda v: v < 0),
        },
        "interval_confidence": confidence, "bootstrap_seed": seed,
        "undefined": undefined,
    }
