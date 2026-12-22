"""Unit tests for pydantic-settings configuration loading and validation."""

import pytest
from pydantic import ValidationError

from worldcup_mcp.core.errors import ConfigurationError
from worldcup_mcp.settings import Settings, load_settings


@pytest.mark.parametrize(
    "env_vars",
    [
        # --- Case 1: Minimal required env vars with defaults ---
        {
            "WORLDCUP_BIGQUERY__PROJECT_ID": "test-gcp-project",
        },
        # --- Case 2: Full explicit configuration ---
        {
            "WORLDCUP_BIGQUERY__PROJECT_ID": "test-gcp-project",
            "WORLDCUP_BIGQUERY__DATASET": "fifa_world_cup_2026",
            "WORLDCUP_BIGQUERY__LOCATION": "europe-west1",
            "WORLDCUP_LOG_LEVEL": "DEBUG",
            "WORLDCUP_DEFAULT_TOP_SCORERS_LIMIT": "15",
        },
    ],
)
def test_given_valid_env_vars_when_load_settings_then_no_error(
    monkeypatch: pytest.MonkeyPatch,
    env_vars: dict[str, str],
) -> None:
    # GIVEN
    for key in (
        "WORLDCUP_BIGQUERY__PROJECT_ID",
        "WORLDCUP_BIGQUERY__DATASET",
        "WORLDCUP_BIGQUERY__LOCATION",
        "WORLDCUP_LOG_LEVEL",
        "WORLDCUP_DEFAULT_TOP_SCORERS_LIMIT",
    ):
        monkeypatch.delenv(key, raising=False)
    for key, value in env_vars.items():
        monkeypatch.setenv(key, value)

    # WHEN
    settings = Settings()

    # THEN
    assert settings.bigquery.project_id == "test-gcp-project"
    assert settings.bigquery.dataset == "fifa_world_cup_2026"


@pytest.mark.parametrize(
    "env_vars",
    [
        # --- Case 1: Missing required project_id ---
        {},
        # --- Case 2: Empty project_id ---
        {"WORLDCUP_BIGQUERY__PROJECT_ID": "   "},
        # --- Case 3: Unsupported BigQuery location ---
        {
            "WORLDCUP_BIGQUERY__PROJECT_ID": "test-gcp-project",
            "WORLDCUP_BIGQUERY__LOCATION": "mars-west1",
        },
        # --- Case 4: Invalid log level ---
        {
            "WORLDCUP_BIGQUERY__PROJECT_ID": "test-gcp-project",
            "WORLDCUP_LOG_LEVEL": "VERBOSE",
        },
    ],
)
def test_given_invalid_env_vars_when_build_settings_then_raises_validation_error(
    monkeypatch: pytest.MonkeyPatch,
    env_vars: dict[str, str],
) -> None:
    # GIVEN
    for key in (
        "WORLDCUP_BIGQUERY__PROJECT_ID",
        "WORLDCUP_BIGQUERY__DATASET",
        "WORLDCUP_BIGQUERY__LOCATION",
        "WORLDCUP_LOG_LEVEL",
    ):
        monkeypatch.delenv(key, raising=False)
    for key, value in env_vars.items():
        monkeypatch.setenv(key, value)

    # WHEN / THEN
    with pytest.raises(ValidationError):
        Settings()


def test_given_missing_project_id_when_load_settings_then_raises_configuration_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # GIVEN
    monkeypatch.delenv("WORLDCUP_BIGQUERY__PROJECT_ID", raising=False)

    # WHEN / THEN
    with pytest.raises(ConfigurationError, match="WORLDCUP_BIGQUERY"):
        load_settings()
