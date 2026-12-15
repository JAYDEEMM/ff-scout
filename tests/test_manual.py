import json
from datetime import datetime, timezone
from pathlib import Path

import polars as pl
import pytest

from ffscout.sources.manual import RosterError, current_week, parse_roster, pool_from_sleeper

PLAYERS = json.loads((Path(__file__).parent / "fixtures/sleeper_players.json").read_text())
PLAYERS["300"] = {"player_id": "300", "full_name": "Josh Allen", "team": "BUF", "position": "QB", "active": True}
PLAYERS["301"] = {"player_id": "301", "full_name": "Josh Allen", "team": "JAX", "position": "LB", "active": True}
PLAYERS["302"] = {"player_id": "302", "full_name": "Mike Williams", "team": "NYJ", "position": "WR", "active": True}
PLAYERS["303"] = {"player_id": "303", "full_name": "Mike Williams", "team": "PIT", "position": "WR", "active": True}


def test_parse_basic_lines_and_comments():
    r = parse_roster("# my team\nQB Josh Allen\n\nRB Christian McCaffrey\nBN KC WR Out\nIR KC Third RB\n", PLAYERS)
    assert [(p["slot"], p["name"], p["pos"], p["nfl_team"]) for p in r] == [
        ("QB", "Josh Allen", "QB", "BUF"), ("RB", "Christian McCaffrey", "RB", "SF"),
        ("BN", "KC WR Out", "WR", "KC"), ("IR", "KC Third RB", "RB", "KC")]
    assert all(p["owner"] == "me" for p in r)


def test_parse_skips_non_fantasy_positions_for_same_name():
    assert parse_roster("QB Josh Allen", PLAYERS)[0]["nfl_team"] == "BUF"


def test_parse_defense_by_team_or_city():
    r = parse_roster("DEF KC\nBN Kansas City Chiefs", PLAYERS)
    assert [(p["pos"], p["nfl_team"], p["name"]) for p in r] == [("DEF", "KC", "KC Defense"), ("DEF", "KC", "KC Defense")]


def test_parse_ambiguous_name_needs_team():
    with pytest.raises(RosterError, match=r"line 1.*Mike Williams.*NYJ.*PIT"):
        parse_roster("WR Mike Williams", PLAYERS)
    assert parse_roster("WR Mike Williams, PIT", PLAYERS)[0]["nfl_team"] == "PIT"


def test_parse_unknown_player_names_line():
    with pytest.raises(RosterError, match=r"line 2.*Nobody Real"):
        parse_roster("QB Josh Allen\nWR Nobody Real", PLAYERS)


def test_parse_flex_slot_kept():
    assert parse_roster("W/R/T Christian McCaffrey", PLAYERS)[0]["slot"] == "W/R/T"


def test_pool_excludes_roster_and_ranks_by_projection():
    roster = parse_roster("RB Christian McCaffrey", PLAYERS)
    proj = {"4034": {"pts_ppr": 20}, "102": {"pts_ppr": 9}, "100": {"pts_ppr": 15}, "KC": {"pts_ppr": 7}}
    pool = pool_from_sleeper(PLAYERS, roster, proj, "ppr", per_pos=1, likely_rostered={})
    assert [p["name"] for p in pool if p["pos"] == "RB"] == ["Isiah Pacheco"]  # McCaffrey is rostered
    assert ("DEF", "KC Defense") in {(p["pos"], p["name"]) for p in pool}
    assert all(p["owner"] == "check" and p["slot"] is None for p in pool)


SCHED = pl.DataFrame({"season": [2026] * 3, "game_type": ["REG"] * 3, "week": [15, 15, 16],
                      "gameday": ["2026-12-17", "2026-12-21", "2026-12-24"], "gametime": ["20:15", "20:15", "20:15"]})


def test_current_week_mid_week():
    assert current_week(SCHED, 2026, datetime(2026, 12, 20, tzinfo=timezone.utc)) == 15


def test_current_week_after_monday_game():
    assert current_week(SCHED, 2026, datetime(2026, 12, 22, 12, tzinfo=timezone.utc)) == 16


def test_pool_skips_players_likely_rostered_elsewhere():
    proj = {"100": {"pts_ppr": 15}, "102": {"pts_ppr": 9}, "101": {"pts_ppr": 1}}
    pool = pool_from_sleeper(PLAYERS, [], proj, "ppr", per_pos=5, likely_rostered={"RB": 1})
    rbs = [p["name"] for p in pool if p["pos"] == "RB"]
    assert "Isiah Pacheco" not in rbs and rbs[0] == "KC Backup RB"
