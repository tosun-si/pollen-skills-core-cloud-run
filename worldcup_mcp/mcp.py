"""Thin MCP over Streamable HTTP entrypoint backed by the same Services as the CLI."""

import dataclasses
import json
from datetime import date
from typing import Any

from mcp.server.mcpserver import MCPServer
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from worldcup_mcp.core.models import (
    PlayerStatsReport,
    TeamMatchesReport,
    TopScorersReport,
)
from worldcup_mcp.core.rules import format_match_score
from worldcup_mcp.settings import load_settings
from worldcup_mcp.wiring import Services, gcp_services

mcp = MCPServer(
    "worldcup-2026",
    instructions=(
        "Query FIFA World Cup 2026 statistics (top scorers, national team matches, "
        "and individual player stats) from BigQuery."
    ),
)


def services() -> Services:
    """Build Services for MCP tool calls; monkeypatched in tests."""
    return gcp_services(load_settings())


def _json_default(value: object) -> str:
    if isinstance(value, date):
        return value.isoformat()
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def _serialize_report(
    report: TopScorersReport | TeamMatchesReport | PlayerStatsReport,
) -> dict[str, Any]:
    encoded = json.dumps(dataclasses.asdict(report), default=_json_default)
    payload: dict[str, Any] = json.loads(encoded)
    return payload


@mcp.tool()
def top_scorers(limit: int = 10, team: str | None = None) -> dict[str, Any]:
    """Return FIFA World Cup 2026 top goal scorers, optionally filtered by national team."""
    report = services().top_scorers(limit, team)
    return _serialize_report(report)


@mcp.tool()
def team_matches(team: str, stage: str | None = None) -> dict[str, Any]:
    """Return a national team's FIFA World Cup 2026 matches and W/D/L record."""
    report = services().team_matches(team, stage)
    payload = _serialize_report(report)
    payload["record"]["goal_difference"] = report.record.goal_difference
    for item, match in zip(payload["matches"], report.matches, strict=True):
        item["score_display"] = format_match_score(match)
    return payload


@mcp.tool()
def player_stats(player: str) -> dict[str, Any]:
    """Return FIFA World Cup 2026 statistics for players matching a name query."""
    report = services().player_stats(player)
    return _serialize_report(report)


async def health(_request: Request) -> JSONResponse:
    """Liveness probe for Cloud Run."""
    return JSONResponse({"status": "ok", "service": "worldcup-2026"})


app = mcp.streamable_http_app(
    stateless_http=True,
    json_response=True,
    host="0.0.0.0",
)
app.routes.append(Route("/health", health, methods=["GET"]))
