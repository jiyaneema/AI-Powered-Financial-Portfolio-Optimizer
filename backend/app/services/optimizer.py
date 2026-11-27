"""The optimizer: three objectives, a fallback ladder and honest cleanup.

Which program to solve is a function of risk tolerance, and each choice is a
deliberate answer to a specific failure mode (SPEC section 3):

* **low - minimise variance.** The global minimum-variance portfolio is the
  most robust point on the frontier because it depends only on the covariance
  matrix and never on expected returns, which are the noisiest input in the
  whole problem.

* **medium - maximise Sharpe.** The tangency portfolio. Under Tobin's
  separation theorem it is the optimal *risky* portfolio for any investor who
  also has access to a risk-free asset; the investor's risk aversion then only
  decides how much cash to hold beside it.

* **high - maximise return subject to a volatility budget.** Unconstrained
  maximum return is degenerate: it puts everything into whichever asset has
  the largest estimated mean, i.e. into whichever estimate has the largest
  error. A volatility budget is how real mandates are actually written, and it
  turns a degenerate program into a well-posed one.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np

from app.schemas import ApiWarning, Strategy
from app.services.metrics import MarketModel, PortfolioMetrics, compute_metrics
from app.services.problem import (
    FEASIBILITY_TOLERANCE,
    ObjectiveFn,
    PortfolioProblem,
    Program,
    box_bounds,
    mandate_constraints,
    mandate_feasible,
    relax,
    resolve_problem,
    solve,
    starting_points,
    vol_cap_constraint,
    weights_feasible,
)
from app.universe import (
    FloatArray,
    MAX_TIME_HORIZON,
    MIN_TIME_HORIZON,
    MIN_WEIGHT,
    N_ASSETS,
    RISK_PROFILES,
    STATIC_FALLBACK_WEIGHTS,
)

LOGGER = logging.getLogger(__name__)

#: Maximum pin-and-re-solve passes performed by the cleanup pipeline.
_CLEANUP_PASSES = 3
#: Penalty returned by the Sharpe objective at a degenerate (zero-vol) point.
_DEGENERATE_PENALTY = 1e6


@dataclass(frozen=True, slots=True)
class OptimizationResult:
    """A solved, cleaned portfolio and the metrics recomputed from it.

    Attributes:
        weights: Final weights in canonical ticker order, summing to 1.
        metrics: Metrics computed from `weights`, never from the raw solve.
        problem: The mandate that was requested.
        warnings: One entry per fallback ladder rung used, plus any budget
            breach, in the order they occurred.
    """

    weights: FloatArray
    metrics: PortfolioMetrics
    problem: PortfolioProblem
    warnings: tuple[ApiWarning, ...]


def objective_for(problem: PortfolioProblem, model: MarketModel) -> ObjectiveFn:
    """Return the scalar function to minimise for a mandate's objective.

    Args:
        problem: Resolved mandate.
        model: Estimated market model.

    Returns:
        A callable suitable for SLSQP. Maximisation objectives are negated.
    """
    if problem.objective == "min_variance":
        return lambda w: float(w @ model.sigma @ w)
    if problem.objective == "max_return_vol_capped":
        return lambda w: -float(w @ model.mu)

    def negative_sharpe(weights: FloatArray) -> float:
        variance = float(weights @ model.sigma @ weights)
        if variance <= 0.0:
            return _DEGENERATE_PENALTY
        excess = float(weights @ model.mu) - model.risk_free_rate
        return -excess / float(np.sqrt(variance))

    return negative_sharpe


def _pinned_bounds(
    problem: PortfolioProblem, pinned: FloatArray | None
) -> tuple[tuple[float, float], ...]:
    """Return the per-asset box with pinned assets forced to exactly zero.

    Args:
        problem: Resolved mandate.
        pinned: Boolean mask of assets to force to zero, or None.

    Returns:
        One `(lower, upper)` pair per asset.
    """
    bounds = box_bounds(problem)
    if pinned is None:
        return bounds
    return tuple(
        (0.0, 0.0) if is_pinned else bound
        for is_pinned, bound in zip(pinned, bounds, strict=True)
    )


def _program(
    problem: PortfolioProblem, model: MarketModel, pinned: FloatArray | None = None
) -> Program:
    """Assemble the nonlinear program for a mandate.

    Args:
        problem: Resolved mandate.
        model: Estimated market model.
        pinned: Optional boolean mask of assets forced to zero, used by the
            cleanup pipeline to remove de-minimis positions without breaking
            any other bound.

    Returns:
        The program, including the volatility budget when the objective makes
        it binding.
    """
    bounds = _pinned_bounds(problem, pinned)
    constraints = mandate_constraints(problem)
    if problem.enforces_vol_cap and problem.vol_cap is not None:
        constraints = (*constraints, vol_cap_constraint(problem.vol_cap, model.sigma))
    return Program(
        objective=objective_for(problem, model), bounds=bounds, constraints=constraints
    )


def _multistart(problem: PortfolioProblem, model: MarketModel) -> tuple[FloatArray | None, int]:
    """Solve from each restart point until one converges to a feasible point.

    Args:
        problem: Resolved mandate.
        model: Estimated market model.

    Returns:
        A `(weights, attempt_index)` pair; `weights` is None when every
        restart failed.
    """
    program = _program(problem, model)
    for attempt, start in enumerate(starting_points(problem)):
        candidate = solve(program, start)
        if candidate is not None and weights_feasible(candidate, problem):
            return candidate, attempt
    return None, -1


def solve_mandate(problem: PortfolioProblem, model: MarketModel) -> FloatArray | None:
    """Solve a mandate with restarts but without the ladder or any warnings.

    Used by the analytics layer to locate the endpoints of the efficient
    frontier under exactly the bounds the user's profile received.

    Args:
        problem: Resolved mandate.
        model: Estimated market model.

    Returns:
        Feasible converged weights, or None if every restart failed.
    """
    weights, _ = _multistart(problem, model)
    return weights


def _renormalize(weights: FloatArray) -> FloatArray:
    """Clip negatives and rescale so the weights sum to exactly 1.

    Args:
        weights: Raw weights.

    Returns:
        Non-negative weights summing to 1, falling back to equal weight if the
        input sums to zero.
    """
    clipped = np.clip(weights, 0.0, None)
    total = float(clipped.sum())
    if total <= 0.0:
        return np.full(N_ASSETS, 1.0 / N_ASSETS)
    return clipped / total


def _nearest_feasible(
    weights: FloatArray, problem: PortfolioProblem, pinned: FloatArray
) -> FloatArray | None:
    """Project a weight vector onto the mandate's feasible set.

    Insurance for the one way renormalisation can misbehave: dropping a
    de-minimis position scales every surviving weight up, which could push a
    weight that was sitting exactly on `per_asset_max` a hair over it.

    Args:
        weights: Infeasible candidate.
        problem: Resolved mandate.
        pinned: Mask of assets that must stay at zero.

    Returns:
        The closest feasible vector in Euclidean distance, or None if the
        projection itself did not converge.
    """
    program = Program(
        objective=lambda w: float(np.sum((w - weights) ** 2)),
        bounds=_pinned_bounds(problem, pinned),
        constraints=mandate_constraints(problem),
    )
    projected = solve(program, _renormalize(weights))
    if projected is None or not weights_feasible(projected, problem):
        return None
    return projected


def cleanup_weights(
    weights: FloatArray, problem: PortfolioProblem, model: MarketModel
) -> FloatArray:
    """Remove de-minimis positions and restore full investment (SPEC 3.4).

    A 0.3% position is noise: it survives rounding as a few dollars, clutters
    the allocation table, and is not a decision anyone made. Zeroing it,
    however, frees weight that has to go somewhere, and naive renormalisation
    can push a binding per-ticker cap over its limit. So each pass pins the
    dust at zero and **re-solves the same program**, which keeps the result
    both optimal and inside every bound.

    The caller must still recompute metrics from the returned weights - that is
    step 4 of SPEC 3.4, and skipping it would mean displaying a Sharpe ratio
    belonging to a portfolio nobody holds.

    Cleanup is cosmetic; feasibility is not. If no pass can produce a vector
    that is both dust-free and inside the mandate, the original weights are
    returned untouched - a tidy portfolio that breaks its own stated bounds
    would be a worse answer than an untidy one that honours them.

    Args:
        weights: Raw solver output.
        problem: Resolved mandate.
        model: Estimated market model.

    Returns:
        Cleaned weights summing to exactly 1.
    """
    original = _renormalize(weights)
    current = original
    pinned = np.zeros(N_ASSETS, dtype=bool)
    for _ in range(_CLEANUP_PASSES):
        dust = (current > 0.0) & (current < MIN_WEIGHT)
        if not dust.any():
            break
        pinned |= dust
        current = _renormalize(np.where(pinned, 0.0, current))
        resolved = solve(_program(problem, model, pinned), current)
        if resolved is not None and weights_feasible(resolved, problem):
            current = _renormalize(resolved)
    current = _renormalize(np.where(current < MIN_WEIGHT, 0.0, current))
    if weights_feasible(current, problem):
        return current
    projected = _nearest_feasible(current, problem, pinned)
    if projected is not None:
        return _renormalize(projected)
    LOGGER.warning("weight cleanup could not stay feasible; keeping the raw solution")
    return original


def _ladder_warning(code: str, message: str) -> ApiWarning:
    """Build the `warning`-severity notice emitted by a fallback rung."""
    return ApiWarning(code=code, severity="warning", message=message)


def optimize(problem: PortfolioProblem, model: MarketModel) -> OptimizationResult:
    """Solve a mandate, walking the fallback ladder if necessary (SPEC 3.3).

    The ladder never returns unconverged weights. Rung 1 retries from three
    different starting points; rung 2 relaxes every soft bound by 5%; rung 3
    falls back to the profile's static strategic weights. Each rung that is
    used names itself in `warnings`.

    Args:
        problem: Resolved mandate.
        model: Estimated market model.

    Returns:
        The cleaned portfolio with metrics recomputed from the cleaned weights.
    """
    warnings: list[ApiWarning] = []
    active = problem
    weights, attempt = _multistart(problem, model)
    if weights is not None and attempt > 0:
        warnings.append(
            _ladder_warning(
                "OPTIMIZER_RESTARTED",
                f"The first solve did not converge; restart {attempt + 1} of 3 "
                f"produced the portfolio shown.",
            )
        )

    if weights is None:
        relaxed = relax(problem)
        weights, _ = _multistart(relaxed, model)
        if weights is not None:
            active = relaxed
            warnings.append(
                _ladder_warning(
                    "OPTIMIZER_CONSTRAINTS_RELAXED",
                    "No portfolio satisfied the mandate exactly, so every bound was "
                    "relaxed by 5%. The reported bounds are the requested ones.",
                )
            )

    if weights is None:
        weights = STATIC_FALLBACK_WEIGHTS[problem.risk_tolerance]
        warnings.append(
            _ladder_warning(
                "OPTIMIZER_STATIC_FALLBACK",
                "The optimizer did not converge, so this profile's static strategic "
                "weights are shown instead of an optimised portfolio.",
            )
        )
        LOGGER.warning("static fallback used for %s", problem.risk_tolerance)

    cleaned = cleanup_weights(weights, active, model)
    metrics = compute_metrics(cleaned, model)

    breach = _volatility_breach(metrics, problem)
    if breach is not None:
        warnings.append(breach)
    return OptimizationResult(cleaned, metrics, problem, tuple(warnings))


def _volatility_breach(
    metrics: PortfolioMetrics, problem: PortfolioProblem
) -> ApiWarning | None:
    """Report a portfolio that ended up above its profile's volatility number.

    The two cases are genuinely different and are reported differently. For
    `max_return_vol_capped` the number is a hard budget the solver enforced, so
    exceeding it is a real problem and gets `warning` severity. For
    `min_variance` the number is a reference level, not a constraint: the
    global minimum-variance portfolio is by definition the least volatile
    portfolio the mandate permits, so if it sits above the reference there is
    no feasible alternative and the honest severity is `info`.

    Args:
        metrics: Metrics of the final portfolio.
        problem: Resolved mandate.

    Returns:
        The notice to append, or None when the portfolio is inside its number.
    """
    if problem.vol_cap is None:
        return None
    if metrics.annual_volatility - problem.vol_cap <= FEASIBILITY_TOLERANCE:
        return None
    observed = f"{metrics.annual_volatility:.1%}"
    target = f"{problem.vol_cap:.1%}"
    if problem.enforces_vol_cap:
        return ApiWarning(
            code="VOLATILITY_BUDGET_EXCEEDED",
            severity="warning",
            message=(
                f"The portfolio's {observed} volatility is above this profile's "
                f"{target} budget, which no feasible portfolio could meet."
            ),
        )
    return ApiWarning(
        code="VOLATILITY_TARGET_UNREACHABLE",
        severity="info",
        message=(
            f"This profile targets {target} annual volatility, but the least "
            f"volatile portfolio its bounds allow is {observed}. No feasible "
            f"portfolio in this universe is quieter."
        ),
    )


def build_strategy(problem: PortfolioProblem) -> Strategy:
    """Render the resolved mandate as the public `strategy` payload.

    Args:
        problem: Resolved mandate.

    Returns:
        The `strategy` object, reporting the bounds that were requested and
        enforced.
    """
    return Strategy(
        objective=problem.objective,
        equity_floor=problem.equity_floor,
        equity_cap=problem.equity_cap,
        per_asset_max=problem.per_asset_max,
        alts_cap=problem.alts_cap,
        vol_cap=problem.vol_cap,
        horizon_bucket=problem.horizon_bucket,
    )


def check_feasibility() -> tuple[str, ...]:
    """Prove every reachable mandate has a non-empty feasible set (SPEC 9.5).

    Runs at startup over all 3 x 50 `(risk_tolerance, time_horizon)`
    combinations, which is what makes a `CONSTRAINTS_INFEASIBLE` response
    unreachable in practice rather than merely unlikely.

    Returns:
        One human-readable message per failing combination; empty when every
        mandate is feasible and every tilted band satisfies `floor <= cap`.
    """
    failures: list[str] = []
    for risk_tolerance in RISK_PROFILES:
        for horizon in range(MIN_TIME_HORIZON, MAX_TIME_HORIZON + 1):
            resolved = resolve_problem(risk_tolerance, horizon)
            if resolved.equity_floor > resolved.equity_cap:
                failures.append(
                    f"{risk_tolerance}/{horizon}y: equity floor "
                    f"{resolved.equity_floor:.2f} exceeds cap {resolved.equity_cap:.2f}"
                )
            if not mandate_feasible(resolved):
                failures.append(f"{risk_tolerance}/{horizon}y: feasible set is empty")
    return tuple(failures)
