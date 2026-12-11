import json
from datetime import datetime, timezone
from pathlib import Path

from ffscout.facts import build_facts
from ffscout.sources.sleeper import index_by_yahoo

PLAYERS = json.loads((Path(__file__).parent / "fixtures/sleeper_players.json").read_text())
KICK = "2026-12-20T18:00:00+00:00"
BEFORE = datetime(2026, 12, 18, tzinfo=timezone.utc)
AFTER_KICK = datetime(2026, 12, 20, 19, tzinfo=timezone.utc)


def p(yid, name, pos, team, slot="WR", owner="me"):
    return {"yahoo_id": yid, "name": name, "pos": pos, "nfl_team": team, "slot": slot, "owner": owner, "waiver_clears": None}


KC_RB2 = p("35002", "KC Backup RB", "RB", "KC", "RB")
KC_WR = p("35003", "KC WR Out", "WR", "KC")
DET_WR = p("777", "Lions WR", "WR", "DET")
JAX_DEF = p("100030", "Jacksonville", "DEF", "JAX", "DEF")
UNKNOWN_K = p("999", "Mystery K", "K", "DEN", "K")

GAMES = {
    "KC": {"opponent": "DEN", "home": True, "kickoff_utc": KICK, "venue_team": "KC", "roof": "outdoors", "rest_days": 7, "spread": None, "total": None},
    "DEN": {"opponent": "KC", "home": False, "kickoff_utc": KICK, "venue_team": "KC", "roof": "outdoors", "rest_days": 7, "spread": None, "total": None},
    "DET": {"opponent": "CHI", "home": True, "kickoff_utc": KICK, "venue_team": "DET", "roof": "dome", "rest_days": 7, "spread": 3.0, "total": 47.0},
    "JAX": {"opponent": "TEN", "home": False, "kickoff_utc": KICK, "venue_team": "TEN", "roof": "outdoors", "rest_days": 7, "spread": 1.0, "total": 40.0},
}
WX = {"wind_mph": 21.3, "precip_mm": 0.4, "snow_cm": 0.0, "temp_f": 29.5}
REST = dict(
    sleeper_by_yahoo=index_by_yahoo(PLAYERS), sleeper_all=PLAYERS,
    projections={"103": {"pts_ppr": 12.0}, "102": {"pts_ppr": 7.0}, "JAX": {"pts_ppr": 6.0}}, scoring="ppr",
    def_ranks={("DEN", "WR"): {"def_rank_vs_pos": 30, "pts_allowed_avg": 28.0}},
    stats_fn=lambda gsis, name, team: {"games_missed_last_4": 0, "weeks_since_return": None},
    forecasts_fn=lambda venue, kick: WX,
    lines={"KC": {"spread": -6.5, "team_total": 25.0, "source": "odds_api"}},
)


def one(lst):
    assert len(lst) == 1
    return lst[0]


def build(players, **over):
    kw = {**REST, "games": GAMES, "now_utc": BEFORE, **over}
    return build_facts(players, **kw)


def test_full_record():
    f = one(build([KC_WR]))
    assert f["game"] == {"status": "upcoming", "opponent": "DEN", "home": True, "kickoff_utc": KICK, "venue_team": "KC", "roof": "outdoors"}
    assert f["injury"] == {"status": "Out", "body_part": "Foot", "practice": None}
    assert f["matchup"] == {"def_rank_vs_pos": 30, "pts_allowed_avg": 28.0}
    assert f["weather"] == WX and f["lines"]["team_total"] == 25.0 and f["projection"] == 12.0
    assert f["travel"] == {"miles": 0, "tz_shift_hours": 0, "rest_days": 7}
    assert f["owner"] == "me" and f["slot"] == "WR"


def test_teammates_out_excludes_self_and_finds_starter():
    assert [t["name"] for t in one(build([KC_RB2]))["teammates_out"]] == ["Isiah Pacheco"]
    assert one(build([KC_WR]))["teammates_out"] == []


def test_bye_player():
    f = one(build([KC_WR], games={}))
    assert f["game"] == {"status": "bye"} and f["weather"] == "unavailable" and f["lines"] == "unavailable" and f["travel"] == "unavailable"


def test_played_game():
    assert one(build([KC_WR], now_utc=AFTER_KICK))["game"]["status"] == "played"


def test_dome_is_indoor():
    assert one(build([DET_WR]))["weather"] == "indoor"


def test_lines_fall_back_to_schedule():
    assert one(build([DET_WR]))["lines"]["source"] == "nflverse"


def test_defense_record_builds():
    f = one(build([JAX_DEF]))
    assert f["injury"] == "unavailable" and f["pos"] == "DEF" and f["matchup"] == "unavailable" and f["projection"] == 6.0


def test_unmapped_player_builds():
    def no_id(gsis, name, team):
        raise LookupError(name)
    f = one(build([UNKNOWN_K], stats_fn=no_id))
    assert f["injury"] == "unavailable" and f["projection"] is None and f["recent_return"] == "unavailable"


def test_source_down_marks_unavailable():
    f = one(build([KC_WR], lines=None, def_ranks=None, forecasts_fn=None, stats_fn=None))
    assert f["lines"] == "unavailable" and f["matchup"] == "unavailable" and f["weather"] == "unavailable" and f["recent_return"] == "unavailable"


def test_forecast_error_marks_only_that_player():
    def boom(venue, kick):
        raise RuntimeError("x")
    assert one(build([KC_WR], forecasts_fn=boom))["weather"] == "unavailable"


def test_name_fallback_when_no_yahoo_id_mapping():
    seen = []
    f = one(build([p("555", "No Yahoo Kicker", "K", "JAX", "K")],
                  stats_fn=lambda gsis, name, team: seen.append((gsis, name, team)) or {"games_missed_last_4": 1, "weeks_since_return": 1}))
    assert f["injury"] == {"status": None, "body_part": None, "practice": None}
    assert seen == [(None, "No Yahoo Kicker", "JAX")] and f["recent_return"]["games_missed_last_4"] == 1
