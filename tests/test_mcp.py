"""Unit tests for the MCP HTTP entrypoint with Services overridden by fakes."""

import asyncio

import httpx
import pytest

from worldcup_mcp import mcp as mcp_entrypoint
from worldcup_mcp.core.errors import TeamNotFoundError
from worldcup_mcp.wiring import Services


def test_given_fake_services_when_mcp_top_scorers_tool_then_returns_serialized_scorers(
    monkeypatch: pytest.MonkeyPatch,
    fake_services: Services,
) -> None:
    # GIVEN
    monkeypatch.setattr(mcp_entrypoint, "services", lambda: fake_services)

    # WHEN
    payload = mcp_entrypoint.top_scorers(limit=2)

    # THEN
    assert payload["source"] == "fake:fifa_world_cup_2026"
    assert [s["player_name"] for s in payload["scorers"]] == ["Kylian Mbappé", "Lionel Messi"]


def test_given_fake_services_when_mcp_team_matches_tool_then_includes_record_and_score_display(
    monkeypatch: pytest.MonkeyPatch,
    fake_services: Services,
) -> None:
    # GIVEN
    monkeypatch.setattr(mcp_entrypoint, "services", lambda: fake_services)

    # WHEN
    payload = mcp_entrypoint.team_matches("France")

    # THEN
    assert payload["team"] == "France"
    assert payload["record"]["goal_difference"] == 3
    assert payload["matches"][-1]["score_display"] == "2-2 (a.e.t., 4-2 pen.)"


def test_given_fake_services_when_mcp_player_stats_tool_then_returns_player_stats(
    monkeypatch: pytest.MonkeyPatch,
    fake_services: Services,
) -> None:
    # GIVEN
    monkeypatch.setattr(mcp_entrypoint, "services", lambda: fake_services)

    # WHEN
    payload = mcp_entrypoint.player_stats("mbappe")

    # THEN
    assert payload["players"][0]["player_name"] == "Kylian Mbappé"
    assert payload["players"][0]["goals"] == 10


def test_given_unknown_team_when_mcp_team_matches_tool_then_raises_team_not_found(
    monkeypatch: pytest.MonkeyPatch,
    fake_services: Services,
) -> None:
    # GIVEN
    monkeypatch.setattr(mcp_entrypoint, "services", lambda: fake_services)

    # WHEN / THEN
    with pytest.raises(TeamNotFoundError):
        mcp_entrypoint.team_matches("Atlantis")


def test_given_asgi_app_when_get_health_then_returns_ok() -> None:
    # GIVEN
    transport = httpx.ASGITransport(app=mcp_entrypoint.app)

    # WHEN
    async def _call() -> httpx.Response:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.get("/health")

    response = asyncio.run(_call())

    # THEN
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "worldcup-2026"}
