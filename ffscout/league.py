"""League mode: every team's roster from league/<slug>.txt, this week's matchups from league/league.txt."""
import re
import unicodedata
from pathlib import Path

from ffscout.extras import opponent_name
from ffscout.sources.manual import RosterError, parse_roster


def slug(name: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().replace("'", "")
    return re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-") or "team"


def parse_league(text: str) -> dict:
    """Lines `Team A vs Team B` (or a team alone for a bye); `*` marks your team; `#` starts a comment."""
    mine, opp, order = None, {}, []
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip() if not raw.strip().startswith("#") else ""
        if not line:
            continue
        names = [n.strip() for n in re.split(r"\s+vs\.?\s+", line)]
        for i, n in enumerate(names):
            if n.startswith("*"):
                n = names[i] = n[1:].strip()
                mine = n
        a, b = (names + [None])[:2]
        opp[a] = b
        order.append(a)
        if b:
            opp[b] = a
            order.append(b)
    if not mine:
        raise RosterError("league.txt: put * before your team's name, e.g. `*My Team vs Their Team`")
    return {"mine": mine, "opp": opp, "order": order}


def load_league(folder: Path, players: dict) -> list[dict]:
    lg = parse_league((folder / "league.txt").read_text())
    files = {}
    for f in sorted(folder.glob("*.txt")):
        if f.name != "league.txt":
            text = f.read_text()
            files[opponent_name(text)] = (f, text)
    missing = [n for n in lg["order"] if n not in files]
    if missing:
        raise RosterError(f"no team file whose first line is `# {missing[0]}`")
    extra = [n for n in files if n not in lg["opp"]]
    if extra:
        raise RosterError(f"{files[extra[0]][0].name}: {extra[0]} is not in league.txt")
    teams = []
    for name in lg["order"]:
        path, text = files[name]
        try:
            roster = parse_roster(text, players)
        except RosterError as e:
            raise RosterError(f"{path.name} {e}") from None
        teams.append({"name": name, "slug": slug(name), "path": path, "roster": roster,
                      "opp": lg["opp"][name], "mine": name == lg["mine"]})
    return teams
