"""BigQuery adapter implementing WorldCupStatsPort."""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from typing import Any, Literal, Protocol

from google.api_core import exceptions as gcp_exceptions
from google.cloud import bigquery
from pydantic import BaseModel, ConfigDict, ValidationError

from worldcup_mcp.core.errors import SourceUnavailableError
from worldcup_mcp.core.models import MatchResult, PlayerStats, Scorer, TeamMatch

_BQ_PROJECT_RE = re.compile(r"^[a-z0-9][a-z0-9\-.:]{1,127}$")
_BQ_DATASET_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,1023}$")


@dataclass(frozen=True, slots=True, kw_only=True)
class QueryParam:
    """Typed named parameter for a parameterized BigQuery SQL query."""

    name: str
    param_type: Literal["STRING", "INT64"]
    value: str | int


@dataclass(frozen=True, slots=True, kw_only=True)
class QuerySpec:
    """Pure SQL query text paired with its named parameters."""

    sql: str
    parameters: tuple[QueryParam, ...]


class BigQueryRowProtocol(Protocol):
    """Minimal subset of google.cloud.bigquery.Row used by this adapter."""

    def items(self) -> Iterable[tuple[str, Any]]: ...


class BigQueryJobProtocol(Protocol):
    """Minimal subset of google.cloud.bigquery.QueryJob used by this adapter."""

    def result(self) -> Iterable[BigQueryRowProtocol]: ...


class BigQueryClientProtocol(Protocol):
    """Minimal subset of google.cloud.bigquery.Client used by this adapter."""

    def query(
        self,
        query: str,
        *,
        job_config: bigquery.QueryJobConfig | None = None,
        location: str | None = None,
    ) -> BigQueryJobProtocol: ...


def _table_ref(project_id: str, dataset: str, table: str) -> str:
    if not _BQ_PROJECT_RE.match(project_id):
        raise SourceUnavailableError(f"Invalid BigQuery project_id: '{project_id}'.")
    if not _BQ_DATASET_RE.match(dataset):
        raise SourceUnavailableError(f"Invalid BigQuery dataset: '{dataset}'.")
    return f"`{project_id}.{dataset}.{table}`"


def build_top_scorers_query(
    project_id: str,
    dataset: str,
    *,
    limit: int,
    team: str | None = None,
) -> QuerySpec:
    """Build the parameterized SQL query for tournament top scorers."""
    table = _table_ref(project_id, dataset, "players")
    params: list[QueryParam] = [QueryParam(name="limit", param_type="INT64", value=limit)]
    where_clauses = ["goals > 0"]
    if team is not None:
        where_clauses.append("LOWER(team) = LOWER(@team)")
        params.append(QueryParam(name="team", param_type="STRING", value=team))

    sql = (
        "SELECT player_name, team, goals, assists, penalty_goals, "
        "matches_played, minutes_played, club "
        f"FROM {table} "
        f"WHERE {' AND '.join(where_clauses)} "
        "ORDER BY goals DESC, COALESCE(assists, -1) DESC, minutes_played ASC, player_name ASC "
        "LIMIT @limit"
    )
    return QuerySpec(sql=sql, parameters=tuple(params))


def build_team_matches_query(
    project_id: str,
    dataset: str,
    *,
    team: str,
    stage: str | None = None,
) -> QuerySpec:
    """Build the parameterized SQL query for a national team's matches."""
    table = _table_ref(project_id, dataset, "team_matches")
    params: list[QueryParam] = [QueryParam(name="team", param_type="STRING", value=team)]
    where_clauses = ["LOWER(team) = LOWER(@team)"]
    if stage is not None:
        where_clauses.append("LOWER(stage) = LOWER(@stage)")
        params.append(QueryParam(name="stage", param_type="STRING", value=stage))

    sql = (
        "SELECT match_id, match_date, stage, stage_order, group_letter, team, opponent, "
        "goals_for, goals_against, extra_time, penalties_for, penalties_against, "
        "result, venue, attendance "
        f"FROM {table} "
        f"WHERE {' AND '.join(where_clauses)} "
        "ORDER BY match_date ASC, match_id ASC"
    )
    return QuerySpec(sql=sql, parameters=tuple(params))


def build_player_stats_query(
    project_id: str,
    dataset: str,
    *,
    search_name: str,
) -> QuerySpec:
    """Build the parameterized SQL query for player statistics lookup."""
    table = _table_ref(project_id, dataset, "players")
    sql = (
        "SELECT player_name, team, fifa_code, position, position_label, club, "
        "jersey_number, age_at_tournament, team_stage_reached, "
        "matches_played, matches_started, minutes_played, goals, assists, "
        "penalty_goals, own_goals, yellow_cards, red_cards, goals_per_90, minutes_per_goal "
        f"FROM {table} "
        "WHERE player_search_name LIKE CONCAT('%', @search_name, '%') "
        "ORDER BY goals DESC, minutes_played DESC, player_name ASC "
        "LIMIT 20"
    )
    return QuerySpec(
        sql=sql,
        parameters=(QueryParam(name="search_name", param_type="STRING", value=search_name),),
    )


