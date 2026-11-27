"""Analytics payloads: frontier, Monte Carlo, backtest, correlation (SPEC 5-6).

Everything here is a view of the *same* estimated market model and the *same*
feasible set the user's portfolio was solved against. That is what makes the
charts honest: the optimal point genuinely lies on the frontier shown, because
both were produced from one covariance matrix and one bound set.
"""

from __future__ import annotations

import logging
from dataclasses import replace
from hashlib import sha256

import numpy as np
import pandas as pd

from app.schemas import (
    Backtest,
    BacktestBenchmark,
    BacktestPoint,
    CorrelationMatrix,
    FrontierPoint,
    MonteCarlo,
    MonteCarloPercentiles,
    MonteCarloPoint,
    OptimizeRequest,
    RiskContributionItem,
    TerminalValues,
)
from app.services.estimators import correlation_from_covariance
from app.services.metrics import (
    MarketModel,
    PortfolioMetrics,
    max_drawdown,
    portfolio_return,
    portfolio_volatility,
)
from app.services.optimizer import solve_mandate
from app.services.problem import (
    PortfolioProblem,
    Program,
    box_bounds,
    mandate_constraints,
    solve,
    target_return_constraint,
)
from app.universe import (
    BENCHMARK_LABEL,
    BENCHMARK_TICKER,
    BENCHMARK_WEIGHTS,
    FRONTIER_POINTS,
    FloatArray,
    MONTE_CARLO_PERCENTILES,
    N_ASSETS,
    TICKERS,
)

LOGGER = logging.getLogger(__name__)

_PERCENTILE_LABELS = ("p10", "p25", "p50", "p75", "p90")


def frontier_point(weights: FloatArray, model: MarketModel) -> FrontierPoint:
    """Describe one portfolio in return/volatility/Sharpe space.

    Args:
        weights: Portfolio weights.
        model: Estimated market model.

    Returns:
        The frontier point payload.
    """
    volatility = portfolio_volatility(weights, model.sigma)
    expected = portfolio_return(weights, model.mu)
    sharpe = 0.0 if volatility <= 0.0 else (expected - model.risk_free_rate) / volatility
    return FrontierPoint(
        volatility=volatility, expected_return=expected, sharpe_ratio=sharpe
    )


def efficient_frontier(
    problem: PortfolioProblem, model: MarketModel
) -> tuple[list[FrontierPoint], bool]:
    """Sweep a 40-point frontier under the user's own bounds (SPEC 6).

    The sweep spans the minimum-variance return to the maximum achievable
    return under the same sleeve bands and per-ticker caps the user's profile
    received. The volatility budget is deliberately excluded: for the `high`
    profile it is part of the *objective*, and a frontier truncated by it would
    hide the opportunity set the mandate is choosing from.

    Args:
        problem: Resolved mandate.
        model: Estimated market model.

    Returns:
        A `(points, approximated)` pair. `approximated` is True when at least
        one target-return solve failed and had to be replaced by a convex
        blend of the two endpoints, which is a real portfolio but not
        necessarily the variance-minimising one.
    """
    unbudgeted = replace(problem, vol_cap=None)
    low = solve_mandate(replace(unbudgeted, objective="min_variance"), model)
    high = solve_mandate(replace(unbudgeted, objective="max_return_vol_capped"), model)
    if low is None or high is None:
        LOGGER.warning("frontier endpoints did not solve; returning an empty frontier")
        return [], True

    low_return = portfolio_return(low, model.mu)
    high_return = portfolio_return(high, model.mu)
    span = high_return - low_return
    targets = np.linspace(low_return, high_return, FRONTIER_POINTS)

    base_constraints = mandate_constraints(unbudgeted)
    bounds = box_bounds(unbudgeted)
    points: list[FrontierPoint] = []
    approximated = False
    for target in targets:
        program = Program(
            objective=lambda w: float(w @ model.sigma @ w),
            bounds=bounds,
            constraints=(
                *base_constraints,
                target_return_constraint(model.mu, float(target)),
            ),
        )
        weights = solve(program, low)
        if weights is None:
            approximated = True
            share = 0.0 if span <= 0.0 else (high_return - float(target)) / span
            weights = share * low + (1.0 - share) * high
        points.append(frontier_point(weights, model))
    return points, approximated


def monte_carlo_seed(inputs: OptimizeRequest) -> int:
    """Derive a deterministic RNG seed from the request (SPEC 9.3).

    Clicking "optimize" twice with the same inputs must produce the same chart,
    so the seed is a hash of the inputs rather than entropy.

    Args:
        inputs: The echoed request.

    Returns:
        A 64-bit seed.
    """
    payload = (
        f"{inputs.amount!r}|{inputs.time_horizon}|{inputs.risk_tolerance}|{inputs.goal}"
    )
    return int.from_bytes(sha256(payload.encode("utf-8")).digest()[:8], "big")


