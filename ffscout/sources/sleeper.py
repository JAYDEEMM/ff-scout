import json
import time
from pathlib import Path

import requests

from ffscout.teams import norm_team

CACHE = Path.home() / ".cache/ffscout/players.json"
OUT_STATUSES = {"Out", "IR", "Doubtful"}


def fetch_players() -> dict:
    if CACHE.exists() and time.time() - CACHE.stat().st_mtime < 86400:
        return json.loads(CACHE.read_text())
    r = requests.get("https://api.sleeper.app/v1/players/nfl", timeout=60)
    r.raise_for_status()
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(r.text)
    return r.json()


def index_by_yahoo(players: dict) -> dict[str, dict]:
    return {str(p["yahoo_id"]): p for p in players.values() if p.get("yahoo_id")}


def injury(rec: dict) -> dict:
    return {"status": rec.get("injury_status"), "body_part": rec.get("injury_body_part"),
            "practice": rec.get("practice_participation")}


def _team(p: dict) -> str | None:
    try:
        return norm_team(p["team"]) if p.get("team") else None
    except KeyError:
        return None


def teammates_out(players: dict, team: str, pos_group: set[str]) -> list[dict]:
    return [{"name": p.get("full_name"), "pos": p["position"], "status": p["injury_status"]}
            for p in players.values()
            if p.get("position") in pos_group and p.get("injury_status") in OUT_STATUSES
            and p.get("depth_chart_order") in (1, 2) and _team(p) == team]


def fetch_projections(season: int, week: int) -> dict[str, dict]:
    # shortcut: undocumented Sleeper endpoint; if it breaks, projection=None and scoring falls back to 0 — upgrade to a paid projection source next season.
    r = requests.get(f"https://api.sleeper.app/projections/nfl/{season}/{week}", timeout=60,
                     params={"season_type": "regular", "position[]": ["QB", "RB", "WR", "TE", "K", "DEF"]})
    r.raise_for_status()
    return {row["player_id"]: row.get("stats") or {} for row in r.json()}


def fetch_trending(hours: int = 24, limit: int = 50) -> list[dict]:
    """Players most added across Sleeper leagues: [{"player_id", "count"}], most added first."""
    r = requests.get("https://api.sleeper.app/v1/players/nfl/trending/add", timeout=30,
                     params={"lookback_hours": hours, "limit": limit})
    r.raise_for_status()
    return r.json()


def projection(proj_row: dict, scoring: str) -> float | None:
    return proj_row.get({"ppr": "pts_ppr", "half": "pts_half_ppr", "std": "pts_std"}[scoring])


SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "v"}


def name_key(name: str) -> str:
    words = "".join(c for c in name.lower() if c.isalnum() or c == " ").split()
    return " ".join(w for w in words if w not in SUFFIXES)


def index_by_name(players: dict) -> dict[tuple[str, str, str], dict]:
    return {(name_key(p["full_name"]), t, p.get("position")): p
            for p in players.values() if p.get("full_name") and (t := _team(p))}


def match(by_yahoo: dict, by_name: dict, p: dict) -> dict | None:
    # Sleeper's yahoo_id covers only ~30% of starters, so fall back to name + team + position
    return by_yahoo.get(p["yahoo_id"]) or by_name.get((name_key(p["name"]), p["nfl_team"], p["pos"]))
