"""API contract tests (SPEC 7 and 8)."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.schemas import OptimizeResponse
from app.universe import ALTS_TICKERS, EQUITY_TICKERS, FRONTIER_POINTS, TICKERS
from tests.conftest import optimize_payload

PROFILES = ("low", "medium", "high")


def test_health_reports_the_degradation_tiers(client: TestClient) -> None:
    """Given the service, when health is polled, then every tier is described."""
    body = client.get("/api/v1/health").json()
    assert body["status"] == "ok"
    assert body["market_data"] in {"live", "snapshot_only"}
    assert body["llm_configured"] is False
    assert isinstance(body["cache_entries"], int)


@pytest.mark.parametrize("profile", PROFILES)
def test_response_validates_against_the_schema(
    profile: str, profile_responses: dict[str, Any]
) -> None:
    """Given a response, when re-validated, then it matches the wire contract."""
    OptimizeResponse.model_validate(profile_responses[profile])


@pytest.mark.parametrize("profile", PROFILES)
def test_response_shape_matches_the_spec(
    profile: str, profile_responses: dict[str, Any]
) -> None:
    """Given a response, when inspected, then every payload is correctly sized."""
    body = profile_responses[profile]
    assert body["schema_version"] == "1.0"
    assert body["currency"] == "USD"
    assert body["tickers"] == list(TICKERS)
    assert [item["ticker"] for item in body["allocation"]] == list(TICKERS)
    assert [item["ticker"] for item in body["universe"]] == list(TICKERS)
    assert [item["ticker"] for item in body["risk_contribution"]] == list(TICKERS)
    assert len(body["efficient_frontier"]) == FRONTIER_POINTS
    assert body["correlation_matrix"]["tickers"] == list(TICKERS)
    assert len(body["correlation_matrix"]["values"]) == len(TICKERS)
    assert len(body["monte_carlo"]["points"]) == body["inputs"]["time_horizon"] + 1
    assert len(body["backtest"]["series"]) > 40
    assert body["backtest"]["benchmark"] == {
        "ticker": "60/40",
        "label": "60% SPY / 40% BND",
    }


@pytest.mark.parametrize("profile", PROFILES)
def test_weights_are_long_only_and_fully_invested(
    profile: str, profile_responses: dict[str, Any]
) -> None:
    """Given a response, when summed, then weights form a long-only portfolio."""
    weights = [item["weight"] for item in profile_responses[profile]["allocation"]]
    assert min(weights) >= 0.0
    assert sum(weights) == pytest.approx(1.0, abs=1e-9)


@pytest.mark.parametrize("profile", PROFILES)
def test_every_mandate_bound_is_respected(
    profile: str, profile_responses: dict[str, Any]
) -> None:
    """Given the reported strategy, when compared, then no bound is breached."""
    body = profile_responses[profile]
    strategy = body["strategy"]
    weights = {item["ticker"]: item["weight"] for item in body["allocation"]}
    equity = sum(weights[t] for t in TICKERS if t in EQUITY_TICKERS)
    alts = sum(weights[t] for t in TICKERS if t in ALTS_TICKERS)
    assert max(weights.values()) <= strategy["per_asset_max"] + 1e-7
    assert equity >= strategy["equity_floor"] - 1e-7
    assert equity <= strategy["equity_cap"] + 1e-7
    assert alts <= strategy["alts_cap"] + 1e-7


@pytest.mark.parametrize("profile", PROFILES)
def test_risk_contributions_sum_to_one(
    profile: str, profile_responses: dict[str, Any]
) -> None:
    """Given a response, when decomposed, then variance shares sum to 1."""
    shares = [
        item["contribution"] for item in profile_responses[profile]["risk_contribution"]
    ]
    assert sum(shares) == pytest.approx(1.0, abs=1e-9)


def test_profiles_differ_and_volatility_increases(
    profile_responses: dict[str, Any],
) -> None:
    """Given all three profiles, when compared, then risk rises with tolerance."""
    volatilities = [
        profile_responses[profile]["metrics"]["annual_volatility"]
        for profile in PROFILES
    ]
    assert volatilities[0] < volatilities[1] < volatilities[2]

    allocations = {
        profile: {
            item["ticker"]: item["weight"]
            for item in profile_responses[profile]["allocation"]
        }
        for profile in PROFILES
    }
    for left, right in (("low", "medium"), ("medium", "high")):
        distance = sum(
            abs(allocations[left][ticker] - allocations[right][ticker])
            for ticker in TICKERS
        )
        assert distance > 0.10


@pytest.mark.parametrize("amount", [10_000.0, 33_333.33, 1.0, 999_999_999.0])
def test_displayed_values_sum_exactly(client: TestClient, amount: float) -> None:
    """Given an awkward amount, when allocated, then the totals are exact.

    The dollar guarantee is asserted in cents because that is the precision the
    guarantee actually holds at; see `tests/test_rounding.py`.
    """
    response = client.post(
        "/api/v1/optimize", json=optimize_payload("medium", amount=amount)
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["inputs"]["amount"] == amount
    cents = sum(round(item["amount"] * 100) for item in body["allocation"])
    assert cents == round(amount * 100)
    assert round(sum(item["amount"] for item in body["allocation"]), 2) == amount
    assert sum(item["weight_pct"] for item in body["allocation"]) == 100.0


@pytest.mark.parametrize(
    ("horizon", "profile"),
    [(1, "high"), (50, "low"), (1, "low"), (50, "high")],
)
def test_horizon_tilt_extremes_succeed(
    client: TestClient, horizon: int, profile: str
) -> None:
    """Given the extreme horizons, when optimized, then clamping keeps it solvable."""
    payload = optimize_payload(profile)
    payload["time_horizon"] = horizon
    response = client.post("/api/v1/optimize", json=payload)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["strategy"]["equity_floor"] <= body["strategy"]["equity_cap"]


@pytest.mark.parametrize(
    "override",
    [
        {"amount": -1.0},
        {"amount": 0.0},
        {"amount": 1e9 + 1},
        {"time_horizon": 0},
        {"time_horizon": 51},
        {"risk_tolerance": "extreme"},
        {"goal": "ab"},
        {"goal": "x" * 501},
    ],
)
def test_invalid_requests_are_rejected_with_422(
    client: TestClient, override: dict[str, Any]
) -> None:
    """Given an invalid field, when posted, then the response is 422."""
    payload = optimize_payload("medium") | override
    response = client.post("/api/v1/optimize", json=payload)
    assert response.status_code == 422
    assert "detail" in response.json()


def test_malformed_json_returns_400_with_an_envelope(client: TestClient) -> None:
    """Given a body that is not JSON, when posted, then the answer is 400."""
    response = client.post(
        "/api/v1/optimize",
        content=b"{not json",
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "MALFORMED_JSON"
    assert error["request_id"]


def test_explanation_degrades_without_an_api_key(
    profile_responses: dict[str, Any],
) -> None:
    """Given no API key, when optimizing, then the numbers still come back."""
    explanation = profile_responses["medium"]["explanation"]
    assert explanation["available"] is False
    assert explanation["reason"] == "not_configured"
    assert explanation["text"] is None


def test_synthetic_data_is_disclosed(profile_responses: dict[str, Any]) -> None:
    """Given forced synthetic data, when optimizing, then it is reported loudly."""
    body = profile_responses["medium"]
    assert body["data_source"] == "synthetic"
    assert body["disclaimer"]
    assert "SIMULATED" in body["disclaimer"]
    codes = {warning["code"] for warning in body["warnings"]}
    assert "SYNTHETIC_DATA_FORCED" in codes


def test_explain_endpoint_is_stateless(
    client: TestClient, profile_responses: dict[str, Any]
) -> None:
    """Given a previous response, when replayed, then explain answers alone."""
    body = profile_responses["medium"]
    response = client.post(
        "/api/v1/explain",
        json={
            "inputs": body["inputs"],
            "allocation": body["allocation"],
            "metrics": body["metrics"],
        },
    )
    assert response.status_code == 200
    assert response.json()["explanation"]["reason"] == "not_configured"


def test_monte_carlo_is_reproducible(client: TestClient) -> None:
    """Given identical inputs, when optimized twice, then the chart is identical."""
    first = client.post("/api/v1/optimize", json=optimize_payload("medium")).json()
    second = client.post("/api/v1/optimize", json=optimize_payload("medium")).json()
    assert first["monte_carlo"]["points"] == second["monte_carlo"]["points"]
    assert first["allocation"] == second["allocation"]


def test_request_id_is_echoed(client: TestClient) -> None:
    """Given a supplied correlation id, when optimizing, then it is echoed back."""
    response = client.post(
        "/api/v1/optimize",
        json=optimize_payload("low"),
        headers={"X-Request-ID": "fixed-id-123"},
    )
    assert response.status_code == 200
    assert response.json()["request_id"] == "fixed-id-123"
    assert response.headers["X-Request-ID"] == "fixed-id-123"
