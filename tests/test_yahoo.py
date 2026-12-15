import json
from pathlib import Path

from ffscout.sources.yahoo import pool_players, roster_players, scoring_type

Y = json.loads((Path(__file__).parent / "fixtures/yahoo.json").read_text())


def test_roster_bench_and_ir_slots():
    assert {p["slot"] for p in roster_players(Y["roster"], Y["teams"])} == {"RB", "WR", "BN", "IR", "DEF"}


def test_roster_shape():
    p = roster_players(Y["roster"], Y["teams"])[0]
    assert p == {"yahoo_id": "30121", "name": "Christian McCaffrey", "pos": "RB", "nfl_team": "SF",
                 "slot": "RB", "owner": "me", "waiver_clears": None}


def test_roster_defense_team_normalized():
    assert next(p for p in roster_players(Y["roster"], Y["teams"]) if p["pos"] == "DEF")["nfl_team"] == "JAX"


def test_roster_ir_player_keeps_real_position():
    assert next(p for p in roster_players(Y["roster"], Y["teams"]) if p["slot"] == "IR")["pos"] == "WR"


def test_pool_marks_waivers():
    pool = pool_players(Y["free_agents"], Y["waivers"], Y["teams"])
    assert {p["owner"] for p in pool} == {"FA", "W"} and {p["nfl_team"] for p in pool} == {"WAS", "KC"}


def test_scoring_types():
    assert [scoring_type(Y[k]) for k in ("settings_half", "settings_ppr", "settings_std")] == ["half", "ppr", "std"]


def test_unknown_team_code_skips_player_not_whole_fetch():
    rows = Y["free_agents"] + [{"player_id": 60000, "name": "Released Guy", "position_type": "O", "eligible_positions": ["WR"], "percent_owned": 1, "status": ""}]
    pool = pool_players(rows, [], {**Y["teams"], "60000": "FA"})
    assert [p["name"] for p in pool] == ["FA WR"]


def test_connect_rewrites_oauth_file_from_config(tmp_path, monkeypatch):
    import json as _json
    import yahoo_fantasy_api, yahoo_oauth
    from ffscout.config import load_config
    from ffscout.sources.yahoo import connect
    monkeypatch.setattr(yahoo_oauth, "OAuth2", lambda *a, **k: None)
    monkeypatch.setattr(yahoo_fantasy_api, "Game", lambda sc, code: type("G", (), {"game_id": lambda s: "461", "to_league": lambda s, k: k})())
    path = tmp_path / "oauth2.json"
    path.write_text(_json.dumps({"refresh_token": "stale"}))
    cfg = load_config({"LEAGUE_ID": "9", "YAHOO_CLIENT_ID": "a", "YAHOO_CLIENT_SECRET": "b", "YAHOO_REFRESH_TOKEN": "fresh", "GEMINI_API_KEY": "g"})
    assert connect(cfg, path) == "461.l.9"
    assert _json.loads(path.read_text())["refresh_token"] == "fresh"
