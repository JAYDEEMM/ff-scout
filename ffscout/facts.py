"""Join every source into one JSON-able facts record per player.

PlayerFacts and Flag shapes are documented in docs/superpowers/plans/2026-12-11-ff-scout.md ("Shared shapes").
"""
from datetime import datetime
from typing import Callable

from ffscout.sources.odds import lines_from_schedule
from ffscout.sources.sleeper import index_by_name, injury, match, projection, teammates_out
from ffscout.teams import stadium, travel

NA = "unavailable"
INDOOR_ROOFS = {"dome", "closed", "open", "retractable"}  # shortcut: assumes retractable roofs closed in bad weather; fine for Dec
TEAMMATE_GROUPS = {"QB": {"WR", "TE"}, "RB": {"RB"}, "WR": {"WR", "TE"}, "TE": {"WR", "TE"}}


def _safe(fn: Callable, *args):
    try:
        return fn(*args)
    except Exception:
        return NA


def build_facts(players: list[dict], *, sleeper_by_yahoo: dict | None, sleeper_all: dict | None,
                projections: dict | None, scoring: str, games: dict, def_ranks: dict | None,
                stats_fn: Callable | None, forecasts_fn: Callable | None, lines: dict | None,
                now_utc: datetime) -> list[dict]:
    out = []
    by_name = index_by_name(sleeper_all) if sleeper_all else {}
    for p in players:
        team, pos = p["nfl_team"], p["pos"]
        rec = match(sleeper_by_yahoo or {}, by_name, p) if pos != "DEF" else None
        proj_key = team if pos == "DEF" else (rec or {}).get("player_id")
        proj_row = (projections or {}).get(proj_key) if proj_key else None
        f = {**p,
             "injury": injury(rec) if rec else NA,
             "recent_return": _safe(stats_fn, (rec or {}).get("gsis_id"), p["name"], team) if stats_fn and pos != "DEF" else NA,
             "teammates_out": [t for t in teammates_out(sleeper_all, team, TEAMMATE_GROUPS.get(pos, set()))
                               if t["name"] != (rec or {}).get("full_name")] if sleeper_all else [],
             "projection": projection(proj_row, scoring) if proj_row else None,
             "matchup": NA, "weather": NA, "travel": NA, "lines": NA}
        g = games.get(team)
        if g is None:
            f["game"] = {"status": "bye"}
        else:
            kick = datetime.fromisoformat(g["kickoff_utc"])
            f["game"] = {"status": "played" if kick <= now_utc else "upcoming", "opponent": g["opponent"],
                         "home": g["home"], "kickoff_utc": g["kickoff_utc"], "venue_team": g["venue_team"],
                         "roof": g["roof"]}
            if def_ranks is not None:
                f["matchup"] = def_ranks.get((g["opponent"], pos), NA)
            if g["roof"] in INDOOR_ROOFS or stadium(g["venue_team"])["roof"] in INDOOR_ROOFS:
                f["weather"] = "indoor"
            elif forecasts_fn:
                f["weather"] = _safe(forecasts_fn, g["venue_team"], g["kickoff_utc"])
            f["travel"] = travel(team, g["venue_team"], g["rest_days"], when=kick.replace(tzinfo=None))
            f["lines"] = (lines or {}).get(team) or lines_from_schedule(g, g["home"])
        out.append(f)
    return out
