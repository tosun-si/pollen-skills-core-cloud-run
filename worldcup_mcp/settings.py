"""Application configuration loaded once from WORLDCUP_* environment variables."""

from functools import lru_cache
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

from worldcup_mcp.core.errors import ConfigurationError

NonEmptyStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class BigQuerySettings(BaseModel):
    """BigQuery target configuration for the FIFA World Cup 2026 dataset."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    project_id: NonEmptyStr
    dataset: NonEmptyStr = "fifa_world_cup_2026"
    location: Literal["EU", "US", "europe-west1", "europe-west9", "us-central1"] = "europe-west1"


class Settings(BaseSettings):
    """Root application settings validated from the process environment."""

    model_config = SettingsConfigDict(
        env_prefix="WORLDCUP_",
        env_nested_delimiter="__",
        extra="ignore",
        frozen=True,
        case_sensitive=False,
    )

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    default_top_scorers_limit: Annotated[int, Field(ge=1, le=100)] = 10
    bigquery: BigQuerySettings


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the cached, validated application settings."""
    return Settings()


def load_settings() -> Settings:
    """Load settings and translate missing/invalid env vars into ConfigurationError."""
    try:
        return get_settings()
    except ValidationError as exc:
        missing = sorted(
            {
                "WORLDCUP_" + "__".join(str(part).upper() for part in err["loc"])
                for err in exc.errors()
            }
        )
        vars_hint = ", ".join(missing) if missing else "WORLDCUP_BIGQUERY__PROJECT_ID"
        raise ConfigurationError(
            f"Invalid or missing configuration. Check environment variable(s): {vars_hint}."
        ) from exc
