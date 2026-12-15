from pathlib import Path

from ffscout.config import Config, write_oauth_file
from ffscout.teams import norm_team

POSITIONS = ("QB", "RB", "WR", "TE", "K", "DEF")
POOL_PER_POS = 25
RECEPTION_STAT_ID = 11


def connect(cfg: Config, oauth_path: Path):
    import yahoo_fantasy_api as yfa
    from yahoo_oauth import OAuth2
    write_oauth_file(cfg, oauth_path)  # always from .env, so a re-run sign-in takes effect
    sc = OAuth2(None, None, from_file=str(oauth_path))
    game = yfa.Game(sc, "nfl")
    return game.to_league(f"{game.game_id()}.l.{cfg.league_id}")


def _player(raw: dict, teams: dict, owner: str, slot: str | None) -> dict | None:
    pos = next((p for p in raw["eligible_positions"] if p in POSITIONS), None)
    team = teams.get(str(raw["player_id"]))
    if pos is None or not team:
        return None
    try:
        nfl_team = norm_team(team)
    except KeyError:  # e.g. "FA" for a released player: skip him, not the whole fetch
        return None
    return {"yahoo_id": str(raw["player_id"]), "name": raw["name"], "pos": pos, "nfl_team": nfl_team,
            "slot": slot, "owner": owner, "waiver_clears": None}


def roster_players(raw_roster: list, teams: dict[str, str]) -> list[dict]:
    return [p for r in raw_roster if (p := _player(r, teams, "me", r["selected_position"]))]


def pool_players(free_agents: list, waivers: list, teams: dict[str, str]) -> list[dict]:
    # shortcut: yahoo_fantasy_api doesn't expose waiver clear dates, so waiver_clears stays None
    return [p for owner, rows in (("FA", free_agents), ("W", waivers))
            for r in rows if (p := _player(r, teams, owner, None))]


def scoring_type(settings: dict) -> str:
    for s in settings.get("stat_modifiers", {}).get("stats", []):
        if int(s["stat"]["stat_id"]) == RECEPTION_STAT_ID:
            v = float(s["stat"]["value"])
            return "ppr" if v >= 1 else "half" if v > 0 else "std"
    return "std"


def fetch_all(lg) -> dict:
    roster = lg.to_team(lg.team_key()).roster()
    fas = [p for pos in POSITIONS
           for p in sorted(lg.free_agents(pos), key=lambda r: -(r.get("percent_owned") or 0))[:POOL_PER_POS]]
    waivers = lg.waivers()
    ids = list({r["player_id"] for r in roster + fas + waivers})
    teams = {str(d["player_id"]): d["editorial_team_abbr"] for d in lg.player_details(ids)}
    return {"roster": roster_players(roster, teams), "pool": pool_players(fas, waivers, teams),
            "scoring": scoring_type(lg.settings()), "week": lg.current_week()}
