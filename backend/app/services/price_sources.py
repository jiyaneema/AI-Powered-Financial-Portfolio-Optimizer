"""I/O primitives for each market-data tier.

This module owns *how* prices are obtained from one place - the network, the
on-disk cache, the committed snapshot - and nothing about *which* place to
prefer. The ladder policy lives in `market_data.py`.
"""

from __future__ import annotations

import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Callable, Final, TypeVar

import pandas as pd
import yfinance as yf
from tenacity import retry, stop_after_attempt, wait_fixed

from app.config import CACHE_DIR, SNAPSHOT_META_PATH, SNAPSHOT_PATH
from app.universe import RISK_FREE_TICKER, TICKERS

LOGGER = logging.getLogger(__name__)

T = TypeVar("T")

#: Fewer rows than this cannot support a 9x9 covariance estimate.
MIN_ROWS: Final[int] = 120


def run_with_budget(task: Callable[[], T], budget: float) -> T | None:
    """Run a blocking network task under a hard wall-clock budget.

    yfinance wraps several HTTP stacks and does not document its exception
    set, so this boundary deliberately absorbs any exception: surviving
    arbitrary upstream failure is the entire purpose of the tier ladder.

    Args:
        task: Zero-argument callable performing the network work.
        budget: Seconds to wait before abandoning the task.

    Returns:
        The task result, or None if it timed out or raised.
    """
    executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="market-data")
    try:
        return executor.submit(task).result(timeout=budget)
    except FutureTimeout:
        LOGGER.warning("market data task exceeded its %.1fs budget", budget)
        return None
    except Exception:
        LOGGER.warning("market data task failed", exc_info=True)
        return None
    finally:
        executor.shutdown(wait=False)


def normalize_prices(frame: pd.DataFrame | None) -> pd.DataFrame | None:
    """Coerce a price frame from any tier to the canonical matrix.

    Args:
        frame: Raw frame from yfinance, a cache file or the snapshot.

    Returns:
        A float64 frame with exactly the canonical columns, a naive
        DatetimeIndex and no missing rows, or None when it is unusable.
    """
    if frame is None or frame.empty:
        return None
    closes = frame["Close"] if isinstance(frame.columns, pd.MultiIndex) else frame
    missing = [ticker for ticker in TICKERS if ticker not in closes.columns]
    if missing:
        LOGGER.warning("price frame is missing tickers: %s", ", ".join(missing))
        return None
    clean = closes.reindex(columns=list(TICKERS)).astype("float64").dropna(how="any")
    if len(clean) < MIN_ROWS:
        LOGGER.warning("price frame has only %d usable rows", len(clean))
        return None
    clean.index = pd.to_datetime(clean.index).tz_localize(None)
    clean.index.name = "date"
    return clean


@retry(stop=stop_after_attempt(2), wait=wait_fixed(0.25), reraise=True)
def download_prices(lookback_years: int) -> pd.DataFrame:
    """Download daily auto-adjusted closes for the universe, retrying once.

    Args:
        lookback_years: Years of history to request.

    Returns:
        The raw yfinance frame, with MultiIndex columns under pandas 3.x.
    """
    end = pd.Timestamp.now(tz="UTC").tz_localize(None).normalize()
    start = end - pd.Timedelta(days=int(lookback_years * 365.25) + 5)
    return yf.download(
        list(TICKERS),
        start=start.date().isoformat(),
        end=(end + pd.Timedelta(days=1)).date().isoformat(),
        progress=False,
        auto_adjust=True,
        threads=False,
        timeout=2,
    )


def download_risk_free_rate() -> float:
    """Download the 13-week T-bill yield as a decimal annual rate.

    Yahoo quotes `^IRX` in percent, so the observation is divided by 100
    (SPEC 2.3).

    Returns:
        The latest observed risk-free rate, e.g. 0.0431.

    Raises:
        ValueError: If the download contains no usable observation.
    """
    raw = yf.download(
        RISK_FREE_TICKER, period="1mo", progress=False, auto_adjust=True, timeout=2
    )
    closes = raw["Close"] if isinstance(raw.columns, pd.MultiIndex) else raw
    series = pd.Series(closes.squeeze()).dropna()
    if series.empty:
        raise ValueError(f"{RISK_FREE_TICKER} returned no observations")
    return float(series.iloc[-1]) / 100.0


