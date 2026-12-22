"""Outbound ports (structural Protocols) for World Cup 2026 statistics."""

from typing import Protocol

from worldcup_mcp.core.models import PlayerStats, Scorer, TeamMatch


class WorldCupStatsPort(Protocol):
    """Read-only access to FIFA World Cup 2026 tournament statistics."""

    @property
    def description(self) -> str:
        """Human-readable identifier of the backing data source."""
        ...

    def fetch_top_scorers(
        self,
        *,
        limit: int,
        team: str | None = None,
    ) -> tuple[Scorer, ...]:
        """Return top goal scorers, optionally filtered by national team.

        Raises SourceUnavailableError when the backing store cannot be queried.
        """
        ...

    def fetch_team_matches(
        self,
        team: str,
        *,
        stage: str | None = None,
    ) -> tuple[TeamMatch, ...]:
        """Return chronological matches played by a national team.

        Raises SourceUnavailableError when the backing store cannot be queried.
        """
        ...

    def fetch_player_stats(self, search_name: str) -> tuple[PlayerStats, ...]:
        """Return tournament statistics for players matching an ASCII search query.

        Raises SourceUnavailableError when the backing store cannot be queried.
        """
        ...
