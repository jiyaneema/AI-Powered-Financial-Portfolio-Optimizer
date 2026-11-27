"""Shared fixtures.

The whole suite runs on the deterministic synthetic market so it needs no
network and no API key, which is exactly the configuration the service must
survive. Tests that specifically exercise a different tier reach for it
directly instead of mutating global state.
"""

from __future__ import annotations

import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.schemas import OptimizeRequest
from app.services.estimators import daily_returns, expected_returns, ledoit_wolf_covariance
from app.services.metrics import MarketModel
from app.services.synthetic import synthetic_prices

_PROFILES = ("low", "medium", "high")


@pytest.fixture(scope="session", autouse=True)
def configured_environment() -> Iterator[None]:
    """Pin the environment to offline, key-less, fast-simulation defaults.

    Yields:
        None, with the settings cache cleared on both sides so the process
        environment of the test runner cannot leak in or out.
    """
    os.environ["FORCE_SYNTHETIC_DATA"] = "true"
    os.environ["GOOGLE_API_KEY"] = ""
    os.environ["MONTE_CARLO_SIMULATIONS"] = "2000"
    os.environ["LOG_LEVEL"] = "WARNING"
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture(scope="session")
def settings(configured_environment: None) -> Settings:
    """Return the settings the suite runs against."""
    return get_settings()


@pytest.fixture(scope="session")
def client(settings: Settings) -> Iterator[TestClient]:
    """Return a client whose context manager runs the startup self-test.

    Yields:
        A `TestClient` bound to the real application, so entering the context
        exercises SPEC 9.5 feasibility checking on every test run.
    """
    from app.main import app

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="session")
def market(settings: Settings) -> MarketModel:
    """Return an estimated market model built from synthetic prices."""
    prices = synthetic_prices(settings.market_data_lookback_years)
    returns = daily_returns(prices)
    covariance = ledoit_wolf_covariance(returns)
    expectations = expected_returns(covariance.sigma, returns, settings.risk_free_rate)
    return MarketModel(
        sigma=covariance.sigma,
        mu=expectations.mu,
        risk_free_rate=settings.risk_free_rate,
    )


def optimize_payload(risk_tolerance: str, amount: float = 10_000.0) -> dict[str, object]:
    """Build a valid request body.

    Args:
        risk_tolerance: One of `low`, `medium`, `high`.
        amount: Investment amount in dollars.

    Returns:
        A JSON-ready request body.
    """
    return {
        "amount": amount,
        "time_horizon": 10,
        "risk_tolerance": risk_tolerance,
        "goal": "Retirement",
    }


@pytest.fixture(scope="session")
def profile_responses(client: TestClient) -> dict[str, dict[str, object]]:
    """Optimize once per risk profile and share the parsed bodies.

    Returns:
        A mapping from risk profile to response body.
    """
    bodies: dict[str, dict[str, object]] = {}
    for profile in _PROFILES:
        response = client.post("/api/v1/optimize", json=optimize_payload(profile))
        assert response.status_code == 200, response.text
        bodies[profile] = response.json()
    return bodies


@pytest.fixture(scope="session")
def sample_request() -> OptimizeRequest:
    """Return a validated mandate for unit tests that need one."""
    return OptimizeRequest(
        amount=10_000.0, time_horizon=10, risk_tolerance="medium", goal="Retirement"
    )
