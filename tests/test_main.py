import dataclasses
import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as NS

import polars as pl
import pytest

import ffscout.main as m
from ffscout.config import load_config

CFG = load_config({"LEAGUE_ID": "1", "YAHOO_CLIENT_ID": "a", "YAHOO_CLIENT_SECRET": "b",
                   "YAHOO_REFRESH_TOKEN": "c", "GEMINI_API_KEY": "d"})
NOW = datetime(2026, 12, 18, 13, 10, tzinfo=timezone.utc)


def utc(s):
    return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)


def test_should_run_morning():
    assert m.should_run(utc("2026-12-16T13:10"), [], "America/Chicago")


def test_should_run_late_morning_build_when_not_built_today():
    # GitHub often starts scheduled runs hours late; the day's build still happens
    assert m.should_run(utc("2026-12-16T21:00"), [], "America/Chicago", last_built="2026-12-15")


def test_should_not_run_twice_a_day():
    assert not m.should_run(utc("2026-12-16T21:00"), [], "America/Chicago", last_built="2026-12-16")


def test_should_not_run_before_7am():
    assert not m.should_run(utc("2026-12-16T12:30"), [], "America/Chicago", last_built="2026-12-15")


def test_should_run_before_kickoff():
    assert m.should_run(utc("2026-12-20T16:45"), [utc("2026-12-20T18:00")], "America/Chicago", last_built="2026-12-20")


def test_should_run_up_to_3_hours_before_kickoff():
    assert m.should_run(utc("2026-12-20T15:10"), [utc("2026-12-20T18:00")], "America/Chicago", last_built="2026-12-20")


def test_should_not_run_midday():
    assert not m.should_run(utc("2026-12-16T19:00"), [utc("2026-12-20T18:00")], "America/Chicago", last_built="2026-12-16")


def test_should_not_run_after_kickoff():
    assert not m.should_run(utc("2026-12-20T18:30"), [utc("2026-12-20T18:00")], "America/Chicago", last_built="2026-12-20")


def test_late_scheduled_run_builds_every_team_once_a_day(env, tmp_path):
    d, st = league_dir(tmp_path), tmp_path / "state"
    afternoon = datetime(2026, 12, 18, 21, 0, tzinfo=timezone.utc)  # 3pm Central, no game near
    assert m.run_league(CFG, force=False, league_path=d, out_dir=tmp_path / "site", state_dir=st, now=afternoon) == 0
    assert (tmp_path / "site/beta/index.html").exists() and env.calls
    env.calls.clear()
    m.run_league(CFG, force=False, league_path=d, out_dir=tmp_path / "site2", state_dir=st, now=afternoon + timedelta(hours=1))
    assert env.calls == []  # already built today


SCHED = pl.DataFrame({
    "season": [2026], "game_type": ["REG"], "week": [16], "gameday": ["2026-12-20"], "gametime": ["13:00"],
    "away_team": ["DEN"], "home_team": ["KC"], "away_rest": [7], "home_rest": [7], "roof": ["outdoors"],
    "spread_line": [3.0], "total_line": [47.0], "location": ["Home"]})
STATS = pl.DataFrame({"player_id": ["00-9"], "player_display_name": ["KC WR"], "season": [2026], "season_type": ["REG"], "week": [14], "team": ["KC"],
                      "opponent_team": ["DEN"], "position": ["WR"], "fantasy_points_ppr": [10.0]})
ROSTER = [{"yahoo_id": "1", "name": "KC WR", "pos": "WR", "nfl_team": "KC", "slot": "WR", "owner": "me", "waiver_clears": None}]
POOL = [{"yahoo_id": "2", "name": "DEN WR", "pos": "WR", "nfl_team": "DEN", "slot": None, "owner": "FA", "waiver_clears": None}]
SLEEPER = {"s1": {"player_id": "s1", "full_name": "KC WR", "team": "KC", "position": "WR", "yahoo_id": 1, "gsis_id": "00-9",
                  "injury_status": "Questionable", "injury_body_part": "Ankle", "depth_chart_order": 1},
           "s2": {"player_id": "s2", "full_name": "DEN WR", "team": "DEN", "position": "WR", "yahoo_id": 2, "gsis_id": "00-8"}}


