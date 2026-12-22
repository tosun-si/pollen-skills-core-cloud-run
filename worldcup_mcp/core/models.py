"""Immutable domain models for FIFA World Cup 2026 statistics."""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum


class MatchResult(StrEnum):
    """Outcome of a match from a team's perspective."""

    WIN = "W"
    DRAW = "D"
    LOSS = "L"


@dataclass(frozen=True, slots=True, kw_only=True)
class Scorer:
    """Goal-scoring summary for a player in the tournament."""

    player_name: str
    team: str
    goals: int
    assists: int | None
    penalty_goals: int
    matches_played: int
    minutes_played: int
    club: str | None

    def __post_init__(self) -> None:
        if self.goals < 0 or self.penalty_goals < 0:
            raise ValueError("goals and penalty_goals must be >= 0")
        if self.penalty_goals > self.goals:
            raise ValueError("penalty_goals cannot exceed total goals")
        if self.matches_played < 0 or self.minutes_played < 0:
            raise ValueError("matches_played and minutes_played must be >= 0")


@dataclass(frozen=True, slots=True, kw_only=True)
class TeamMatch:
    """One match played by a national team."""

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

    def __post_init__(self) -> None:
        if self.goals_for < 0 or self.goals_against < 0:
            raise ValueError("goals_for and goals_against must be >= 0")


@dataclass(frozen=True, slots=True, kw_only=True)
class PlayerStats:
    """Full tournament statistics for a single player."""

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

    def __post_init__(self) -> None:
        if self.matches_played < 0 or self.matches_started < 0 or self.minutes_played < 0:
            raise ValueError("appearance counts and minutes must be >= 0")
        if self.matches_started > self.matches_played:
            raise ValueError("matches_started cannot exceed matches_played")


@dataclass(frozen=True, slots=True, kw_only=True)
class TeamRecord:
    """Aggregated record for a team over a set of matches."""

    team: str
    played: int
    wins: int
    draws: int
    losses: int
    goals_for: int
    goals_against: int

    @property
    def goal_difference(self) -> int:
        return self.goals_for - self.goals_against


@dataclass(frozen=True, slots=True, kw_only=True)
class TopScorersReport:
    """Result of a top-scorers query."""

    source: str
    limit: int
    team_filter: str | None
    scorers: tuple[Scorer, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class TeamMatchesReport:
    """Result of a team-matches query."""

    source: str
    team: str
    record: TeamRecord
    matches: tuple[TeamMatch, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class PlayerStatsReport:
    """Result of a player-stats query."""

    source: str
    query: str
    players: tuple[PlayerStats, ...]
