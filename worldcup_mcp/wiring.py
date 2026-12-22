"""Composition root: lazy, cached wiring of outbound adapters into Services."""

from collections.abc import Callable
from dataclasses import dataclass
from functools import cache

from worldcup_mcp import service
from worldcup_mcp.core.models import (
    PlayerStatsReport,
    TeamMatchesReport,
    TopScorersReport,
)
from worldcup_mcp.ports import WorldCupStatsPort
from worldcup_mcp.settings import Settings


@dataclass(frozen=True, slots=True)
class Services:
    """Bound application operations exposed to entrypoints (CLI, MCP)."""

    top_scorers: Callable[[int, str | None], TopScorersReport]
    team_matches: Callable[[str, str | None], TeamMatchesReport]
    player_stats: Callable[[str], PlayerStatsReport]


def build_services(stats: WorldCupStatsPort) -> Services:
    """Bind all operations to a concrete WorldCupStatsPort implementation."""
    return Services(
        top_scorers=lambda limit, team: service.get_top_scorers(limit, team, stats=stats),
        team_matches=lambda team, stage: service.get_team_matches(team, stage, stats=stats),
        player_stats=lambda player: service.get_player_stats(player, stats=stats),
    )


def gcp_services(settings: Settings) -> Services:
    """Build Services lazily backed by BigQuery (no SDK imported until first call)."""

    @cache
    def stats_port() -> WorldCupStatsPort:
        from google.cloud import bigquery  # noqa: PLC0415  # lazy SDK import

        from worldcup_mcp.adapters.bigquery import (  # noqa: PLC0415  # lazy adapter import
            BigQueryWorldCupStats,
        )

        client = bigquery.Client(project=settings.bigquery.project_id)
        return BigQueryWorldCupStats(
            client,
            project_id=settings.bigquery.project_id,
            dataset=settings.bigquery.dataset,
            location=settings.bigquery.location,
        )

    return Services(
        top_scorers=lambda limit, team: service.get_top_scorers(
            limit,
            team,
            stats=stats_port(),
        ),
        team_matches=lambda team, stage: service.get_team_matches(
            team,
            stage,
            stats=stats_port(),
        ),
        player_stats=lambda player: service.get_player_stats(
            player,
            stats=stats_port(),
        ),
    )