class FakeClient:
    def __init__(self):
        self.models = self
        self.calls = []

    def generate_content(self, **kw):
        facts = json.loads(kw["contents"])
        self.calls.append([f["yahoo_id"] for f in facts])
        out = [{"yahoo_id": f["yahoo_id"], "color": "red", "factor": "injury", "reason": "Questionable (ankle)",
                "evidence": ["injury.status"]} for f in facts if f["owner"] == "me"]
        return NS(text=json.dumps({"flags": out}))


@pytest.fixture
def env(monkeypatch):
    client = FakeClient()
    monkeypatch.setattr(m.yahoo, "connect", lambda cfg, path: "lg")
    monkeypatch.setattr(m.yahoo, "fetch_all", lambda lg: {"roster": ROSTER, "pool": POOL, "scoring": "ppr", "week": 16})
    monkeypatch.setattr(m.nflverse, "load_schedule", lambda season: SCHED)
    monkeypatch.setattr(m.nflverse, "load_stats", lambda season: STATS)
    monkeypatch.setattr(m.sleeper, "fetch_players", lambda: SLEEPER)
    monkeypatch.setattr(m.sleeper, "fetch_projections", lambda season, week: {"s2": {"pts_ppr": 11.0}})
    monkeypatch.setattr(m.weather, "fetch_forecast", lambda lat, lon: {"hourly": {
        "time": ["2026-12-20T18:00"], "wind_speed_10m": [5.0], "precipitation": [0.0], "snowfall": [0.0], "temperature_2m": [40.0]}})
    monkeypatch.setattr(m, "make_client", lambda cfg: client)
    monkeypatch.setattr(m.sleeper, "fetch_trending", lambda: [{"player_id": "s2", "count": 50}])
    monkeypatch.setattr(m, "TEAM_PAUSE_S", 0)
    return client


def test_run_full_writes_page_and_state(env, tmp_path):
    assert m.run(CFG, force=True, out_dir=tmp_path / "site", state_dir=tmp_path / "state", now=NOW) == 0
    h = (tmp_path / "site/index.html").read_text()
    assert "Questionable (ankle)" in h and "DEN WR" in h  # pickup shown under red starter
    assert json.loads((tmp_path / "state/flags.json").read_text())["flags"][0]["factor"] == "injury"
    assert env.calls == [["1"], ["2"]]  # roster call, then pool call for the red starter's position


def test_run_survives_weather_down(env, monkeypatch, tmp_path):
    monkeypatch.setattr(m.weather, "fetch_forecast", lambda lat, lon: (_ for _ in ()).throw(RuntimeError("down")))
    assert m.run(CFG, force=True, out_dir=tmp_path, state_dir=tmp_path, now=NOW) == 0
    assert "Weather unavailable" in (tmp_path / "index.html").read_text()


def test_run_yahoo_down_without_roster_file_writes_nothing(env, monkeypatch, tmp_path):
    monkeypatch.setattr(m.yahoo, "connect", lambda cfg, path: (_ for _ in ()).throw(RuntimeError("401")))
    assert m.run(CFG, force=True, out_dir=tmp_path, state_dir=tmp_path, now=NOW, roster_path=tmp_path / "none.txt") != 0
    assert not (tmp_path / "index.html").exists()


def test_run_gate_skips_quietly(env, tmp_path):
    midday = datetime(2026, 12, 16, 19, 0, tzinfo=timezone.utc)
    (tmp_path / "last_build.txt").write_text("2026-12-16")  # the day's build already ran
    assert m.run(CFG, force=False, out_dir=tmp_path, state_dir=tmp_path, now=midday) == 0
    assert not (tmp_path / "index.html").exists()


def _state(tmp_path, **kw):
    (tmp_path / "flags.json").write_text(json.dumps({"week": 16, "date": "2026-12-17", "flags": [], "baseline": [], **kw}))


OLD_WIND = {"yahoo_id": "1", "color": "red", "factor": "weather", "reason": "old wind", "evidence": []}


def test_run_diffs_against_yesterday(env, tmp_path):
    _state(tmp_path, flags=[OLD_WIND])
    m.run(CFG, force=True, out_dir=tmp_path, state_dir=tmp_path, now=NOW)
    assert "no longer: old wind" in (tmp_path / "index.html").read_text()


def test_second_run_same_day_keeps_yesterdays_baseline(env, tmp_path):
    _state(tmp_path, flags=[OLD_WIND])
    m.run(CFG, force=True, out_dir=tmp_path, state_dir=tmp_path, now=NOW)
    m.run(CFG, force=True, out_dir=tmp_path, state_dir=tmp_path, now=NOW.replace(hour=20))
    assert "no longer: old wind" in (tmp_path / "index.html").read_text()


