"""Build the committed offline price snapshot.

Downloads `MARKET_DATA_LOOKBACK_YEARS` of daily adjusted closes for the fixed
universe and writes two files that are committed to the repository:

* `backend/data/prices_snapshot.parquet` - the price matrix itself.
* `backend/data/prices_snapshot.meta.json` - as-of date, tickers, row count.

The snapshot is the third rung of the market-data ladder
(`live -> cache -> snapshot -> synthetic`). Committing it means the demo runs
on **real historical prices** with zero internet, instead of silently falling
back to simulated data.

Run from the backend directory:

    ./.venv/bin/python scripts/build_snapshot.py
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pandas as pd
import yfinance as yf

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.universe import TICKERS  # noqa: E402

LOGGER = logging.getLogger("build_snapshot")

LOOKBACK_YEARS = 5
DATA_DIR = Path(__file__).resolve().parents[1] / "data"
PARQUET_PATH = DATA_DIR / "prices_snapshot.parquet"
META_PATH = DATA_DIR / "prices_snapshot.meta.json"


def download_prices(lookback_years: int) -> pd.DataFrame:
    """Download daily auto-adjusted closes for the fixed universe.

    Args:
        lookback_years: Number of calendar years of history to request.

    Returns:
        DataFrame indexed by date with one float column per ticker, in
        canonical universe order, with rows missing any ticker dropped.

    Raises:
        RuntimeError: If the download returns no usable rows.
    """
    end = datetime.now(tz=UTC).date()
    start = end - timedelta(days=int(lookback_years * 365.25) + 5)
    LOGGER.info("downloading %s..%s for %s", start, end, ", ".join(TICKERS))

    raw = yf.download(
        list(TICKERS),
        start=start.isoformat(),
        end=end.isoformat(),
        progress=False,
        auto_adjust=True,
        threads=False,
    )
    if raw is None or raw.empty:
        raise RuntimeError("yfinance returned an empty frame")

    closes = raw["Close"] if isinstance(raw.columns, pd.MultiIndex) else raw
    frame = closes.reindex(columns=list(TICKERS)).astype("float64").dropna(how="any")
    if frame.empty:
        raise RuntimeError("no rows survived the dropna - some ticker has no history")
    frame.index = pd.to_datetime(frame.index).tz_localize(None)
    frame.index.name = "date"
    return frame


def write_snapshot(frame: pd.DataFrame) -> None:
    """Persist the price frame and its metadata sidecar.

    Args:
        frame: Price matrix produced by `download_prices`.
    """
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(PARQUET_PATH, engine="pyarrow", compression="snappy")

    meta = {
        "as_of": frame.index[-1].date().isoformat(),
        "start": frame.index[0].date().isoformat(),
        "tickers": list(TICKERS),
        "rows": int(len(frame)),
        "lookback_years": LOOKBACK_YEARS,
        "built_at": datetime.now(tz=UTC).isoformat(),
        "source": "yfinance (auto_adjust=True daily closes)",
    }
    META_PATH.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    LOGGER.info("wrote %s (%d rows) and %s", PARQUET_PATH, len(frame), META_PATH)


def main() -> int:
    """Download and write the snapshot.

    Returns:
        Process exit code: 0 on success, 1 on any download or write failure.
    """
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s"
    )
    try:
        frame = download_prices(LOOKBACK_YEARS)
    except (RuntimeError, KeyError, ValueError, OSError):
        LOGGER.exception("snapshot build failed")
        return 1
    write_snapshot(frame)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
