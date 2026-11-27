"""Mandate resolution, the feasible set, and the SLSQP driver.

This module turns `(risk_tolerance, time_horizon)` into a concrete feasible
set, proves that set is non-empty, and runs `scipy.optimize.minimize` against
it. It knows nothing about which objective is being optimised - that is
`optimizer.py` - so the frontier sweep and the user's own solve share exactly
the same bounds, which is what makes the two comparable (SPEC 6).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Callable, Final, Mapping, Sequence

import numpy as np
from scipy.optimize import minimize

from app.universe import (
    ALTS_CAP,
    ALTS_INDICES,
    BONDS_INDICES,
    CONSTRAINT_RELAXATION,
    EQUITY_INDICES,
    FloatArray,
    HorizonBucket,
    N_ASSETS,
    Objective,
    PRIOR_WEIGHTS,
    RISK_PROFILES,
    RiskTolerance,
    horizon_tilt,
)

ObjectiveFn = Callable[[FloatArray], float]
Constraint = Mapping[str, object]

#: SLSQP settings. The tolerance is tight because weights are reported to four
#: decimals and the metrics are recomputed from them.
_MAX_ITERATIONS: Final[int] = 400
_TOLERANCE: Final[float] = 1e-10
#: Tolerance used when asserting that a solution satisfies the mandate.
FEASIBILITY_TOLERANCE: Final[float] = 1e-7
#: Seed for the Dirichlet restart, so the fallback ladder is deterministic.
_RESTART_SEED: Final[int] = 8_675_309


@dataclass(frozen=True, slots=True)
class PortfolioProblem:
    """A fully resolved mandate: the feasible set the optimizer must respect.

    Attributes:
        risk_tolerance: The profile this mandate was resolved from.
        objective: Which program to solve.
        equity_floor: Minimum combined EQUITY sleeve weight, post-tilt.
        equity_cap: Maximum combined EQUITY sleeve weight, post-tilt.
        per_asset_max: Maximum weight of any one ticker.
        alts_cap: Maximum combined ALTS sleeve weight.
        vol_cap: Annualised volatility budget, or None.
        horizon_bucket: Label of the tilt bucket that produced these bounds.
    """

    risk_tolerance: RiskTolerance
    objective: Objective
    equity_floor: float
    equity_cap: float
    per_asset_max: float
    alts_cap: float
    vol_cap: float | None
    horizon_bucket: HorizonBucket

    @property
    def enforces_vol_cap(self) -> bool:
        """Whether the volatility budget is a hard constraint for this problem.

        It is hard only for the `max_return_vol_capped` objective, where the
        budget *is* the mandate. For `min_variance` the objective already
        minimises volatility, so adding the same quantity as a constraint can
        only make a feasible problem infeasible; the budget is reported and
        checked afterwards instead.
        """
        return self.objective == "max_return_vol_capped" and self.vol_cap is not None


@dataclass(frozen=True, slots=True)
class Program:
    """One concrete nonlinear program handed to SLSQP.

    Attributes:
        objective: Scalar function to minimise.
        bounds: Per-asset `(lower, upper)` box.
        constraints: SLSQP constraint dictionaries.
    """

    objective: ObjectiveFn
    bounds: tuple[tuple[float, float], ...]
    constraints: tuple[Constraint, ...]


def resolve_problem(risk_tolerance: RiskTolerance, time_horizon: int) -> PortfolioProblem:
    """Apply the horizon tilt to a risk profile's baseline bounds (SPEC 3.2).

    Both the equity floor and the equity cap move with the horizon, each is
    clamped to [0, 1], and the floor is then pulled down to the cap so the band
    can never invert.

    Args:
        risk_tolerance: Requested risk profile.
        time_horizon: Horizon in whole years.

    Returns:
        The resolved mandate.
    """
    profile = RISK_PROFILES[risk_tolerance]
    tilt = horizon_tilt(time_horizon)
    cap = float(np.clip(profile.equity_cap + tilt.cap_delta, 0.0, 1.0))
    floor = float(np.clip(profile.equity_floor + tilt.floor_delta, 0.0, 1.0))
    vol_cap = None if profile.vol_cap is None else profile.vol_cap * tilt.vol_multiplier
    return PortfolioProblem(
        risk_tolerance=risk_tolerance,
        objective=profile.objective,
        equity_floor=min(floor, cap),
        equity_cap=cap,
        per_asset_max=profile.per_asset_max,
        alts_cap=ALTS_CAP,
        vol_cap=vol_cap,
        horizon_bucket=tilt.bucket,
    )


def relax(problem: PortfolioProblem) -> PortfolioProblem:
    """Widen every soft bound by 5% for fallback ladder rung 2 (SPEC 3.3).

    Args:
        problem: The mandate that failed to solve.

    Returns:
        A mandate with the equity band, per-ticker cap, ALTS cap and volatility
        budget each relaxed by `CONSTRAINT_RELAXATION`.
    """
    slack = 1.0 + CONSTRAINT_RELAXATION
    return replace(
        problem,
        equity_floor=problem.equity_floor * (1.0 - CONSTRAINT_RELAXATION),
        equity_cap=min(1.0, problem.equity_cap * slack),
        per_asset_max=min(1.0, problem.per_asset_max * slack),
        alts_cap=min(1.0, problem.alts_cap * slack),
        vol_cap=None if problem.vol_cap is None else problem.vol_cap * slack,
    )


def mandate_feasible(problem: PortfolioProblem) -> bool:
    """Prove the linear part of the feasible set is non-empty, analytically.

    With a long-only budget constraint the question reduces to reachability:
    the EQUITY sleeve can hold at most `min(5 * per_asset_max, equity_cap)`,
    BONDS at most `2 * per_asset_max`, ALTS at most
    `min(2 * per_asset_max, alts_cap)`. A feasible portfolio exists when the
    floor is reachable and the three sleeve maxima can together reach 1.0.

    Args:
        problem: Resolved mandate.

    Returns:
        True when a long-only, fully invested portfolio satisfying every bound
        exists. The volatility budget is excluded because it depends on the
        covariance estimate, not on the mandate.
    """
    if problem.equity_floor > problem.equity_cap:
        return False
    equity_reachable = min(len(EQUITY_INDICES) * problem.per_asset_max, problem.equity_cap)
    if problem.equity_floor > equity_reachable:
        return False
    bonds_reachable = len(BONDS_INDICES) * problem.per_asset_max
    alts_reachable = min(len(ALTS_INDICES) * problem.per_asset_max, problem.alts_cap)
    return equity_reachable + bonds_reachable + alts_reachable >= 1.0


def box_bounds(problem: PortfolioProblem) -> tuple[tuple[float, float], ...]:
    """Return the long-only per-asset box for a mandate.

    Args:
        problem: Resolved mandate.

    Returns:
        One `(0.0, per_asset_max)` pair per asset.
    """
    return tuple((0.0, problem.per_asset_max) for _ in range(N_ASSETS))


def _sleeve_sum(weights: FloatArray, indices: Sequence[int]) -> float:
    """Return the combined weight of one sleeve."""
    return float(np.sum(weights[list(indices)]))


def mandate_constraints(problem: PortfolioProblem) -> tuple[Constraint, ...]:
    """Build the budget and sleeve constraints for a mandate.

    Args:
        problem: Resolved mandate.

    Returns:
        SLSQP constraint dictionaries: one equality for full investment, and
        inequalities for the equity floor, the equity cap and the ALTS cap.
    """
    return (
        {"type": "eq", "fun": lambda w: float(np.sum(w)) - 1.0},
        {
            "type": "ineq",
            "fun": lambda w: _sleeve_sum(w, EQUITY_INDICES) - problem.equity_floor,
        },
        {
            "type": "ineq",
            "fun": lambda w: problem.equity_cap - _sleeve_sum(w, EQUITY_INDICES),
        },
        {
            "type": "ineq",
            "fun": lambda w: problem.alts_cap - _sleeve_sum(w, ALTS_INDICES),
        },
    )


def vol_cap_constraint(vol_cap: float, sigma: FloatArray) -> Constraint:
    """Build the volatility-budget inequality `sigma_p <= vol_cap`.

    Args:
        vol_cap: Annualised volatility budget.
        sigma: Annualised covariance matrix.

    Returns:
        An SLSQP inequality constraint.
    """
    return {
        "type": "ineq",
        "fun": lambda w: vol_cap - float(np.sqrt(max(float(w @ sigma @ w), 0.0))),
    }


def target_return_constraint(mu: FloatArray, target: float) -> Constraint:
    """Build the frontier sweep's `w' mu >= target` inequality.

    An inequality rather than an equality keeps the program feasible at every
    target between the minimum-variance return and the maximum achievable
    return, and the minimum-variance objective makes it bind anyway.

    Args:
        mu: Expected annual returns.
        target: Required expected return.

    Returns:
        An SLSQP inequality constraint.
    """
    return {"type": "ineq", "fun": lambda w: float(w @ mu) - target}


def weights_feasible(
    weights: FloatArray,
    problem: PortfolioProblem,
    tolerance: float = FEASIBILITY_TOLERANCE,
) -> bool:
    """Check a weight vector against every bound of a mandate.

    Args:
        weights: Candidate weights.
        problem: Resolved mandate.
        tolerance: Absolute slack allowed on each bound.

    Returns:
        True when the weights are long-only, fully invested, and inside the
        per-asset box and both sleeve bands. The volatility budget is checked
        separately, since it is only binding for one objective.
    """
    if not np.all(np.isfinite(weights)):
        return False
    if weights.min() < -tolerance:
        return False
    if weights.max() > problem.per_asset_max + tolerance:
        return False
    if abs(float(np.sum(weights)) - 1.0) > tolerance:
        return False
    equity = _sleeve_sum(weights, EQUITY_INDICES)
    if equity < problem.equity_floor - tolerance:
        return False
    if equity > problem.equity_cap + tolerance:
        return False
    return _sleeve_sum(weights, ALTS_INDICES) <= problem.alts_cap + tolerance


def starting_points(problem: PortfolioProblem) -> tuple[FloatArray, ...]:
    """Return the three restart points of fallback ladder rung 1 (SPEC 3.3).

    Args:
        problem: Resolved mandate, used to clip the prior into the box.

    Returns:
        The market prior projected into the box, the equal-weight portfolio,
        and one seeded Dirichlet draw. The draw is seeded so two identical
        requests always take the same path through the ladder.
    """
    projected = np.clip(PRIOR_WEIGHTS, 0.0, problem.per_asset_max)
    projected = projected / projected.sum()
    equal = np.full(N_ASSETS, 1.0 / N_ASSETS)
    random = np.random.default_rng(_RESTART_SEED).dirichlet(np.ones(N_ASSETS))
    return projected, equal, random


def solve(program: Program, start: FloatArray) -> FloatArray | None:
    """Run SLSQP once and return the solution only if it converged.

    Unconverged weights are never returned: SPEC 3.3 requires the fallback
    ladder to take over instead.

    Args:
        program: The nonlinear program to solve.
        start: Initial weight vector.

    Returns:
        The solved weights, or None if SLSQP did not converge or produced a
        non-finite vector.
    """
    result = minimize(
        program.objective,
        start,
        method="SLSQP",
        bounds=program.bounds,
        constraints=list(program.constraints),
        options={"maxiter": _MAX_ITERATIONS, "ftol": _TOLERANCE},
    )
    if not result.success:
        return None
    weights = np.asarray(result.x, dtype=np.float64)
    return weights if np.all(np.isfinite(weights)) else None
