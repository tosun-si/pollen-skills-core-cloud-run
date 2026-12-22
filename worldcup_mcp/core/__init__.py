"""Pure domain models, errors, and business rules for World Cup 2026 stats."""

from worldcup_mcp.core.errors import (
    ConfigurationError,
    InvalidQueryError,
    PlayerNotFoundError,
    SourceUnavailableError,
    TeamNotFoundError,
    WorldCupError,
)
from worldcup_mcp.core.models import (
    MatchResult,
    PlayerStats,
    PlayerStatsReport,
    Scorer,
    TeamMatch,
    TeamMatchesReport,
    TeamRecord,
    TopScorersReport,
)
from worldcup_mcp.core.rules import (
    MAX_TOP_SCORERS_LIMIT,
    format_match_score,
    normalize_search_name,
    normalize_team_name,
    rank_scorers,
    summarize_team_record,
    validate_limit,
)

__all__ = [
    "MAX_TOP_SCORERS_LIMIT",
    "ConfigurationError",
    "InvalidQueryError",
    "MatchResult",
    "PlayerNotFoundError",
    "PlayerStats",
    "PlayerStatsReport",
    "Scorer",
    "SourceUnavailableError",
    "TeamMatch",
    "TeamMatchesReport",
    "TeamNotFoundError",
    "TeamRecord",
    "TopScorersReport",
    "WorldCupError",
    "format_match_score",
    "normalize_search_name",
    "normalize_team_name",
    "rank_scorers",
    "summarize_team_record",
    "validate_limit",
]
