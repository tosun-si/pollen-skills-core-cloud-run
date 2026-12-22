"""Unit tests for the BigQuery adapter: pure SQL builders, Pydantic row validation, and errors."""

from collections.abc import Iterable, Mapping
from datetime import date
from typing import Any

import pytest
from google.api_core import exceptions as gcp_exceptions
from google.cloud import bigquery

from worldcup_mcp.adapters.bigquery import (
    BigQueryWorldCupStats,
    QueryParam,
    build_player_stats_query,
    build_team_matches_query,
    build_top_scorers_query,
)
from worldcup_mcp.core.errors import SourceUnavailableError


class _FakeJob:
    def __init__(self, rows: Iterable[Mapping[str, Any]]) -> None:
        self._rows = tuple(rows)

    def result(self) -> Iterable[Mapping[str, Any]]:
        return self._rows


class _FakeBigQueryClient:
    def __init__(
        self,
        *,
        rows: Iterable[Mapping[str, Any]] = (),
        error: Exception | None = None,
    ) -> None:
        self._rows = tuple(rows)
        self._error = error
        self.last_sql: str | None = None
        self.last_location: str | None = None

    def query(
        self,
        query: str,
        *,
        job_config: bigquery.QueryJobConfig | None = None,
        location: str | None = None,
    ) -> _FakeJob:
        self.last_sql = query
        self.last_location = location
        if self._error is not None:
            raise self._error
        return _FakeJob(self._rows)


def test_given_team_filter_when_build_top_scorers_query_then_binds_named_parameters() -> None:
    # WHEN
    spec = build_top_scorers_query(
        "test-gcp-project",
        "fifa_world_cup_2026",
        limit=5,
        team="France",
    )

    # THEN
    assert "`test-gcp-project.fifa_world_cup_2026.players`" in spec.sql
    assert "LOWER(team) = LOWER(@team)" in spec.sql
    assert "LIMIT @limit" in spec.sql
    assert spec.parameters == (
        QueryParam(name="limit", param_type="INT64", value=5),
        QueryParam(name="team", param_type="STRING", value="France"),
    )


def test_given_stage_filter_when_build_team_matches_query_then_binds_team_and_stage() -> None:
    # WHEN
    spec = build_team_matches_query(
        "test-gcp-project",
        "fifa_world_cup_2026",
        team="France",
        stage="Group stage",
    )

    # THEN
    assert "`test-gcp-project.fifa_world_cup_2026.team_matches`" in spec.sql
    assert "LOWER(stage) = LOWER(@stage)" in spec.sql
    assert spec.parameters == (
        QueryParam(name="team", param_type="STRING", value="France"),
        QueryParam(name="stage", param_type="STRING", value="Group stage"),
    )


def test_given_search_name_when_build_player_stats_query_then_uses_player_search_name() -> None:
    # WHEN
    spec = build_player_stats_query(
        "test-gcp-project",
        "fifa_world_cup_2026",
        search_name="mbappe",
    )

    # THEN
    assert "player_search_name LIKE CONCAT('%', @search_name, '%')" in spec.sql
    assert spec.parameters == (QueryParam(name="search_name", param_type="STRING", value="mbappe"),)


def test_given_invalid_dataset_name_when_build_query_then_raises_source_unavailable() -> None:
    # WHEN / THEN
    with pytest.raises(SourceUnavailableError, match="Invalid BigQuery dataset"):
        build_top_scorers_query("test-gcp-project", "bad; DROP TABLE players", limit=5)


def test_given_valid_bq_rows_when_fetch_top_scorers_then_validates_and_returns_domain_models() -> (
    None
):
    # GIVEN
    client = _FakeBigQueryClient(
        rows=(
            {
                "player_name": "Kylian Mbappé",
                "team": "France",
                "goals": 10,
                "assists": 4,
                "penalty_goals": 2,
                "matches_played": 8,
                "minutes_played": 698,
                "club": "Real Madrid C. F.",
            },
        )
    )
    adapter = BigQueryWorldCupStats(
        client,
        project_id="test-gcp-project",
        dataset="fifa_world_cup_2026",
        location="europe-west1",
    )

    # WHEN
    scorers = adapter.fetch_top_scorers(limit=5)

    # THEN
    assert client.last_location == "europe-west1"
    assert len(scorers) == 1
    assert scorers[0].player_name == "Kylian Mbappé"
    assert scorers[0].goals == 10


def test_given_valid_bq_rows_when_fetch_team_matches_then_returns_domain_matches() -> None:
    # GIVEN
    client = _FakeBigQueryClient(
        rows=(
            {
                "match_id": 49,
                "match_date": date(2026, 6, 16),
                "stage": "Group stage",
                "stage_order": 1,
                "group_letter": "I",
                "team": "France",
                "opponent": "Senegal",
                "goals_for": 3,
                "goals_against": 1,
                "extra_time": False,
                "penalties_for": None,
                "penalties_against": None,
                "result": "W",
                "venue": "New York/New Jersey Stadium, New Jersey",
                "attendance": 82500,
            },
        )
    )
    adapter = BigQueryWorldCupStats(
        client,
        project_id="test-gcp-project",
        dataset="fifa_world_cup_2026",
        location="europe-west1",
    )

    # WHEN
    matches = adapter.fetch_team_matches("France")

    # THEN
    assert len(matches) == 1
    assert matches[0].opponent == "Senegal"


def test_given_unexpected_row_schema_when_fetch_top_scorers_then_raises_source_unavailable() -> (
    None
):
    # GIVEN
    client = _FakeBigQueryClient(rows=({"unexpected_column": "boom"},))
    adapter = BigQueryWorldCupStats(
        client,
        project_id="test-gcp-project",
        dataset="fifa_world_cup_2026",
        location="europe-west1",
    )

    # WHEN / THEN
    with pytest.raises(SourceUnavailableError, match="Unexpected BigQuery scorer row schema"):
        adapter.fetch_top_scorers(limit=5)


@pytest.mark.parametrize(
    ("gcp_error", "expected_hint"),
    [
        # --- Case 1: Missing IAM permissions ---
        (
            gcp_exceptions.Forbidden("denied"),  # type: ignore[no-untyped-call]  # google-api-core
            "roles/bigquery.dataViewer",
        ),
        # --- Case 2: Dataset or table missing ---
        (
            gcp_exceptions.NotFound("missing"),  # type: ignore[no-untyped-call]  # google-api-core
            "not found",
        ),
    ],
)
def test_given_gcp_error_when_fetch_player_stats_then_translates_to_source_unavailable(
    gcp_error: Exception,
    expected_hint: str,
) -> None:
    # GIVEN
    client = _FakeBigQueryClient(error=gcp_error)
    adapter = BigQueryWorldCupStats(
        client,
        project_id="test-gcp-project",
        dataset="fifa_world_cup_2026",
        location="europe-west1",
    )

    # WHEN / THEN
    with pytest.raises(SourceUnavailableError, match=expected_hint):
        adapter.fetch_player_stats("mbappe")
