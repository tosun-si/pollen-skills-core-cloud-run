"""Unit tests for the Typer CLI entrypoint with Services overridden by fakes."""

import json

import pytest
from typer.testing import CliRunner

from worldcup_mcp import cli
from worldcup_mcp.core.errors import PlayerNotFoundError
from worldcup_mcp.wiring import Services

runner = CliRunner()


def test_given_json_format_when_players_top_scorers_then_prints_valid_json_to_stdout(
    monkeypatch: pytest.MonkeyPatch,
    fake_services: Services,
) -> None:
    # GIVEN
    monkeypatch.setattr(cli, "services", lambda: fake_services)

    # WHEN
    result = runner.invoke(cli.app, ["players", "top-scorers", "--limit", "2", "--format", "json"])

    # THEN
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert [s["player_name"] for s in payload["scorers"]] == ["Kylian Mbappé", "Lionel Messi"]


def test_given_table_format_when_teams_matches_then_renders_team_table(
    monkeypatch: pytest.MonkeyPatch,
    fake_services: Services,
) -> None:
    # GIVEN
    monkeypatch.setattr(cli, "services", lambda: fake_services)

    # WHEN
    result = runner.invoke(cli.app, ["teams", "matches", "France"])

    # THEN
    assert result.exit_code == 0
    assert "France Matches" in result.stdout
    assert "Senegal" in result.stdout
    assert "4-2 pen." in result.stdout


def test_given_player_name_when_players_stats_json_then_returns_player_payload(
    monkeypatch: pytest.MonkeyPatch,
    fake_services: Services,
) -> None:
    # GIVEN
    monkeypatch.setattr(cli, "services", lambda: fake_services)

    # WHEN
    result = runner.invoke(cli.app, ["players", "stats", "Mbappe", "--format", "json"])

    # THEN
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["players"][0]["player_name"] == "Kylian Mbappé"
    assert payload["players"][0]["goals"] == 10


def test_given_unknown_player_when_players_stats_then_raises_player_not_found(
    monkeypatch: pytest.MonkeyPatch,
    fake_services: Services,
) -> None:
    # GIVEN
    monkeypatch.setattr(cli, "services", lambda: fake_services)

    # WHEN
    result = runner.invoke(cli.app, ["players", "stats", "Zidane"])

    # THEN
    assert result.exit_code != 0
    assert isinstance(result.exception, PlayerNotFoundError)


def test_given_out_of_range_limit_when_players_top_scorers_then_exits_with_usage_error(
    monkeypatch: pytest.MonkeyPatch,
    fake_services: Services,
) -> None:
    # GIVEN
    monkeypatch.setattr(cli, "services", lambda: fake_services)

    # WHEN
    result = runner.invoke(cli.app, ["players", "top-scorers", "--limit", "0"])

    # THEN
    assert result.exit_code == 2
