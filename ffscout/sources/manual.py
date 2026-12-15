"""Fallback when Yahoo refuses access: roster from roster.txt, pickup pool from Sleeper."""
from datetime import datetime, timedelta

import polars as pl

from ffscout.sources.nflverse import _kickoff_utc
from ffscout.sources.sleeper import _team, name_key, projection
from ffscout.teams import norm_team

FANTASY_POS = ("QB", "RB", "WR", "TE", "K")


class RosterError(ValueError):
    pass


def _entry(sid: str, name: str, pos: str, team: str, slot: str | None, owner: str) -> dict:
    return {"yahoo_id": sid, "name": name, "pos": pos, "nfl_team": team, "slot": slot, "owner": owner,
            "waiver_clears": None}


def parse_roster(text: str, players: dict) -> list[dict]:
    """Lines like `QB Josh Allen`, `WR Mike Williams, PIT`, `DEF KC`, `BN ...`, `IR ...`; `#` starts a comment."""
    out = []
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        slot, _, rest = line.partition(" ")
        name, _, team_hint = (s.strip() for s in rest.partition(","))
        if not name:
            raise RosterError(f"line {n}: expected `SLOT Player Name`, got {raw!r}")
        try:
            team = norm_team(name)  # a defense, by team code or full name
            out.append(_entry(team, f"{team} Defense", "DEF", team, slot.upper(), "me"))
            continue
        except KeyError:
            pass
        hits = [p for p in players.values() if p.get("position") in FANTASY_POS and p.get("full_name")
                and name_key(p["full_name"]) == name_key(name) and _team(p)
                and (not team_hint or _team(p) == norm_team(team_hint))]
        if not hits:
            raise RosterError(f"line {n}: no current NFL player named {name!r}" + (f" on {team_hint}" if team_hint else ""))
        if len(hits) > 1:
            teams = ", ".join(sorted(_team(p) for p in hits))
            raise RosterError(f"line {n}: {name!r} matches players on {teams}; add the team, e.g. `{slot} {name}, {_team(hits[0])}`")
        p = hits[0]
        out.append(_entry(p["player_id"], p["full_name"], p["position"], _team(p), slot.upper(), "me"))
    return out


# shortcut: rough count of players at each position already rostered in a ~12-team league; replace with real
# Yahoo free agents once the app is approved.
LIKELY_ROSTERED = {"QB": 14, "RB": 30, "WR": 40, "TE": 14, "K": 12, "DEF": 12}


def pool_from_sleeper(players: dict, roster: list[dict], projections: dict, scoring: str, per_pos: int = 25,
                      likely_rostered: dict | None = None) -> list[dict]:
    """Best players not on your roster, after skipping the top ones per position that are surely rostered elsewhere."""
    skip = LIKELY_ROSTERED if likely_rostered is None else likely_rostered
    taken = {(r["name"], r["nfl_team"], r["pos"]) for r in roster}
    cands = [_entry(p["player_id"], p["full_name"], p["position"], t, None, "check")
             for p in players.values() if p.get("position") in FANTASY_POS and p.get("full_name") and (t := _team(p))]
    cands += [_entry(p["player_id"], f"{t} Defense", "DEF", t, None, "check")
              for p in players.values() if p.get("position") == "DEF" and (t := _team(p))]
    out = []
    for pos in (*FANTASY_POS, "DEF"):
        ranked = sorted((c for c in cands if c["pos"] == pos and (c["name"], c["nfl_team"], pos) not in taken),
                        key=lambda c: -(projection(projections.get(c["yahoo_id"], {}), scoring) or 0))
        n = skip.get(pos, 0)
        out += ranked[n:n + per_pos]
    return out


def current_week(schedule: pl.DataFrame, season: int, now_utc: datetime) -> int:
    """Earliest regular-season week with a game kicking off after (now - 6h), so a week ends after Monday night."""
    cutoff = now_utc - timedelta(hours=6)
    weeks = [w for w, d, t in schedule.filter((pl.col("season") == season) & (pl.col("game_type") == "REG"))
             .select("week", "gameday", "gametime").iter_rows()
             if d and t and datetime.fromisoformat(_kickoff_utc(d, t)) > cutoff]
    return min(weeks) if weeks else int(schedule["week"].max())
