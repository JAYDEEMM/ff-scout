import csv
import math
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

_ROWS = {r["team"]: r for r in csv.DictReader((Path(__file__).parent.parent / "data/stadiums.csv").open())}
ALL_TEAMS = sorted(_ROWS)

_ALIASES = {"JAC": "JAX", "LAR": "LA", "STL": "LA", "WSH": "WAS", "LVR": "LV", "OAK": "LV",
            "SD": "LAC", "KAN": "KC", "GNB": "GB", "NWE": "NE", "NOR": "NO", "SFO": "SF", "TAM": "TB"}
_ALIASES.update({r["name"].upper(): t for t, r in _ROWS.items()})


def norm_team(raw: str) -> str:
    key = raw.strip().upper()
    if key in _ROWS:
        return key
    return _ALIASES[key]  # KeyError on unknown: callers treat it as "can't join"


def stadium(team: str) -> dict:
    r = _ROWS[team]
    return {"lat": float(r["lat"]), "lon": float(r["lon"]), "tz": r["tz"], "roof": r["roof"]}


def _miles(a: dict, b: dict) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (a["lat"], a["lon"], b["lat"], b["lon"]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 3958.8 * 2 * math.asin(math.sqrt(h))


def travel(team: str, venue_team: str, rest_days: int, when: datetime | None = None) -> dict:
    # shortcut: venue = home team's stadium; international/neutral-site games get the wrong venue
    home, venue = stadium(team), stadium(venue_team)
    when = when or datetime.now()
    off = lambda tz: when.replace(tzinfo=ZoneInfo(tz)).utcoffset().total_seconds() / 3600
    return {"miles": round(_miles(home, venue)), "tz_shift_hours": round(off(venue["tz"]) - off(home["tz"])),
            "rest_days": rest_days}
