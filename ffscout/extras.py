"""Extras around the lineup: phone alerts, coming weeks, trending adds and streaming options."""
import math
from datetime import datetime
from zoneinfo import ZoneInfo

import requests

from ffscout.sources.sleeper import _team, name_key

PICKUP_TAGS = {"FA": "add now", "W": "waivers", "check": "check availability"}
FANTASY_POS = ("QB", "RB", "WR", "TE", "K", "DEF")


# ---------- phone alerts ----------

def new_alerts(moves: list[dict], week: int, sent: set[str], tz: str) -> list[tuple[str, str, str]]:
    """(key, title, body) for each injured starter not alerted yet this week."""
    out = []
    for m in moves:
        if m["kind"] != "out":
            continue
        s = m["starter"]
        status = s["injury"]["status"]
        key = f'{week}:{s["yahoo_id"]}:{status}'
        if key in sent:
            continue
        if m["bench"]:
            do = f'Start {m["bench"]["name"]} instead.'
        elif m["pickup"]:
            p = m["pickup"]["facts"]
            do = f'Add {p["name"]} ({PICKUP_TAGS.get(p["owner"], "waivers")}).'
        else:
            do = "No bench option; check the page for pickups."
        lock = datetime.fromisoformat(m["locks_utc"]).astimezone(ZoneInfo(tz)).strftime("%a %-I:%M %p")
        out.append((key, f'{s["name"]} is {status}', f"{do} Locks {lock}."))
    return out


def send_ntfy(topic: str, title: str, body: str) -> None:
    r = requests.post(f"https://ntfy.sh/{topic}", data=body.encode(),
                      headers={"Title": title, "Priority": "high", "Tags": "football"}, timeout=15)
    r.raise_for_status()


# ---------- coming weeks ----------

def tier(rank: int | None) -> str | None:
    """Rank 1 = defense allowing the most points to the position."""
    if rank is None:
        return None
    return "soft" if rank <= 8 else "tough" if rank >= 25 else None


def coming_weeks(roster: list[dict], games_by_week: dict[int, dict], ranks: dict) -> dict[str, list[dict]]:
    out = {}
    for f in roster:
        if f["slot"] in ("BN", "IR"):
            continue
        rows = []
        for w in sorted(games_by_week):
            g = games_by_week[w].get(f["nfl_team"])
            if not g:
                rows.append({"week": w, "bye": True})
                continue
            rank = (ranks.get((g["opponent"], f["pos"])) or {}).get("def_rank_vs_pos")
            rows.append({"week": w, "opp": g["opponent"], "home": g["home"], "tier": tier(rank)})
        out[f["yahoo_id"]] = rows
    return out


# ---------- trending adds ----------

def trending(raw: list[dict], players: dict, roster: list[dict], flagged_positions: set[str], limit: int = 6) -> list[dict]:
    mine = {(name_key(r["name"]), r["nfl_team"]) for r in roster}
    out = []
    for t in raw:
        p = players.get(t["player_id"])
        if not p or p.get("position") not in FANTASY_POS or not (team := _team(p)):
            continue
        name = f"{team} Defense" if p["position"] == "DEF" else p.get("full_name")
        if not name or (name_key(name), team) in mine:
            continue
        out.append({"name": name, "pos": p["position"], "team": team, "adds": t["count"]})
    out.sort(key=lambda t: t["pos"] not in flagged_positions)  # stable: keeps Sleeper's most-added order
    return out[:limit]


# ---------- streaming defense and kicker ----------

def streamers(pool: list[dict], n: int = 3) -> dict[str, list[dict]]:
    return {pos: sorted((p for p in pool if p["pos"] == pos and p["game"]["status"] == "upcoming"
                         and p["projection"] is not None), key=lambda p: -p["projection"])[:n]
            for pos in ("DEF", "K")}


# ---------- opponent ----------

MATCHUP_SPREAD = 28.0  # shortcut: fixed spread of the score difference; replace with per-player ranges once tested


def _starters_total(team: list[dict]) -> float:
    out = {"Out", "IR", "Doubtful", "Sus", "PUP"}
    return round(sum(f["projection"] or 0 for f in team if f["slot"] not in ("BN", "IR")
                     and not (isinstance(f.get("injury"), dict) and f["injury"].get("status") in out)), 1)


def matchup(mine: list[dict], theirs: list[dict], name: str) -> dict:
    me, them = _starters_total(mine), _starters_total(theirs)
    win = 0.5 * (1 + math.erf((me - them) / MATCHUP_SPREAD / math.sqrt(2)))
    return {"name": name, "me": me, "them": them, "win": round(win * 100),
            "starters": [f for f in theirs if f["slot"] not in ("BN", "IR")]}


def opponent_name(text: str) -> str:
    first = text.strip().splitlines()[0].strip() if text.strip() else ""
    return first.lstrip("#").strip() if first.startswith("#") and first.lstrip("#").strip() else "Your opponent"
