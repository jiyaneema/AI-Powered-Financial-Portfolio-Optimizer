"""Application settings.

Every environment variable the backend reads is declared here and nowhere else;
`os.getenv` does not appear anywhere in `app/`. The variables and their
documented defaults mirror the repository-root `.env.example`.

`.env` is searched for in the backend directory first and then at the
repository root, so `cp .env.example backend/.env` works as documented.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Final

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BACKEND_DIR: Final[Path] = Path(__file__).resolve().parents[1]
REPO_ROOT: Final[Path] = BACKEND_DIR.parent
CACHE_DIR: Final[Path] = BACKEND_DIR / ".cache"
DATA_DIR: Final[Path] = BACKEND_DIR / "data"
SNAPSHOT_PATH: Final[Path] = DATA_DIR / "prices_snapshot.parquet"
SNAPSHOT_META_PATH: Final[Path] = DATA_DIR / "prices_snapshot.meta.json"
FIXTURES_DIR: Final[Path] = BACKEND_DIR / "fixtures"

#: Hard wall-clock budget for one yfinance call chain (SPEC 9.1). Never hang
#: 30 seconds behind a captive portal.
MARKET_DATA_TIMEOUT_SECONDS: Final[float] = 4.0


class Settings(BaseSettings):
    """Typed view of the process environment.

    Attributes:
        google_api_key: Gemini API key. Empty means the numeric pipeline still
            runs and only the explanation paragraph is skipped.
        gemini_model: Model id passed to `google-genai`.
        llm_timeout_seconds: Hard wall-clock timeout for one explanation call.
            SPEC 9.4 asked for 8s, but the Gemini API rejects any HTTP deadline
            under 10s with `400 INVALID_ARGUMENT`, so 8s made every call fail.
            Defaults to 12.0: above Google's floor, with enough headroom for a
            cold `gemini-2.5-flash` generation of ~1k tokens. Repeat requests
            are served from the explanation cache, so demo latency is unchanged.
        cors_origins: Allowed browser origins, parsed from a comma-separated
            environment value.
        market_data_cache_ttl: Seconds an on-disk price cache stays usable.
        market_data_lookback_years: Years of daily history for the estimators.
        force_synthetic_data: Skip the network entirely and use the seeded
            synthetic generator. Used by CI and offline demos.
        risk_free_rate: Fallback annual risk-free rate when `^IRX` is
            unreachable.
        monte_carlo_simulations: Paths simulated per request.
        log_level: Root logging level name.
    """

    model_config = SettingsConfigDict(
        env_file=(REPO_ROOT / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    google_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    llm_timeout_seconds: float = Field(default=12.0, gt=0.0, le=60.0)

    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://127.0.0.1:3000"]
    )

    market_data_cache_ttl: int = Field(default=3600, ge=0)
    market_data_lookback_years: int = Field(default=5, ge=1, le=20)
    force_synthetic_data: bool = False

    risk_free_rate: float = Field(default=0.0425, ge=0.0, le=0.25)
    monte_carlo_simulations: int = Field(default=10_000, ge=100, le=200_000)

    log_level: str = "INFO"

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        """Parse `CORS_ORIGINS` from a comma-separated string.

        Args:
            value: Raw environment value or an already-structured list.

        Returns:
            A list of trimmed, non-empty origin strings, or `value` unchanged
            when it is not a string.
        """
        if not isinstance(value, str):
            return value
        return [origin.strip() for origin in value.split(",") if origin.strip()]

    @property
    def llm_configured(self) -> bool:
        """Whether an API key is present, as reported by `/api/v1/health`."""
        return bool(self.google_api_key.strip())


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings singleton.

    Returns:
        The cached `Settings` instance. Tests that manipulate the environment
        call `get_settings.cache_clear()` first.
    """
    return Settings()
