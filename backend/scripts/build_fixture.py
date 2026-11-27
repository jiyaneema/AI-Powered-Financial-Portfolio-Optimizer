"""Regenerate the committed example response.

The fixture is a real response from a real pipeline run, pretty-printed, so the
test suite can assert that the shape the frontend was built against still
validates. Run after any change to `app/schemas.py`:

    ./.venv/bin/python scripts/build_fixture.py
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import FIXTURES_DIR, get_settings  # noqa: E402
from app.schemas import OptimizeRequest  # noqa: E402
from app.services import pipeline  # noqa: E402

LOGGER = logging.getLogger("build_fixture")
FIXTURE_PATH = FIXTURES_DIR / "optimize.example.json"

REQUEST = OptimizeRequest(
    amount=10_000.0,
    time_horizon=10,
    risk_tolerance="medium",
    goal="Retirement in 10 years",
)


def main() -> int:
    """Run the pipeline once and write the pretty-printed response.

    Returns:
        Process exit code: 0 on success.
    """
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s"
    )
    response = pipeline.run_optimize(
        REQUEST, "00000000-0000-4000-8000-000000000000", get_settings()
    )
    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)
    payload = response.model_dump(mode="json")
    FIXTURE_PATH.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    LOGGER.info(
        "wrote %s (data_source=%s, %d bytes)",
        FIXTURE_PATH,
        response.data_source,
        FIXTURE_PATH.stat().st_size,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