def test_new_week_shows_no_changes(env, tmp_path):
    _state(tmp_path, week=15, flags=[OLD_WIND])
    m.run(CFG, force=True, out_dir=tmp_path, state_dir=tmp_path, now=NOW)
    assert "No changes" in (tmp_path / "index.html").read_text()


def test_played_players_flags_are_not_reported_gone(env, tmp_path):
    _state(tmp_path, flags=[OLD_WIND])
    after_kick = datetime(2026, 12, 20, 19, 0, tzinfo=timezone.utc)
    m.run(CFG, force=True, out_dir=tmp_path, state_dir=tmp_path, now=after_kick)
    assert "no longer" not in (tmp_path / "index.html").read_text()


def test_claude_failure_does_not_overwrite_flag_state(env, monkeypatch, tmp_path):
    _state(tmp_path, date="2026-12-18", flags=[OLD_WIND])
    monkeypatch.setattr(m, "make_client", lambda cfg: NS(models=NS(generate_content=lambda **kw: (_ for _ in ()).throw(RuntimeError("down")))))
    m.run(CFG, force=True, out_dir=tmp_path, state_dir=tmp_path, now=NOW)
    assert json.loads((tmp_path / "flags.json").read_text())["flags"] == [OLD_WIND]


def test_yahoo_refused_uses_roster_file(env, monkeypatch, tmp_path):
    monkeypatch.setattr(m.manual, "LIKELY_ROSTERED", {})
    monkeypatch.setattr(m.yahoo, "connect", lambda cfg, path: (_ for _ in ()).throw(RuntimeError("403 not authorized")))
    roster = tmp_path / "roster.txt"
    roster.write_text("WR KC WR\n")
    assert m.run(CFG, force=True, out_dir=tmp_path, state_dir=tmp_path, now=NOW, roster_path=roster) == 0
    h = (tmp_path / "index.html").read_text()
    assert "Yahoo is not connected" in h and "Check availability" in h and "DEN WR" in h


def test_bad_roster_file_keeps_previous_page(env, monkeypatch, tmp_path):
    monkeypatch.setattr(m.yahoo, "connect", lambda cfg, path: (_ for _ in ()).throw(RuntimeError("403")))
    roster = tmp_path / "roster.txt"
    roster.write_text("WR Nobody Real\n")
    assert m.run(CFG, force=True, out_dir=tmp_path, state_dir=tmp_path, now=NOW, roster_path=roster) == 1
    assert not (tmp_path / "index.html").exists()


def test_alert_for_out_starter_sent_once(env, monkeypatch, tmp_path):
    out = {**SLEEPER, "s1": {**SLEEPER["s1"], "injury_status": "Out"}}
    monkeypatch.setattr(m.sleeper, "fetch_players", lambda: out)
    sent = []
    monkeypatch.setattr(m.extras, "send_ntfy", lambda topic, title, body: sent.append((topic, title)))
    cfg = load_config({"LEAGUE_ID": "1", "YAHOO_CLIENT_ID": "a", "YAHOO_CLIENT_SECRET": "b",
                       "YAHOO_REFRESH_TOKEN": "c", "GEMINI_API_KEY": "d", "NTFY_TOPIC": "t0p"})
    for _ in range(2):
        assert m.run(cfg, force=True, out_dir=tmp_path / "site", state_dir=tmp_path / "state", now=NOW) == 0
    assert sent == [("t0p", "KC WR is Out")]


def test_alert_failure_keeps_page(env, monkeypatch, tmp_path):
    out = {**SLEEPER, "s1": {**SLEEPER["s1"], "injury_status": "Out"}}
    monkeypatch.setattr(m.sleeper, "fetch_players", lambda: out)

    def boom(*a):
        raise RuntimeError("ntfy down")
    monkeypatch.setattr(m.extras, "send_ntfy", boom)
    cfg = load_config({"LEAGUE_ID": "1", "YAHOO_CLIENT_ID": "a", "YAHOO_CLIENT_SECRET": "b",
                       "YAHOO_REFRESH_TOKEN": "c", "GEMINI_API_KEY": "d", "NTFY_TOPIC": "t0p"})
    assert m.run(cfg, force=True, out_dir=tmp_path / "site", state_dir=tmp_path / "state", now=NOW) == 0
    assert not (tmp_path / "state/alerts.json").exists() or "KC WR" not in (tmp_path / "state/alerts.json").read_text()