def monte_carlo(
    inputs: OptimizeRequest, metrics: PortfolioMetrics, simulations: int
) -> MonteCarlo:
    """Simulate the portfolio forward, annually, from the request's own seed.

    Paths are geometric Brownian motion calibrated to the portfolio's
    recomputed expected return and volatility, with the Ito correction applied
    so the simulated arithmetic mean matches `expected_annual_return` rather
    than exceeding it.

    Args:
        inputs: The echoed request; supplies the amount, horizon and seed.
        metrics: Metrics of the final portfolio.
        simulations: Number of paths.

    Returns:
        `horizon_years + 1` annual percentile bands anchored at `inputs.amount`,
        plus terminal values and the probability of ending below the amount
        invested.
    """
    horizon = inputs.time_horizon
    volatility = metrics.annual_volatility
    drift = metrics.expected_annual_return - 0.5 * volatility**2

    rng = np.random.default_rng(monte_carlo_seed(inputs))
    shocks = drift + volatility * rng.standard_normal((simulations, horizon))
    paths = inputs.amount * np.exp(np.cumsum(shocks, axis=1))

    bands = np.percentile(paths, MONTE_CARLO_PERCENTILES, axis=0)
    start_column = np.full((len(MONTE_CARLO_PERCENTILES), 1), float(inputs.amount))
    bands = np.hstack([start_column, bands])

    points = [
        MonteCarloPoint(
            year=year,
            **{label: float(bands[row, year]) for row, label in enumerate(_PERCENTILE_LABELS)},
        )
        for year in range(horizon + 1)
    ]
    percentiles = MonteCarloPercentiles(
        **{
            label: [float(value) for value in bands[row]]
            for row, label in enumerate(_PERCENTILE_LABELS)
        }
    )
    terminal = paths[:, -1]
    return MonteCarlo(
        horizon_years=horizon,
        simulations=simulations,
        points=points,
        percentiles=percentiles,
        terminal_values=TerminalValues(
            p10=float(np.percentile(terminal, 10)),
            p50=float(np.percentile(terminal, 50)),
            p90=float(np.percentile(terminal, 90)),
        ),
        probability_of_loss=float(np.mean(terminal < inputs.amount)),
    )


def _benchmark_weights() -> FloatArray:
    """Return the static 60/40 benchmark as a canonical-order weight vector."""
    weights = np.zeros(N_ASSETS)
    for ticker, weight in BENCHMARK_WEIGHTS.items():
        weights[TICKERS.index(ticker)] = weight
    return weights


def backtest(prices: pd.DataFrame, weights: FloatArray, amount: float) -> Backtest:
    """Replay the portfolio monthly over the lookback window (SPEC 6).

    Monthly rebalancing back to the target weights is assumed, which is the
    same assumption the single-period covariance estimate makes. The benchmark
    is a static 60% SPY / 40% BND blend, rebalanced identically.

    Args:
        prices: Daily price matrix in canonical order.
        weights: Final portfolio weights.
        amount: Starting value, so the series is directly comparable to the
            Monte Carlo fan chart.

    Returns:
        A ~61-point month-end series for both portfolios, their total returns,
        and the portfolio's realised maximum drawdown.
    """
    monthly = prices.resample("ME").last().dropna(how="any")
    returns = monthly.pct_change().dropna(how="any").to_numpy(dtype=np.float64)

    portfolio_growth = np.cumprod(1.0 + returns @ weights)
    benchmark_growth = np.cumprod(1.0 + returns @ _benchmark_weights())
    portfolio_values = amount * np.concatenate([[1.0], portfolio_growth])
    benchmark_values = amount * np.concatenate([[1.0], benchmark_growth])

    dates = [timestamp.date().isoformat() for timestamp in monthly.index]
    series = [
        BacktestPoint(
            date=date, portfolio=float(portfolio), benchmark=float(benchmark)
        )
        for date, portfolio, benchmark in zip(
            dates, portfolio_values, benchmark_values, strict=True
        )
    ]
    return Backtest(
        benchmark=BacktestBenchmark(ticker=BENCHMARK_TICKER, label=BENCHMARK_LABEL),
        series=series,
        total_return=float(portfolio_values[-1] / amount - 1.0),
        benchmark_total_return=float(benchmark_values[-1] / amount - 1.0),
        historical_max_drawdown=max_drawdown(portfolio_values),
    )


def correlation_matrix(sigma: FloatArray) -> CorrelationMatrix:
    """Render the shrunk covariance as a correlation heatmap payload.

    Args:
        sigma: Annualised shrunk covariance matrix.

    Returns:
        A 9x9 correlation matrix in canonical ticker order.
    """
    values = correlation_from_covariance(sigma)
    return CorrelationMatrix(
        tickers=list(TICKERS),
        values=[[float(cell) for cell in row] for row in values],
    )


def risk_contributions(contribution: FloatArray) -> list[RiskContributionItem]:
    """Pair per-asset variance contributions with their tickers.

    Args:
        contribution: Variance contributions in canonical order, summing to 1.

    Returns:
        One item per asset, in canonical order.
    """
    return [
        RiskContributionItem(ticker=ticker, contribution=float(value))
        for ticker, value in zip(TICKERS, contribution, strict=True)
    ]
