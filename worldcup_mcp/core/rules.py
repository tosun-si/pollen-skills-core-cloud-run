"""Pure business rules and formatters for FIFA World Cup 2026 data."""

import re
import unicodedata
from collections.abc import Iterable, Sequence
from typing import Final, assert_never

from worldcup_mcp.core.errors import InvalidQueryError
from worldcup_mcp.core.models import MatchResult, Scorer, TeamMatch, TeamRecord

MAX_TOP_SCORERS_LIMIT: Final[int] = 100
_NON_ALNUM_RE: Final[re.Pattern[str]] = re.compile(r"[^a-z0-9]+")


def normalize_search_name(raw: str) -> str:
    """Convert a player query to lower-case ASCII without accents or punctuation.

    Matches BigQuery's `player_search_name` convention, e.g.
    ``'Kylian Mbappé' -> 'kylian mbappe'``.
    """
    decomposed = unicodedata.normalize("NFKD", raw)
    ascii_only = decomposed.encode("ascii", "ignore").decode("ascii").lower()
    normalized = _NON_ALNUM_RE.sub(" ", ascii_only).strip()
    if not normalized:
        raise InvalidQueryError("Player search query must contain at least one letter or digit.")
    return normalized


def normalize_team_name(raw: str) -> str:
    """Normalize whitespace in a team name and reject blank input."""
    normalized = " ".join(raw.split())
    if not normalized:
        raise InvalidQueryError("Team name must not be empty.")
    return normalized


def validate_limit(limit: int) -> int:
    """Ensure a requested top-N limit falls within [1, MAX_TOP_SCORERS_LIMIT]."""
    if limit < 1 or limit > MAX_TOP_SCORERS_LIMIT:
        raise InvalidQueryError(
            f"Limit must be between 1 and {MAX_TOP_SCORERS_LIMIT}, got {limit}."
        )
    return limit


def rank_scorers(scorers: Iterable[Scorer], *, limit: int) -> tuple[Scorer, ...]:
    """Sort scorers deterministically: goals desc, assists desc, fewer minutes first."""
    validated_limit = validate_limit(limit)
    ordered = sorted(
        scorers,
        key=lambda s: (
            -s.goals,
            -(s.assists if s.assists is not None else -1),
            s.minutes_played,
            s.player_name.casefold(),
        ),
    )
    return tuple(ordered[:validated_limit])


def summarize_team_record(team: str, matches: Sequence[TeamMatch]) -> TeamRecord:
    """Aggregate W/D/L and goal totals for a team across matches."""
    wins = 0
    draws = 0
    losses = 0
    for match in matches:
        match match.result:
            case MatchResult.WIN:
                wins += 1
            case MatchResult.DRAW:
                draws += 1
            case MatchResult.LOSS:
                losses += 1
            case _:
                assert_never(match.result)
    return TeamRecord(
        team=team,
        played=len(matches),
        wins=wins,
        draws=draws,
        losses=losses,
        goals_for=sum(m.goals_for for m in matches),
        goals_against=sum(m.goals_against for m in matches),
    )


def format_match_score(match: TeamMatch) -> str:
    """Format a match score including extra time and penalty shoot-out when applicable."""
    base = f"{match.goals_for}-{match.goals_against}"
    if match.penalties_for is not None and match.penalties_against is not None:
        return f"{base} (a.e.t., {match.penalties_for}-{match.penalties_against} pen.)"
    if match.extra_time:
        return f"{base} (a.e.t.)"
    return base