def test_page_shows_trending_and_coming_weeks(env, tmp_path):
    m.run(CFG, force=True, out_dir=tmp_path / "site", state_dir=tmp_path / "state", now=NOW)
    h = (tmp_path / "site/index.html").read_text()
    assert "Trending adds" in h and "Coming weeks" in h and "Week 17" in h


def test_opponent_file_adds_matchup(env, tmp_path):
    (tmp_path / "opponent.txt").write_text("# Rival Team\nWR DEN WR\n")
    m.run(CFG, force=True, out_dir=tmp_path / "site", state_dir=tmp_path / "state", now=NOW,
          opponent_path=tmp_path / "opponent.txt")
    h = (tmp_path / "site/index.html").read_text()
    assert "Rival Team" in h and "to win" in h


def league_dir(tmp_path):
    d = tmp_path / "league"
    d.mkdir()
    (d / "league.txt").write_text("*Alpha vs Beta\n")
    (d / "alpha.txt").write_text("# Alpha\nWR KC WR\n")
    (d / "beta.txt").write_text("# Beta\nWR DEN WR\n")
    return d


def test_league_run_builds_every_team_and_league_page(env, monkeypatch, tmp_path):
    out = {**SLEEPER, "s1": {**SLEEPER["s1"], "injury_status": "Out"}, "s2": {**SLEEPER["s2"], "injury_status": "Out"}}
    monkeypatch.setattr(m.sleeper, "fetch_players", lambda: out)
    sent = []
    monkeypatch.setattr(m.extras, "send_ntfy", lambda topic, title, body: sent.append(title))
    cfg = load_config({"LEAGUE_ID": "1", "YAHOO_CLIENT_ID": "a", "YAHOO_CLIENT_SECRET": "b",
                       "YAHOO_REFRESH_TOKEN": "c", "GEMINI_API_KEY": "d", "NTFY_TOPIC": "t"})
    assert m.run_league(cfg, force=True, league_path=league_dir(tmp_path), out_dir=tmp_path / "site",
                        state_dir=tmp_path / "state", now=NOW) == 0
    home = (tmp_path / "site/index.html").read_text()
    assert "Alpha" in home and "Beta" in home and 'value="alpha"' in home
    alpha = (tmp_path / "site/alpha/index.html").read_text()
    assert "Beta" in alpha and "to win" in alpha  # opponent from league.txt
    assert (tmp_path / "site/beta/index.html").exists()
    assert sent == ["KC WR is Out"]  # alerts only for your team


def test_league_pool_excludes_every_team(env, tmp_path):
    m.run_league(CFG, force=True, league_path=league_dir(tmp_path), out_dir=tmp_path / "site",
                 state_dir=tmp_path / "state", now=NOW)
    alpha = (tmp_path / "site/alpha/index.html").read_text()
    pickups = alpha[alpha.index("Pickups to check"):]
    assert "DEN WR" not in pickups[:pickups.index("</section>")]


def test_kickoff_run_rebuilds_only_your_team(env, tmp_path):
    d = league_dir(tmp_path)
    m.run_league(CFG, force=True, league_path=d, out_dir=tmp_path / "site", state_dir=tmp_path / "state", now=NOW)
    beta_before = (tmp_path / "site/beta/index.html").read_text()
    (tmp_path / "site").rename(tmp_path / "old-site")  # each Actions run starts with no site folder
    kickoff_window = datetime(2026, 12, 20, 16, 45, tzinfo=timezone.utc)
    (tmp_path / "state/last_build.txt").write_text("2026-12-20")  # that day's morning build already ran
    env.calls.clear()
    assert m.run_league(CFG, force=False, league_path=d, out_dir=tmp_path / "site",
                        state_dir=tmp_path / "state", now=kickoff_window) == 0
    assert (tmp_path / "site/beta/index.html").read_text() == beta_before
    assert "Updated Sun 10:45 AM" in (tmp_path / "site/alpha/index.html").read_text()
    assert all("2" not in c for c in env.calls)  # no AI call for Beta's roster


def test_league_file_error_keeps_previous_page(env, tmp_path):
    d = league_dir(tmp_path)
    (d / "beta.txt").write_text("# Beta\nWR Nobody Real\n")
    assert m.run_league(CFG, force=True, league_path=d, out_dir=tmp_path / "site",
                        state_dir=tmp_path / "state", now=NOW) == 1


