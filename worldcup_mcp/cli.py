"""Thin Typer CLI entrypoint over Services."""

import dataclasses
import json
import logging
from datetime import date
from enum import StrEnum
from typing import Annotated, assert_never

import typer
from rich.console import Console
from rich.table import Table

from worldcup_mcp.core.errors import WorldCupError
from worldcup_mcp.core.models import (
    PlayerStatsReport,
    TeamMatchesReport,
    TopScorersReport,
)
from worldcup_mcp.core.rules import MAX_TOP_SCORERS_LIMIT, format_match_score
from worldcup_mcp.settings import load_settings
from worldcup_mcp.wiring import Services, gcp_services

app = typer.Typer(
    name="worldcup",
    help="Query FIFA World Cup 2026 statistics from BigQuery.",
    no_args_is_help=True,
    pretty_exceptions_show_locals=False,
)
players_app = typer.Typer(no_args_is_help=True, help="Player statistics and top scorers.")
teams_app = typer.Typer(no_args_is_help=True, help="National team matches and records.")
app.add_typer(players_app, name="players")
app.add_typer(teams_app, name="teams")

_out_console = Console()


class OutputFormat(StrEnum):
    """Supported CLI output formats."""

    TABLE = "table"
    JSON = "json"


def services() -> Services:
    """Build Services for the CLI; monkeypatched in tests."""
    return gcp_services(load_settings())


def _configure_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level, logging.INFO),
        format="%(levelname)s: %(msg)s",
    )


def _json_default(value: object) -> str:
    if isinstance(value, date):
        return value.isoformat()
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def _to_json(report: TopScorersReport | TeamMatchesReport | PlayerStatsReport) -> str:
    return json.dumps(dataclasses.asdict(report), indent=2, default=_json_default)


def _render_top_scorers(report: TopScorersReport, fmt: OutputFormat) -> None:
    match fmt:
        case OutputFormat.JSON:
            typer.echo(_to_json(report))
        case OutputFormat.TABLE:
            title = f"Top Scorers — {report.team_filter}" if report.team_filter else "Top Scorers"
            table = Table(title=title)
            table.add_column("#", justify="right")
            table.add_column("Player")
            table.add_column("Team")
            table.add_column("Goals", justify="right")
            table.add_column("Assists", justify="right")
            table.add_column("Pen.", justify="right")
            table.add_column("Matches", justify="right")
            table.add_column("Minutes", justify="right")
            table.add_column("Club")
            for idx, scorer in enumerate(report.scorers, start=1):
                table.add_row(
                    str(idx),
                    scorer.player_name,
                    scorer.team,
                    str(scorer.goals),
                    "-" if scorer.assists is None else str(scorer.assists),
                    str(scorer.penalty_goals),
                    str(scorer.matches_played),
                    str(scorer.minutes_played),
                    scorer.club or "-",
                )
            _out_console.print(table)
        case _:
            assert_never(fmt)


def _render_team_matches(report: TeamMatchesReport, fmt: OutputFormat) -> None:
    match fmt:
        case OutputFormat.JSON:
            typer.echo(_to_json(report))
        case OutputFormat.TABLE:
            rec = report.record
            subtitle = (
                f"P:{rec.played} W:{rec.wins} D:{rec.draws} L:{rec.losses} "
                f"GF:{rec.goals_for} GA:{rec.goals_against} GD:{rec.goal_difference:+d}"
            )
            table = Table(title=f"{report.team} Matches", caption=subtitle)
            table.add_column("Date")
            table.add_column("Stage")
            table.add_column("Opponent")
            table.add_column("Score")
            table.add_column("Result", justify="center")
            table.add_column("Venue")
            for item in report.matches:
                table.add_row(
                    item.match_date.isoformat(),
                    item.stage,
                    item.opponent,
                    format_match_score(item),
                    item.result.value,
                    item.venue or "-",
                )
            _out_console.print(table)
        case _:
            assert_never(fmt)


def _render_player_stats(report: PlayerStatsReport, fmt: OutputFormat) -> None:
    match fmt:
        case OutputFormat.JSON:
            typer.echo(_to_json(report))
        case OutputFormat.TABLE:
            table = Table(title=f"Player Stats — '{report.query}'")
            table.add_column("Player")
            table.add_column("Team")
            table.add_column("Pos.")
            table.add_column("Club")
            table.add_column("Matches", justify="right")
            table.add_column("Min.", justify="right")
            table.add_column("Goals", justify="right")
            table.add_column("Assists", justify="right")
            table.add_column("G/90", justify="right")
            table.add_column("YC/RC", justify="right")
            for player in report.players:
                table.add_row(
                    player.player_name,
                    player.team,
                    player.position or "-",
                    player.club or "-",
                    f"{player.matches_played} ({player.matches_started})",
                    str(player.minutes_played),
                    str(player.goals),
                    "-" if player.assists is None else str(player.assists),
                    "-" if player.goals_per_90 is None else f"{player.goals_per_90:.2f}",
                    f"{player.yellow_cards}/{player.red_cards}",
                )
            _out_console.print(table)
        case _:
            assert_never(fmt)


@app.callback()
def main(
    ctx: typer.Context,
    verbose: Annotated[bool, typer.Option("--verbose", "-v", help="Enable debug logging.")] = False,
) -> None:
    """Global options; builds lazy Services once for every command."""
    if verbose:
        _configure_logging("DEBUG")
    ctx.obj = services()


@players_app.command("top-scorers")
def top_scorers(
    ctx: typer.Context,
    limit: Annotated[
        int,
        typer.Option(
            "--limit",
            "-n",
            min=1,
            max=MAX_TOP_SCORERS_LIMIT,
            help="Maximum number of scorers to return.",
        ),
    ] = 10,
    team: Annotated[
        str | None,
        typer.Option("--team", "-t", help="Optional national team filter (e.g. France)."),
    ] = None,
    fmt: Annotated[
        OutputFormat,
        typer.Option("--format", "-f", case_sensitive=False, help="Output format."),
    ] = OutputFormat.TABLE,
) -> None:
    """List FIFA World Cup 2026 top goal scorers."""
    svc: Services = ctx.obj
    report = svc.top_scorers(limit, team)
    _render_top_scorers(report, fmt)


@players_app.command("stats")
def player_stats(
    ctx: typer.Context,
    player: Annotated[str, typer.Argument(help="Player name (accents optional, e.g. 'Mbappe').")],
    fmt: Annotated[
        OutputFormat,
        typer.Option("--format", "-f", case_sensitive=False, help="Output format."),
    ] = OutputFormat.TABLE,
) -> None:
    """Show tournament statistics for a player."""
    svc: Services = ctx.obj
    report = svc.player_stats(player)
    _render_player_stats(report, fmt)


@teams_app.command("matches")
def team_matches(
    ctx: typer.Context,
    team: Annotated[str, typer.Argument(help="National team name (e.g. France).")],
    stage: Annotated[
        str | None,
        typer.Option(
            "--stage",
            "-s",
            help="Optional tournament stage filter (e.g. 'Group stage').",
        ),
    ] = None,
    fmt: Annotated[
        OutputFormat,
        typer.Option("--format", "-f", case_sensitive=False, help="Output format."),
    ] = OutputFormat.TABLE,
) -> None:
    """List a national team's matches and tournament record."""
    svc: Services = ctx.obj
    report = svc.team_matches(team, stage)
    _render_team_matches(report, fmt)


def run() -> None:
    """Entrypoint declared in [project.scripts]; maps domain errors once."""
    try:
        app()
    except WorldCupError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise SystemExit(1) from exc
