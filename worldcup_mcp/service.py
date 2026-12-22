"""Application operations: pure orchestration over outbound ports."""

from operator import attrgetter

from worldcup_mcp.core.errors import PlayerNotFoundError, TeamNotFoundError
from worldcup_mcp.core.models import (
    PlayerStatsReport,
    TeamMatchesReport,
    TopScorersReport,
)
from worldcup_mcp.core.rules import (
    normalize_search_name,
    normalize_team_name,
    rank_scorers,
    summarize_team_record,
    validate_limit,
)
from worldcup_mcp.ports import WorldCupStatsPort


def get_top_scorers(
    limit: int = 10,
    team: str | None = None,
    *,
    stats: WorldCupStatsPort,
) -> TopScorersReport:
    """Return the tournament's top scorers, optionally scoped to one team."""
    validated_limit = validate_limit(limit)
    normalized_team = normalize_team_name(team) if team is not None else None
    raw_scorers = stats.fetch_top_scorers(limit=validated_limit, team=normalized_team)
    ranked = rank_scorers(raw_scorers, limit=validated_limit)
    return TopScorersReport(
        source=stats.description,
        limit=validated_limit,
        team_filter=normalized_team,
        scorers=ranked,
    )


def get_team_matches(
    team: str,
    stage: str | None = None,
    *,
    stats: WorldCupStatsPort,
) -> TeamMatchesReport:
    """Return a national team's matches in chronological order with its W/D/L record."""
    normalized_team = normalize_team_name(team)
    normalized_stage = " ".join(stage.split()) if stage is not None else None
    raw_matches = stats.fetch_team_matches(normalized_team, stage=normalized_stage)
    if not raw_matches:
        detail = f" in stage '{normalized_stage}'" if normalized_stage else ""
        raise TeamNotFoundError(f"No matches found for team '{normalized_team}'{detail}.")
    ordered = tuple(sorted(raw_matches, key=attrgetter("match_date", "match_id")))
    canonical_team = ordered[0].team
    record = summarize_team_record(canonical_team, ordered)
    return TeamMatchesReport(
        source=stats.description,
        team=canonical_team,
        record=record,
        matches=ordered,
    )


def get_player_stats(
    player: str,
    *,
    stats: WorldCupStatsPort,
) -> PlayerStatsReport:
    """Return tournament statistics for players matching the given name query."""
    search_name = normalize_search_name(player)
    matched = stats.fetch_player_stats(search_name)
    if not matched:
        raise PlayerNotFoundError(f"No player found matching '{player.strip()}'.")
    ordered = tuple(
        sorted(
            matched,
            key=lambda p: (-p.goals, -p.minutes_played, p.player_name.casefold()),
        )
    )
    return PlayerStatsReport(
        source=stats.description,
        query=player.strip(),
        players=ordered,
    )
