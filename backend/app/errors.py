"""Typed application errors and their public error codes (SPEC 8).

Each error carries a SNAKE_CASE `code` and a message that is safe to show a
user. The HTTP layer renders exactly these two fields plus the request id;
`str(exc)` of an unexpected exception never reaches a response body.
"""

from __future__ import annotations


class AppError(Exception):
    """Base class for failures that map to a defined error envelope.

    Attributes:
        code: SNAKE_CASE identifier rendered in `error.code`.
        message: Operator-written, user-safe sentence rendered in
            `error.message`.
        status_code: HTTP status the handler returns.
    """

    code = "INTERNAL_ERROR"
    message = "An unexpected error occurred."
    status_code = 500

    def __str__(self) -> str:
        """Return the user-safe message, so logging an AppError is never unsafe."""
        return f"{self.code}: {self.message}"


class OptimizerFailedError(AppError):
    """Every rung of the fallback ladder failed (SPEC 3.3)."""

    code = "OPTIMIZER_FAILED"
    message = "The optimizer could not produce a converged portfolio."


class ConstraintsInfeasibleError(AppError):
    """The resolved mandate has an empty feasible set.

    The startup self-test (SPEC 9.5) proves this is unreachable for all
    3 x 50 `(risk_tolerance, time_horizon)` combinations.
    """

    code = "CONSTRAINTS_INFEASIBLE"
    message = "The requested mandate has no feasible portfolio."


class MarketDataUnavailableError(AppError):
    """No tier of the market-data ladder produced a usable price matrix."""

    code = "MARKET_DATA_UNAVAILABLE"
    message = "No market data tier returned a usable price history."


class NonFiniteValueError(AppError):
    """The response sanitizer found a NaN or infinity (SPEC 9.2).

    Emitting a bare `NaN` literal is invalid JSON and crashes `JSON.parse` in
    the browser, which looks like a frontend bug. We raise instead.
    """

    code = "NON_FINITE_VALUE"
    message = "The computed response contained a non-finite number."
