"""FastAPI application: the three endpoints of SPEC 7 and the SPEC 8 taxonomy.

The governing rule of this service is that an HTTP 200 means the numbers in
`allocation` and `metrics` are internally consistent and were produced by the
optimizer from the stated `data_source`. It means nothing else. Degradations
are reported, never hidden; unexpected failures return a generic 500 with a
request id and never leak `str(exc)`.
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from math import isfinite
from typing import Final

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import Settings, get_settings
from app.errors import AppError, NonFiniteValueError
from app.schemas import (
    ErrorDetail,
    ErrorEnvelope,
    ExplainRequest,
    ExplainResponse,
    HealthResponse,
    OptimizeRequest,
    OptimizeResponse,
)
from app.services import explainer, pipeline
from app.services.market_data import market_data_mode
from app.services.optimizer import check_feasibility
from app.services.price_sources import cache_entry_count, snapshot_as_of

LOGGER = logging.getLogger("app")

_REQUEST_ID_HEADER: Final[str] = "X-Request-ID"
_API_PREFIX: Final[str] = "/api/v1"


_BASE_RECORD_FACTORY = logging.getLogRecordFactory()


def _record_factory(*args: object, **kwargs: object) -> logging.LogRecord:
    """Attach a default `request_id` so the log format never raises.

    Args:
        *args: Positional arguments forwarded to the wrapped factory.
        **kwargs: Keyword arguments forwarded to the wrapped factory.

    Returns:
        A record that always carries a `request_id` attribute.
    """
    record = _BASE_RECORD_FACTORY(*args, **kwargs)
    if not hasattr(record, "request_id"):
        record.request_id = "-"
    return record


def _configure_logging(settings: Settings) -> None:
    """Configure structured root logging once, at startup.

    Args:
        settings: Process settings supplying the level.
    """
    logging.setLogRecordFactory(_record_factory)
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format=(
            "%(asctime)s %(levelname)s %(name)s "
            "request_id=%(request_id)s %(message)s"
        ),
        force=True,
    )


def ensure_finite(payload: object, path: str = "$") -> None:
    """Walk a response payload and reject any non-finite number (SPEC 9.2).

    A numpy `NaN` serialises to the bare literal `NaN`, which is invalid JSON
    and crashes `JSON.parse` in the browser - where it looks like a frontend
    bug. Pydantic has already coerced numpy scalars to Python floats by this
    point, so all that remains is to refuse to emit a value that cannot be
    parsed.

    Args:
        payload: Any nested structure of dicts, lists and scalars.
        path: Dotted location used in the log message.

    Raises:
        NonFiniteValueError: If a float in the payload is NaN or infinite.
    """
    if isinstance(payload, float):
        if not isfinite(payload):
            LOGGER.error("non-finite value at %s", path)
            raise NonFiniteValueError
        return
    if isinstance(payload, dict):
        for key, value in payload.items():
            ensure_finite(value, f"{path}.{key}")
        return
    if isinstance(payload, (list, tuple)):
        for index, value in enumerate(payload):
            ensure_finite(value, f"{path}[{index}]")


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Run the startup self-test and warm the LLM client (SPEC 9.5).

    Args:
        application: The FastAPI application being started.

    Yields:
        None, once the service is proven ready.

    Raises:
        RuntimeError: If any of the 3 x 50 `(risk_tolerance, time_horizon)`
            mandates is infeasible. Failing to boot is the correct response: a
            `CONSTRAINTS_INFEASIBLE` reply must be unreachable in production,
            not merely unlikely.
    """
    settings = get_settings()
    _configure_logging(settings)
    failures = check_feasibility()
    if failures:
        for failure in failures:
            LOGGER.error("startup self-test failure: %s", failure)
        raise RuntimeError(f"{len(failures)} mandate(s) are infeasible")
    explainer.init_client(settings)
    LOGGER.info(
        "startup self-test passed; llm_configured=%s cors_origins=%s",
        settings.llm_configured,
        ",".join(settings.cors_origins),
    )
    yield
    LOGGER.info("shutting down")


app = FastAPI(
    title="Portfolio Optimizer",
    version="1.0",
    summary="Mean-variance portfolio optimization with honest degradation.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
    expose_headers=[_REQUEST_ID_HEADER],
)