def _cache_paths(lookback_years: int) -> tuple[Path, Path]:
    """Return the parquet and metadata paths for one cache key.

    Args:
        lookback_years: Part of the cache identity, with the universe itself.

    Returns:
        A `(parquet_path, meta_path)` pair under the backend cache directory.
    """
    key = sha256(f"{'|'.join(TICKERS)}@{lookback_years}".encode()).hexdigest()[:16]
    return CACHE_DIR / f"prices_{key}.parquet", CACHE_DIR / f"prices_{key}.meta.json"


@dataclass(frozen=True, slots=True)
class CachedPrices:
    """A cache hit: the price matrix, its age, and the rate stored beside it.

    Attributes:
        prices: Normalised price matrix.
        age_seconds: Seconds since the matrix was downloaded.
        risk_free_rate: The `^IRX` observation captured in the same fetch, or
            None if that fetch had failed.
    """

    prices: pd.DataFrame
    age_seconds: float
    risk_free_rate: float | None


def read_cache(lookback_years: int, ttl: float) -> CachedPrices | None:
    """Read the on-disk price cache if it exists and is young enough.

    Args:
        lookback_years: Cache key component.
        ttl: Maximum acceptable age in seconds. Pass `math.inf` to accept a
            stale entry, which is what the live-fetch-failed path does.

    Returns:
        The cache hit, or None when absent, stale, or corrupt.
    """
    parquet_path, meta_path = _cache_paths(lookback_years)
    if not parquet_path.exists() or not meta_path.exists():
        return None
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        age = time.time() - float(meta["fetched_at"])
        if age > ttl:
            return None
        prices = normalize_prices(pd.read_parquet(parquet_path, engine="pyarrow"))
        rate = meta.get("risk_free_rate")
    except (OSError, ValueError, KeyError, TypeError):
        LOGGER.warning("price cache is unreadable, ignoring it", exc_info=True)
        return None
    if prices is None:
        return None
    return CachedPrices(prices, age, float(rate) if isinstance(rate, float) else None)


def write_cache(
    frame: pd.DataFrame, lookback_years: int, risk_free_rate: float | None
) -> None:
    """Persist a freshly downloaded price matrix and its risk-free rate.

    Args:
        frame: Normalised price matrix.
        lookback_years: Cache key component.
        risk_free_rate: The rate fetched alongside the prices, if any.
    """
    parquet_path, meta_path = _cache_paths(lookback_years)
    payload = {"fetched_at": time.time(), "risk_free_rate": risk_free_rate}
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        frame.to_parquet(parquet_path, engine="pyarrow", compression="snappy")
        meta_path.write_text(json.dumps(payload), encoding="utf-8")
    except (OSError, ValueError):
        LOGGER.warning("could not write the price cache", exc_info=True)


def read_snapshot() -> pd.DataFrame | None:
    """Read the committed offline snapshot of real historical prices.

    Returns:
        The normalised snapshot matrix, or None if absent or unusable.
    """
    if not SNAPSHOT_PATH.exists():
        return None
    try:
        return normalize_prices(pd.read_parquet(SNAPSHOT_PATH, engine="pyarrow"))
    except (OSError, ValueError):
        LOGGER.warning("snapshot parquet is unreadable", exc_info=True)
        return None


def snapshot_as_of() -> str | None:
    """Return the as-of date recorded in the snapshot metadata sidecar.

    Returns:
        An ISO date string, or None when the sidecar is missing or malformed.
    """
    if not SNAPSHOT_META_PATH.exists():
        return None
    try:
        meta = json.loads(SNAPSHOT_META_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    as_of = meta.get("as_of")
    return as_of if isinstance(as_of, str) else None


def cache_entry_count() -> int:
    """Return the number of price matrices currently in the on-disk cache."""
    if not CACHE_DIR.exists():
        return 0
    return len(list(CACHE_DIR.glob("prices_*.parquet")))
