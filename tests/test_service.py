"""Unit tests for service operations against the structural FakeWorldCupStats."""

import pytest

from tests.conftest import FakeWorldCupStats
from worldcup_mcp import service
from worldcup_mcp.core.errors import (
    InvalidQueryError,
    PlayerNotFoundError,
    SourceUnavailableError,
    TeamNotFoundError,
)


def test_given_populated_stats_when_get_top_scorers_then_returns_ranked_report(
    fake_stats: FakeWorldCupStats,
) -> None:
    # WHEN
    report = service.get_top_scorers(limit=3, stats=fake_stats)

    # THEN
    assert report.source == "fake:fifa_world_cup_2026"
    assert len(report.scorers) == 3
    assert tuple(s.player_name for s in report.scorers) == (
        "Kylian Mbappé",
        "Lionel Messi",
        "Jude Bellingham",
    )


def test_given_team_filter_when_get_top_scorers_then_returns_only_team_players(
    fake_stats: FakeWorldCupStats,
) -> None:
    # WHEN
    report = service.get_top_scorers(limit=5, team="  France ", stats=fake_stats)

    # THEN
    assert report.team_filter == "France"
    assert tuple(s.player_name for s in report.scorers) == ("Kylian Mbappé",)


def test_given_known_team_when_get_team_matches_then_returns_chronological_matches_and_record(
    fake_stats: FakeWorldCupStats,
) -> None:
    # WHEN
    report = service.get_team_matches("france", stats=fake_stats)

    # THEN
    assert report.team == "France"
    assert tuple(m.match_id for m in report.matches) == (49, 90, 101)
    assert (report.record.played, report.record.wins, report.record.goal_difference) == (3, 3, 3)


def test_given_stage_filter_when_get_team_matches_then_filters_to_matching_stage(
    fake_stats: FakeWorldCupStats,
) -> None:
    # WHEN
    report = service.get_team_matches("France", stage="Group stage", stats=fake_stats)

    # THEN
    assert len(report.matches) == 1
    assert report.matches[0].opponent == "Senegal"


def test_given_unknown_team_when_get_team_matches_then_raises_team_not_found(
    fake_stats: FakeWorldCupStats,
) -> None:
    # WHEN / THEN
    with pytest.raises(TeamNotFoundError, match="Atlantis"):
        service.get_team_matches("Atlantis", stats=fake_stats)


def test_given_unaccented_name_when_get_player_stats_then_finds_accented_player(
    fake_stats: FakeWorldCupStats,
) -> None:
    # WHEN
    report = service.get_player_stats("mbappe", stats=fake_stats)

    # THEN
    assert len(report.players) == 1
    assert report.players[0].player_name == "Kylian Mbappé"
    assert report.players[0].goals == 10


def test_given_unknown_player_when_get_player_stats_then_raises_player_not_found(
    fake_stats: FakeWorldCupStats,
) -> None:
    # WHEN / THEN
    with pytest.raises(PlayerNotFoundError, match="Zidane"):
        service.get_player_stats("Zidane", stats=fake_stats)


def test_given_unavailable_source_when_get_top_scorers_then_raises_source_unavailable() -> None:
    # GIVEN
    broken_stats = FakeWorldCupStats(unavailable=True)

    # WHEN / THEN
    with pytest.raises(SourceUnavailableError):
        service.get_top_scorers(limit=5, stats=broken_stats)


def test_given_invalid_limit_when_get_top_scorers_then_raises_invalid_query_before_source() -> None:
    # GIVEN
    broken_stats = FakeWorldCupStats(unavailable=True)

    # WHEN / THEN
    with pytest.raises(InvalidQueryError):
        service.get_top_scorers(limit=0, stats=broken_stats)
