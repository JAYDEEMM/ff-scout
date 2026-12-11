import json
from pathlib import Path

from ffscout.sources.odds import lines_from_schedule, team_lines

EVENTS = json.loads((Path(__file__).parent / "fixtures/odds_api.json").read_text())


def test_team_total_favorite():
    assert team_lines(EVENTS)["KC"] == {"spread": -6.5, "team_total": 25.0, "source": "odds_api"}


def test_team_total_underdog():
    assert team_lines(EVENTS)["DEN"] == {"spread": 6.5, "team_total": 18.5, "source": "odds_api"}


def test_team_lines_full_names_normalized():
    assert "LA" in team_lines(EVENTS) and "SEA" in team_lines(EVENTS)


def test_event_without_markets_skipped():
    assert "DET" not in team_lines(EVENTS)


def test_lines_from_schedule_home_favored():
    assert lines_from_schedule({"spread": 3.0, "total": 47.0}, True) == {"spread": -3.0, "team_total": 25.0, "source": "nflverse"}


def test_lines_from_schedule_away():
    assert lines_from_schedule({"spread": 3.0, "total": 47.0}, False)["team_total"] == 22.0


def test_lines_from_schedule_missing():
    assert lines_from_schedule({"spread": None, "total": None}, True) == "unavailable"


def test_team_lines_uses_earliest_game_per_team():
    later = {"home_team": "Kansas City Chiefs", "away_team": "Las Vegas Raiders", "commence_time": "2026-12-27T18:00:00Z",
             "bookmakers": [{"key": "dk", "markets": [
                 {"key": "spreads", "outcomes": [{"name": "Kansas City Chiefs", "point": -10.0}, {"name": "Las Vegas Raiders", "point": 10.0}]},
                 {"key": "totals", "outcomes": [{"name": "Over", "point": 40.0}, {"name": "Under", "point": 40.0}]}]}]}
    events = [{**e, "commence_time": "2026-12-20T18:00:00Z"} for e in EVENTS] + [later]
    assert team_lines(events)["KC"]["spread"] == -6.5
