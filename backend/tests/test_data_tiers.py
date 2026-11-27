"""Market-data tiers, the response sanitizer and the committed fixture."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from app.config import FIXTURES_DIR, Settings
from app.errors import NonFiniteValueError
from app.main import ensure_finite
from app.schemas import OptimizeResponse
from app.services import price_sources
from app.services.market_data import load_market_data
from app.services.synthetic import synthetic_covariance, synthetic_prices
from app.universe import TICKERS, TRADING_DAYS_PER_YEAR

FIXTURE_PATH = FIXTURES_DIR / "optimize.example.json"


def test_committed_snapshot_holds_real_prices() -> None:
    """Given the committed snapshot, when read, then it is a full price matrix.

    The snapshot is what lets the demo run on real historical prices with zero
    internet, so its absence is a defect rather than a missing nicety.
    """
    prices = price_sources.read_snapshot()
    assert prices is not None
    assert list(prices.columns) == list(TICKERS)
    assert len(prices) > 4 * TRADING_DAYS_PER_YEAR
    assert prices.min().min() > 0.0
    assert price_sources.snapshot_as_of() is not None


def test_forced_synthetic_data_reports_itself() -> None:
    """Given FORCE_SYNTHETIC_DATA, when loading, then the tier is disclosed."""
    settings = Settings(force_synthetic_data=True)
    market = load_market_data(settings)
    assert market.data_source == "synthetic"
    assert market.disclaimer is not None
    assert market.risk_free_rate_source == "default"
    assert market.data_window.trading_days == len(market.prices)


def test_synthetic_prices_are_deterministic() -> None:
    """Given the seeded generator, when run twice, then the paths are identical."""
    end = synthetic_prices(5).index[-1]
    first = synthetic_prices(5, end=end)
    second = synthetic_prices(5, end=end)
    assert first.equals(second)


def test_synthetic_prices_look_like_the_real_assets() -> None:
    """Given the factor model, when realised, then vols and correlations are plausible.

    The synthetic tier is not meant to be pretty, but it must preserve the
    shape of the problem: a bond that is quieter than equities, and an
    equity pair that is near-collinear so shrinkage still has something to do.
    """
    implied = synthetic_covariance()
    volatilities = dict(zip(TICKERS, implied.diagonal() ** 0.5, strict=True))
    assert 0.12 < volatilities["SPY"] < 0.20
    assert 0.03 < volatilities["BND"] < 0.08
    assert volatilities["QQQ"] > volatilities["SPY"]
    correlation = implied[0, 1] / (volatilities["SPY"] * volatilities["QQQ"])
    assert correlation > 0.85


@pytest.fixture
def isolated_cache(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Path:
    """Point the on-disk price cache at a temporary directory."""
    monkeypatch.setattr(price_sources, "CACHE_DIR", tmp_path / "cache")
    return tmp_path


def test_cache_round_trip(isolated_cache: Path) -> None:
    """Given a written cache entry, when read back, then the prices survive."""
    prices = synthetic_prices(5)
    price_sources.write_cache(prices, 5, 0.0431)
    cached = price_sources.read_cache(5, math.inf)
    assert cached is not None
    assert cached.risk_free_rate == pytest.approx(0.0431)
    assert len(cached.prices) == len(prices)
    assert price_sources.cache_entry_count() == 1


def test_stale_cache_is_ignored(isolated_cache: Path) -> None:
    """Given a zero TTL, when read, then the cache is treated as expired."""
    price_sources.write_cache(synthetic_prices(5), 5, None)
    assert price_sources.read_cache(5, 0.0) is None


def test_missing_cache_is_absent(isolated_cache: Path) -> None:
    """Given no cache file, when read, then nothing is returned."""
    assert price_sources.read_cache(5, math.inf) is None
    assert price_sources.cache_entry_count() == 0


def test_sanitizer_rejects_non_finite_numbers() -> None:
    """Given a NaN anywhere in a payload, when sanitized, then it raises.

    A bare `NaN` literal is invalid JSON and crashes `JSON.parse` in the
    browser, where it looks like a frontend bug rather than a server one.
    """
    ensure_finite({"a": [1.0, {"b": 2.0}]})
    with pytest.raises(NonFiniteValueError):
        ensure_finite({"metrics": {"sharpe_ratio": float("nan")}})
    with pytest.raises(NonFiniteValueError):
        ensure_finite([1.0, float("inf")])


def test_committed_fixture_validates_against_the_response_model() -> None:
    """Given the committed example, when validated, then it matches the contract.

    The fixture is generated from a real pipeline run, so this test fails the
    moment the response shape drifts away from what the frontend was built
    against.
    """
    assert FIXTURE_PATH.exists(), "run scripts/build_fixture.py"
    payload = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    response = OptimizeResponse.model_validate(payload)
    assert response.data_source in {"live", "cache", "snapshot", "synthetic"}
    assert len(response.allocation) == len(TICKERS)
    assert sum(item.weight_pct for item in response.allocation) == 100.0
    ensure_finite(payload)