class _ScorerRow(BaseModel):
    """Pydantic boundary validator for a BigQuery scorer row."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    player_name: str
    team: str
    goals: int
    assists: int | None
    penalty_goals: int
    matches_played: int
    minutes_played: int
    club: str | None

    def to_domain(self) -> Scorer:
        return Scorer(
            player_name=self.player_name,
            team=self.team,
            goals=self.goals,
            assists=self.assists,
            penalty_goals=self.penalty_goals,
            matches_played=self.matches_played,
            minutes_played=self.minutes_played,
            club=self.club,
        )


class _TeamMatchRow(BaseModel):
    """Pydantic boundary validator for a BigQuery team_matches row."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    match_id: int
    match_date: date
    stage: str
    stage_order: int
    group_letter: str | None
    team: str
    opponent: str
    goals_for: int
    goals_against: int
    extra_time: bool
    penalties_for: int | None
    penalties_against: int | None
    result: MatchResult
    venue: str | None
    attendance: int | None

    def to_domain(self) -> TeamMatch:
        return TeamMatch(
            match_id=self.match_id,
            match_date=self.match_date,
            stage=self.stage,
            stage_order=self.stage_order,
            group_letter=self.group_letter,
            team=self.team,
            opponent=self.opponent,
            goals_for=self.goals_for,
            goals_against=self.goals_against,
            extra_time=self.extra_time,
            penalties_for=self.penalties_for,
            penalties_against=self.penalties_against,
            result=self.result,
            venue=self.venue,
            attendance=self.attendance,
        )


class _PlayerStatsRow(BaseModel):
    """Pydantic boundary validator for a BigQuery players row."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    player_name: str
    team: str
    fifa_code: str | None
    position: str | None
    position_label: str | None
    club: str | None
    jersey_number: int | None
    age_at_tournament: int | None
    team_stage_reached: str | None
    matches_played: int
    matches_started: int
    minutes_played: int
    goals: int
    assists: int | None
    penalty_goals: int
    own_goals: int
    yellow_cards: int
    red_cards: int
    goals_per_90: float | None
    minutes_per_goal: float | None

    def to_domain(self) -> PlayerStats:
        return PlayerStats(
            player_name=self.player_name,
            team=self.team,
            fifa_code=self.fifa_code,
            position=self.position,
            position_label=self.position_label,
            club=self.club,
            jersey_number=self.jersey_number,
            age_at_tournament=self.age_at_tournament,
            team_stage_reached=self.team_stage_reached,
            matches_played=self.matches_played,
            matches_started=self.matches_started,
            minutes_played=self.minutes_played,
            goals=self.goals,
            assists=self.assists,
            penalty_goals=self.penalty_goals,
            own_goals=self.own_goals,
            yellow_cards=self.yellow_cards,
            red_cards=self.red_cards,
            goals_per_90=self.goals_per_90,
            minutes_per_goal=self.minutes_per_goal,
        )


class BigQueryWorldCupStats:
    """BigQuery-backed implementation of WorldCupStatsPort."""

    def __init__(
        self,
        client: BigQueryClientProtocol,
        *,
        project_id: str,
        dataset: str,
        location: str,
    ) -> None:
        self._client = client
        self._project_id = project_id
        self._dataset = dataset
        self._location = location

    @property
    def description(self) -> str:
        return f"bigquery:{self._project_id}.{self._dataset} ({self._location})"

    def _run_query(self, spec: QuerySpec) -> tuple[dict[str, Any], ...]:
        job_config = bigquery.QueryJobConfig(
            query_parameters=[
                bigquery.ScalarQueryParameter(p.name, p.param_type, p.value)
                for p in spec.parameters
            ]
        )
        try:
            rows = self._client.query(
                spec.sql,
                job_config=job_config,
                location=self._location,
            ).result()
            return tuple(dict(row.items()) for row in rows)
        except gcp_exceptions.Forbidden as exc:
            raise SourceUnavailableError(
                f"Access denied to BigQuery dataset '{self._project_id}.{self._dataset}'. "
                "Grant roles/bigquery.dataViewer on the dataset and roles/bigquery.jobUser "
                "on the project."
            ) from exc
        except gcp_exceptions.NotFound as exc:
            raise SourceUnavailableError(
                f"BigQuery dataset or table not found in '{self._project_id}.{self._dataset}' "
                f"(location '{self._location}'). Check WORLDCUP_BIGQUERY__* settings."
            ) from exc
        except gcp_exceptions.GoogleAPICallError as exc:
            raise SourceUnavailableError(
                f"BigQuery query failed against '{self._project_id}.{self._dataset}': {exc}"
            ) from exc

    def fetch_top_scorers(
        self,
        *,
        limit: int,
        team: str | None = None,
    ) -> tuple[Scorer, ...]:
        spec = build_top_scorers_query(self._project_id, self._dataset, limit=limit, team=team)
        rows = self._run_query(spec)
        try:
            return tuple(_ScorerRow.model_validate(row).to_domain() for row in rows)
        except ValidationError as exc:
            raise SourceUnavailableError(f"Unexpected BigQuery scorer row schema: {exc}") from exc

    def fetch_team_matches(
        self,
        team: str,
        *,
        stage: str | None = None,
    ) -> tuple[TeamMatch, ...]:
        spec = build_team_matches_query(self._project_id, self._dataset, team=team, stage=stage)
        rows = self._run_query(spec)
        try:
            return tuple(_TeamMatchRow.model_validate(row).to_domain() for row in rows)
        except ValidationError as exc:
            raise SourceUnavailableError(
                f"Unexpected BigQuery team_matches row schema: {exc}"
            ) from exc

    def fetch_player_stats(self, search_name: str) -> tuple[PlayerStats, ...]:
        spec = build_player_stats_query(
            self._project_id,
            self._dataset,
            search_name=search_name,
        )
        rows = self._run_query(spec)
        try:
            return tuple(_PlayerStatsRow.model_validate(row).to_domain() for row in rows)
        except ValidationError as exc:
            raise SourceUnavailableError(f"Unexpected BigQuery players row schema: {exc}") from exc