@app.middleware("http")
async def attach_request_id(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Give every request a correlation id, in state, logs and the response.

    Args:
        request: Incoming request.
        call_next: Downstream handler.

    Returns:
        The downstream response with the request id header attached.
    """
    request_id = request.headers.get(_REQUEST_ID_HEADER) or str(uuid.uuid4())
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers[_REQUEST_ID_HEADER] = request_id
    return response


def _request_id(request: Request) -> str:
    """Return the correlation id for a request, generating one if absent."""
    existing = getattr(request.state, "request_id", None)
    return existing if isinstance(existing, str) else str(uuid.uuid4())


def _envelope(code: str, message: str, request_id: str, status: int) -> JSONResponse:
    """Render the SPEC 8 error envelope.

    Args:
        code: SNAKE_CASE error code.
        message: User-safe message.
        request_id: Correlation id.
        status: HTTP status code.

    Returns:
        The JSON response.
    """
    envelope = ErrorEnvelope(
        error=ErrorDetail(code=code, message=message, details=None, request_id=request_id)
    )
    return JSONResponse(status_code=status, content=envelope.model_dump(mode="json"))


def _jsonable(value: object) -> object:
    """Coerce Pydantic error context into something JSON-serialisable.

    Pydantic attaches the original exception object to some validation errors,
    and FastAPI attaches the raw request body, neither of which is
    serialisable.

    Args:
        value: Any nested error structure.

    Returns:
        The same structure with unserialisable leaves replaced by their `str`.
    """
    if isinstance(value, list):
        return [_jsonable(item) for item in value]
    if isinstance(value, dict):
        return {key: _jsonable(item) for key, item in value.items()}
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


@app.exception_handler(RequestValidationError)
async def handle_validation_error(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Return 400 for malformed JSON and the default 422 for schema failures.

    SPEC 8 separates the two: a body that is not JSON at all never reached the
    schema, so it is a 400 with an error envelope, while a well-formed body
    that violates the schema keeps FastAPI's default 422 shape the frontend
    already understands.

    Args:
        request: Incoming request.
        exc: The validation error raised by FastAPI.

    Returns:
        A 400 envelope or a 422 `{"detail": [...]}` body.
    """
    errors = exc.errors()
    if any(error.get("type") == "json_invalid" for error in errors):
        return _envelope(
            "MALFORMED_JSON",
            "The request body is not valid JSON.",
            _request_id(request),
            400,
        )
    return JSONResponse(status_code=422, content={"detail": _jsonable(errors)})


@app.exception_handler(AppError)
async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
    """Render a known application failure as its declared envelope.

    Args:
        request: Incoming request.
        exc: The typed application error.

    Returns:
        The error envelope with the error's own code and status.
    """
    request_id = _request_id(request)
    LOGGER.error("%s", exc, extra={"request_id": request_id})
    return _envelope(exc.code, exc.message, request_id, exc.status_code)


@app.exception_handler(Exception)
async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    """Return a generic 500 that never leaks the exception text.

    The traceback goes to the logs, correlated by request id; the client gets a
    code, a sentence and that id.

    Args:
        request: Incoming request.
        exc: The unhandled exception.

    Returns:
        A generic `INTERNAL_ERROR` envelope.
    """
    request_id = _request_id(request)
    LOGGER.exception("unhandled error", extra={"request_id": request_id})
    return _envelope(
        "INTERNAL_ERROR",
        "An unexpected error occurred. Quote the request id when reporting it.",
        request_id,
        500,
    )


@app.post(f"{_API_PREFIX}/optimize", response_model=OptimizeResponse)
def optimize_portfolio(payload: OptimizeRequest, request: Request) -> OptimizeResponse:
    """Optimize a portfolio for one investor mandate.

    Args:
        payload: Validated investor mandate.
        request: Incoming request, for the correlation id.

    Returns:
        The full optimizer response, verified free of non-finite numbers.
    """
    request_id = _request_id(request)
    response = pipeline.run_optimize(payload, request_id, get_settings())
    ensure_finite(response.model_dump(mode="python"))
    return response


@app.post(f"{_API_PREFIX}/explain", response_model=ExplainResponse)
def explain_portfolio(payload: ExplainRequest, request: Request) -> ExplainResponse:
    """Re-generate the explanation for an already-computed portfolio.

    Stateless by design, so the UI can retry a timed-out explanation without
    paying for another optimization.

    Args:
        payload: Inputs, allocation and metrics from a previous response.
        request: Incoming request, for the correlation id.

    Returns:
        The explanation, or a degraded payload naming why it is unavailable.
    """
    context = explainer.ExplanationContext(
        inputs=payload.inputs, allocation=payload.allocation, metrics=payload.metrics
    )
    return ExplainResponse(
        request_id=_request_id(request),
        generated_at=datetime.now(tz=UTC),
        explanation=pipeline.run_explain(context, get_settings()),
    )


@app.get(f"{_API_PREFIX}/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Report which degradation tiers are currently available.

    Returns:
        Whether live market data is reachable, whether an LLM key is
        configured, how many price matrices are cached, and the as-of date of
        the committed snapshot.
    """
    settings = get_settings()
    return HealthResponse(
        status="ok",
        market_data=market_data_mode(),
        llm_configured=settings.llm_configured,
        cache_entries=cache_entry_count(),
        snapshot_as_of=snapshot_as_of(),
    )
