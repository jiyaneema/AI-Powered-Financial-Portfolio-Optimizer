"""Request pipeline: data -> estimation -> optimization -> analytics -> payload.

Keeping assembly in one place makes the dependency order visible and keeps the
HTTP layer free of finance. The order below is not arbitrary - the metrics are
computed from the cleaned weights (SPEC 3.4 step 4) before anything is
rounded, and every analytics payload is derived from those same weights.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from app.config import Settings
from app.errors import ConstraintsInfeasibleError
from app.schemas import (
    AllocationItem,
    ApiWarning,
    Explanation,
    Metrics,
    OptimizeRequest,
    OptimizeResponse,
    UniverseAsset,
)
from app.services import analytics, explainer
from app.services.estimators import daily_returns, expected_returns, ledoit_wolf_covariance
from app.services.market_data import load_market_data
from app.services.metrics import MarketModel
from app.services.optimizer import build_strategy, optimize
from app.services.problem import mandate_feasible, resolve_problem
from app.services.rounding import round_allocation
from app.universe import ASSETS, TICKERS

LOGGER = logging.getLogger(__name__)


def _universe_payload() -> list[UniverseAsset]:
    """Render the fixed universe for the response.

    Returns:
        One entry per asset, in canonical order.
    """
    return [
        UniverseAsset(ticker=a.ticker, name=a.name, asset_class=a.asset_class)
        for a in ASSETS
    ]


def run_optimize(
    inputs: OptimizeRequest, request_id: str, settings: Settings
) -> OptimizeResponse:
    """Run the full optimization pipeline for one request.

    Args:
        inputs: Validated investor mandate.
        request_id: Correlation id echoed in the response and the logs.
        settings: Process settings.

    Returns:
        The complete response payload.

    Raises:
        ConstraintsInfeasibleError: If the resolved mandate has an empty
            feasible set. The startup self-test makes this unreachable.
    """
    market = load_market_data(settings)
    returns = daily_returns(market.prices)
    covariance = ledoit_wolf_covariance(returns)
    expectations = expected_returns(covariance.sigma, returns, market.risk_free_rate)
    model = MarketModel(
        sigma=covariance.sigma,
        mu=expectations.mu,
        risk_free_rate=market.risk_free_rate,
    )

    problem = resolve_problem(inputs.risk_tolerance, inputs.time_horizon)
    if not mandate_feasible(problem):
        raise ConstraintsInfeasibleError
    solved = optimize(problem, model)

    rounded = round_allocation(solved.weights, inputs.amount)
    allocation = [
        AllocationItem(
            ticker=asset.ticker,
            name=asset.name,
            asset_class=asset.asset_class,
            weight=float(weight),
            weight_pct=percent,
            amount=dollars,
        )
        for asset, weight, percent, dollars in zip(
            ASSETS, solved.weights, rounded.weight_pct, rounded.amounts, strict=True
        )
    ]

    metrics = Metrics(
        expected_annual_return=solved.metrics.expected_annual_return,
        annual_volatility=solved.metrics.annual_volatility,
        sharpe_ratio=solved.metrics.sharpe_ratio,
        risk_free_rate=market.risk_free_rate,
        risk_free_rate_source=market.risk_free_rate_source,
        diversification_score=solved.metrics.diversification_score,
        effective_holdings=solved.metrics.effective_holdings,
    )

    frontier, approximated = analytics.efficient_frontier(problem, model)
    warnings: list[ApiWarning] = [*market.warnings, *solved.warnings]
    if approximated:
        warnings.append(
            ApiWarning(
                code="FRONTIER_APPROXIMATED",
                severity="info",
                message=(
                    "Some efficient-frontier points could not be solved exactly and "
                    "were interpolated between the two endpoints."
                ),
            )
        )

    explanation = explainer.explain(
        explainer.ExplanationContext(
            inputs=inputs, allocation=allocation, metrics=metrics
        ),
        settings,
    )
    LOGGER.info(
        "optimized request_id=%s source=%s objective=%s vol=%.4f sharpe=%.3f "
        "explanation=%s",
        request_id,
        market.data_source,
        problem.objective,
        metrics.annual_volatility,
        metrics.sharpe_ratio,
        explanation.reason or "ok",
    )

    return OptimizeResponse(
        request_id=request_id,
        generated_at=datetime.now(tz=UTC),
        inputs=inputs,
        data_source=market.data_source,
        data_window=market.data_window,
        disclaimer=market.disclaimer,
        warnings=warnings,
        tickers=list(TICKERS),
        universe=_universe_payload(),
        allocation=allocation,
        strategy=build_strategy(problem),
        metrics=metrics,
        efficient_frontier=frontier,
        optimal_point=analytics.frontier_point(solved.weights, model),
        monte_carlo=analytics.monte_carlo(
            inputs, solved.metrics, settings.monte_carlo_simulations
        ),
        backtest=analytics.backtest(market.prices, solved.weights, inputs.amount),
        correlation_matrix=analytics.correlation_matrix(covariance.sigma),
        risk_contribution=analytics.risk_contributions(solved.metrics.risk_contribution),
        explanation=explanation,
    )


def run_explain(request: explainer.ExplanationContext, settings: Settings) -> Explanation:
    """Generate an explanation for an already-computed portfolio.

    Args:
        request: Inputs, allocation and metrics supplied by the UI.
        settings: Process settings.

    Returns:
        The explanation, cached when one was already produced for these
        numbers.
    """
    return explainer.explain(request, settings)