def test_league_run_publishes_team_data_for_the_ask_bar(env, tmp_path):
    m.run_league(CFG, force=True, league_path=league_dir(tmp_path), out_dir=tmp_path / "site",
                 state_dir=tmp_path / "state", now=NOW)
    d = json.loads((tmp_path / "site/alpha/data.json").read_text())
    assert d["team"] == "Alpha" and d["week"] == 16 and d["updated"].startswith("2026-12-18")
    assert [p["name"] for p in d["roster"]] == ["KC WR"] and d["roster"][0]["flags"][0]["reason"] == "Questionable (ankle)"
    assert d["opponent"]["name"] == "Beta" and d["opponent"]["starters"][0]["name"] == "DEN WR"
    assert isinstance(d["moves"], list) and "free_agents" in d and "DEN WR" not in json.dumps(d["free_agents"])


def test_league_run_publishes_the_logo_files(env, tmp_path):
    m.run_league(CFG, force=True, league_path=league_dir(tmp_path), out_dir=tmp_path / "site",
                 state_dir=tmp_path / "state", now=NOW)
    for name in ("logo.jpg", "logo-mark.png", "favicon.png"):
        assert (tmp_path / "site" / name).stat().st_size > 0


def test_projection_change_vs_yesterday(env, monkeypatch, tmp_path):
    st, site = tmp_path / "state", tmp_path / "site"
    monkeypatch.setattr(m.sleeper, "fetch_projections", lambda season, week: {"s1": {"pts_ppr": 11.0}})
    m.run(CFG, force=True, out_dir=site, state_dir=st, now=NOW)
    assert all(f.get("proj_change") is None for f in json.loads((st / "facts.json").read_text()))  # no yesterday yet
    monkeypatch.setattr(m.sleeper, "fetch_projections", lambda season, week: {"s1": {"pts_ppr": 12.5}})
    m.run(CFG, force=True, out_dir=site, state_dir=st, now=NOW + timedelta(days=1))
    changed = [f for f in json.loads((st / "facts.json").read_text()) if f.get("proj_change") is not None]
    assert [f["proj_change"] for f in changed] == [1.5]
    assert [r["proj_change"] for r in json.loads((site / "data.json").read_text())["roster"] if r.get("proj_change")] == [1.5]
    monkeypatch.setattr(m.sleeper, "fetch_projections", lambda season, week: {"s1": {"pts_ppr": 13.0}})
    m.run(CFG, force=True, out_dir=site, state_dir=st, now=NOW + timedelta(days=1, hours=1))
    assert [f["proj_change"] for f in json.loads((st / "facts.json").read_text()) if f.get("proj_change")] == [2.0]


def test_injured_starter_gets_news_once_per_player(env, monkeypatch, tmp_path):
    asked = []
    monkeypatch.setattr(m.news, "fetch_news", lambda name, team, key: asked.append((name, team, key)) or
                        [{"title": "WR limited Thursday", "url": "https://espn.com/1", "source": "espn.com"}])
    cfg = dataclasses.replace(CFG, tavily_api_key="tv")
    m.run(cfg, force=True, out_dir=tmp_path / "site", state_dir=tmp_path / "state", now=NOW)
    assert asked == [("KC WR", "KC", "tv")]  # the Questionable starter only, not the healthy free agent
    assert "WR limited Thursday" in (tmp_path / "site/index.html").read_text()
    assert json.loads((tmp_path / "site/data.json").read_text())["roster"][0]["news"][0]["source"] == "espn.com"


def test_news_failure_still_builds_page(env, monkeypatch, tmp_path):
    monkeypatch.setattr(m.news, "fetch_news", lambda *a: (_ for _ in ()).throw(RuntimeError("down")))
    assert m.run(dataclasses.replace(CFG, tavily_api_key="tv"), force=True, out_dir=tmp_path, state_dir=tmp_path, now=NOW) == 0
    assert "News unavailable" in (tmp_path / "index.html").read_text()


def test_no_news_without_key(env, monkeypatch, tmp_path):
    monkeypatch.setattr(m.news, "fetch_news", lambda *a: pytest.fail("searched without a key"))
    assert m.run(CFG, force=True, out_dir=tmp_path, state_dir=tmp_path, now=NOW) == 0
