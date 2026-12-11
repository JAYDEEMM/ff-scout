import requests

from ffscout.teams import norm_team


def fetch_odds(api_key: str) -> list:
    r = requests.get("https://api.the-odds-api.com/v4/sports/americanfootball_nfl/odds", timeout=30, params={
        "apiKey": api_key, "regions": "us", "markets": "spreads,totals", "oddsFormat": "american"})
    r.raise_for_status()
    return r.json()


def team_lines(events: list) -> dict[str, dict]:
    out = {}
    # The API also lists later weeks' games; keep each team's earliest game.
    for ev in sorted(events, key=lambda e: e.get("commence_time", "")):
        for book in ev.get("bookmakers", []):
            m = {mk["key"]: mk["outcomes"] for mk in book.get("markets", [])}
            if "spreads" in m and "totals" in m:
                total = m["totals"][0]["point"]
                for o in m["spreads"]:
                    if norm_team(o["name"]) in out:
                        continue
                    out[norm_team(o["name"])] = {"spread": o["point"], "team_total": (total - o["point"]) / 2,
                                                 "source": "odds_api"}
                break
    return out


def lines_from_schedule(game: dict, home: bool) -> dict | str:
    if game.get("spread") is None or game.get("total") is None:
        return "unavailable"
    spread = -game["spread"] if home else game["spread"]  # nflverse spread_line = home margin
    return {"spread": spread, "team_total": (game["total"] - spread) / 2, "source": "nflverse"}
