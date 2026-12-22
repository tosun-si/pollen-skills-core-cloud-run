"""Shared structural fakes and test fixtures (no cloud SDK needed)."""

from collections.abc import Iterator
from datetime import date

import pytest

from worldcup_mcp.core.errors import SourceUnavailableError
from worldcup_mcp.core.models import MatchResult, PlayerStats, Scorer, TeamMatch
from worldcup_mcp.core.rules import normalize_search_name, rank_scorers
from worldcup_mcp.settings import get_settings
from worldcup_mcp.wiring import Services, build_services


class FakeWorldCupStats:
    """In-memory structural fake of WorldCupStatsPort (no inheritance)."""

    description = "fake:fifa_world_cup_2026"

    def __init__(
        self,
        *,
        scorers: tuple[Scorer, ...] = (),
        matches: tuple[TeamMatch, ...] = (),
        players: tuple[PlayerStats, ...] = (),
        unavailable: bool = False,
    ) -> None:
        self._scorers = scorers
        self._matches = matches
        self._players = players
        self._unavailable = unavailable

    def _ensure_available(self) -> None:
        if self._unavailable:
            raise SourceUnavailableError("Fake BigQuery source is unavailable.")

    def fetch_top_scorers(
        self,
        *,
        limit: int,
        team: str | None = None,
    ) -> tuple[Scorer, ...]:
        self._ensure_available()
        rows = self._scorers
        if team is not None:
            team_cf = team.casefold()
            rows = tuple(s for s in rows if s.team.casefold() == team_cf)
        return rank_scorers(rows, limit=limit)

    def fetch_team_matches(
        self,
        team: str,
        *,
        stage: str | None = None,
    ) -> tuple[TeamMatch, ...]:
        self._ensure_available()
        team_cf = team.casefold()
        rows = tuple(m for m in self._matches if m.team.casefold() == team_cf)
        if stage is not None:
            stage_cf = stage.casefold()
            rows = tuple(m for m in rows if m.stage.casefold() == stage_cf)
        return rows

    def fetch_player_stats(self, search_name: str) -> tuple[PlayerStats, ...]:
        self._ensure_available()
        return tuple(
            p for p in self._players if search_name in normalize_search_name(p.player_name)
        )


def sample_scorers() -> tuple[Scorer, ...]:
    """Deterministic scorer records modeled on the FIFA World Cup 2026 dataset."""
    return (
        Scorer(
            player_name="Lionel Messi",
            team="Argentina",
            goals=8,
            assists=4,
            penalty_goals=1,
            matches_played=8,
            minutes_played=740,
            club="Inter Miami CF",
        ),
        Scorer(
            player_name="Kylian Mbappé",
            team="France",
            goals=10,
            assists=4,
            penalty_goals=2,
            matches_played=8,
            minutes_played=698,
            club="Real Madrid C. F.",
        ),
        Scorer(
            player_name="Erling Haaland",
            team="Norway",
            goals=7,
            assists=0,
            penalty_goals=1,
            matches_played=5,
            minutes_played=476,
            club="Manchester City FC",
        ),
        Scorer(
            player_name="Jude Bellingham",
            team="England",
            goals=7,
            assists=1,
            penalty_goals=0,
            matches_played=8,
            minutes_played=616,
            club="Real Madrid C. F.",
        ),
    )


def sample_matches() -> tuple[TeamMatch, ...]:
    """Deterministic team match records in unsorted order to verify chronological sorting."""
    return (
        TeamMatch(
            match_id=90,
            match_date=date(2026, 7, 4),
            stage="Round of 16",
            stage_order=3,
            group_letter=None,
            team="France",
            opponent="Paraguay",
            goals_for=1,
            goals_against=0,
            extra_time=False,
            penalties_for=None,
            penalties_against=None,
            result=MatchResult.WIN,
            venue="Philadelphia Stadium, Philadelphia",
            attendance=67500,
        ),
        TeamMatch(
            match_id=49,
            match_date=date(2026, 6, 16),
            stage="Group stage",
            stage_order=1,
            group_letter="I",
            team="France",
            opponent="Senegal",
            goals_for=3,
            goals_against=1,
            extra_time=False,
            penalties_for=None,
            penalties_against=None,
            result=MatchResult.WIN,
            venue="New York/New Jersey Stadium, New Jersey",
            attendance=82500,
        ),
        TeamMatch(
            match_id=101,
            match_date=date(2026, 7, 14),
            stage="Semi-final",
            stage_order=5,
            group_letter=None,
            team="France",
            opponent="Spain",
            goals_for=2,
            goals_against=2,
            extra_time=True,
            penalties_for=4,
            penalties_against=2,
            result=MatchResult.WIN,
            venue="Dallas Stadium, Dallas",
            attendance=80000,
        ),
    )


def sample_players() -> tuple[PlayerStats, ...]:
    """Deterministic player stats records."""
    return (
        PlayerStats(
            player_name="Kylian Mbappé",
            team="France",
            fifa_code="FRA",
            position="FW",
            position_label="Forward",
            club="Real Madrid C. F.",
            jersey_number=10,
            age_at_tournament=27,
            team_stage_reached="Champion",
            matches_played=8,
            matches_started=8,
            minutes_played=698,
            goals=10,
            assists=4,
            penalty_goals=2,
            own_goals=0,
            yellow_cards=1,
            red_cards=0,
            goals_per_90=1.29,
            minutes_per_goal=69.8,
        ),
        PlayerStats(
            player_name="Ousmane Dembélé",
            team="France",
            fifa_code="FRA",
            position="FW",
            position_label="Forward",
            club="Paris Saint-Germain",
            jersey_number=11,
            age_at_tournament=29,
            team_stage_reached="Champion",
            matches_played=8,
            matches_started=7,
            minutes_played=596,
            goals=6,
            assists=2,
            penalty_goals=0,
            own_goals=0,
            yellow_cards=1,
            red_cards=0,
            goals_per_90=0.91,
            minutes_per_goal=99.3,
        ),
    )


@pytest.fixture
def fake_stats() -> FakeWorldCupStats:
    return FakeWorldCupStats(
        scorers=sample_scorers(),
        matches=sample_matches(),
        players=sample_players(),
    )


@pytest.fixture
def fake_services(fake_stats: FakeWorldCupStats) -> Services:
    return build_services(fake_stats)


@pytest.fixture(autouse=True)
def clear_settings_cache() -> Iterator[None]:
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
