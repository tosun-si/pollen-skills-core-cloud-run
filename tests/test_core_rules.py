"""Unit tests for pure domain models and business rules (no fakes)."""

from datetime import date

import pytest

from worldcup_mcp.core.errors import InvalidQueryError
from worldcup_mcp.core.models import MatchResult, Scorer, TeamMatch
from worldcup_mcp.core.rules import (
    format_match_score,
    normalize_search_name,
    normalize_team_name,
    rank_scorers,
    summarize_team_record,
    validate_limit,
)


@pytest.mark.parametrize(
    ("raw_name", "expected"),
    [
        # --- Case 1: Accented French name ---
        ("Kylian Mbappé", "kylian mbappe"),
        # --- Case 2: Hyphenated name with diaeresis ---
        ("Warren Zaïre-Emery", "warren zaire emery"),
        # --- Case 3: Extra surrounding whitespace and mixed case ---
        ("  LIONEL   Messi  ", "lionel messi"),
    ],
)
def test_given_valid_player_query_when_normalize_search_name_then_returns_ascii_lowercase(
    raw_name: str,
    expected: str,
) -> None:
    # WHEN
    result = normalize_search_name(raw_name)

    # THEN
    assert result == expected


@pytest.mark.parametrize(
    "raw_name",
    [
        # --- Case 1: Empty string ---
        "",
        # --- Case 2: Whitespace only ---
        "   ",
        # --- Case 3: Punctuation only ---
        "---!!!",
    ],
)
def test_given_blank_player_query_when_normalize_search_name_then_raises_invalid_query_error(
    raw_name: str,
) -> None:
    # WHEN / THEN
    with pytest.raises(InvalidQueryError):
        normalize_search_name(raw_name)


@pytest.mark.parametrize(
    "limit",
    [
        # --- Case 1: Zero limit ---
        0,
        # --- Case 2: Negative limit ---
        -5,
        # --- Case 3: Limit above maximum ---
        101,
    ],
)
def test_given_out_of_bounds_limit_when_validate_limit_then_raises_invalid_query_error(
    limit: int,
) -> None:
    # WHEN / THEN
    with pytest.raises(InvalidQueryError):
        validate_limit(limit)


def test_given_blank_team_name_when_normalize_team_name_then_raises_invalid_query_error() -> None:
    # WHEN / THEN
    with pytest.raises(InvalidQueryError):
        normalize_team_name("   ")


def test_given_unsorted_scorers_when_rank_scorers_then_orders_by_goals_assists_and_minutes() -> (
    None
):
    # GIVEN
    scorers = (
        Scorer(
            player_name="Player B",
            team="England",
            goals=7,
            assists=0,
            penalty_goals=0,
            matches_played=5,
            minutes_played=450,
            club=None,
        ),
        Scorer(
            player_name="Player A",
            team="France",
            goals=7,
            assists=1,
            penalty_goals=0,
            matches_played=6,
            minutes_played=540,
            club=None,
        ),
        Scorer(
            player_name="Player C",
            team="Norway",
            goals=7,
            assists=0,
            penalty_goals=0,
            matches_played=4,
            minutes_played=360,
            club=None,
        ),
    )

    # WHEN
    ranked = rank_scorers(scorers, limit=2)

    # THEN
    assert tuple(s.player_name for s in ranked) == ("Player A", "Player C")


@pytest.mark.parametrize(
    ("extra_time", "pen_for", "pen_against", "expected"),
    [
        # --- Case 1: Regular 90-minute match ---
        (False, None, None, "3-1"),
        # --- Case 2: Decided in extra time ---
        (True, None, None, "2-1 (a.e.t.)"),
        # --- Case 3: Decided on penalty shoot-out ---
        (True, 4, 2, "2-2 (a.e.t., 4-2 pen.)"),
    ],
)
def test_given_match_outcome_when_format_match_score_then_formats_score_string(
    extra_time: bool,
    pen_for: int | None,
    pen_against: int | None,
    expected: str,
) -> None:
    # GIVEN
    goals_for = 3 if not extra_time else 2
    goals_against = 1 if pen_for is None else 2
    item = TeamMatch(
        match_id=1,
        match_date=date(2026, 7, 10),
        stage="Quarter-final",
        stage_order=4,
        group_letter=None,
        team="France",
        opponent="Spain",
        goals_for=goals_for,
        goals_against=goals_against,
        extra_time=extra_time,
        penalties_for=pen_for,
        penalties_against=pen_against,
        result=MatchResult.WIN,
        venue=None,
        attendance=None,
    )

    # WHEN
    formatted = format_match_score(item)

    # THEN
    assert formatted == expected


def test_given_mixed_results_when_summarize_team_record_then_computes_totals_and_gd() -> None:
    # GIVEN
    matches = (
        TeamMatch(
            match_id=1,
            match_date=date(2026, 6, 16),
            stage="Group stage",
            stage_order=1,
            group_letter="A",
            team="France",
            opponent="Senegal",
            goals_for=3,
            goals_against=1,
            extra_time=False,
            penalties_for=None,
            penalties_against=None,
            result=MatchResult.WIN,
            venue=None,
            attendance=None,
        ),
        TeamMatch(
            match_id=2,
            match_date=date(2026, 6, 20),
            stage="Group stage",
            stage_order=1,
            group_letter="A",
            team="France",
            opponent="Norway",
            goals_for=1,
            goals_against=1,
            extra_time=False,
            penalties_for=None,
            penalties_against=None,
            result=MatchResult.DRAW,
            venue=None,
            attendance=None,
        ),
        TeamMatch(
            match_id=3,
            match_date=date(2026, 6, 24),
            stage="Group stage",
            stage_order=1,
            group_letter="A",
            team="France",
            opponent="Brazil",
            goals_for=0,
            goals_against=1,
            extra_time=False,
            penalties_for=None,
            penalties_against=None,
            result=MatchResult.LOSS,
            venue=None,
            attendance=None,
        ),
    )

    # WHEN
    record = summarize_team_record("France", matches)

    # THEN
    assert record.played == 3
    assert (record.wins, record.draws, record.losses) == (1, 1, 1)
    assert (record.goals_for, record.goals_against, record.goal_difference) == (4, 3, 1)


def test_given_penalty_goals_exceeding_goals_when_build_scorer_then_raises_value_error() -> None:
    # WHEN / THEN
    with pytest.raises(ValueError, match="penalty_goals cannot exceed total goals"):
        Scorer(
            player_name="Invalid",
            team="France",
            goals=1,
            assists=0,
            penalty_goals=2,
            matches_played=1,
            minutes_played=90,
            club=None,
        )
