GREEN_BONUS, RED_PENALTY = 0.08, 0.15
BENCH_SLOTS = {"BN", "IR"}


def player_score(projection: float | None, flags: list[dict]) -> float:
    greens = sum(f["color"] == "green" for f in flags)
    reds = sum(f["color"] == "red" for f in flags)
    return round(max(0.0, (projection or 0) * (1 + GREEN_BONUS * greens - RED_PENALTY * reds)), 2)


def replacements(roster: list[dict], pool: list[dict], flags: list[dict], n: int = 3) -> dict[str, list[dict]]:
    by_player: dict[str, list[dict]] = {}
    for f in flags:
        by_player.setdefault(f["yahoo_id"], []).append(f)
    out = {}
    for s in roster:
        if (s["slot"] in BENCH_SLOTS or s["game"]["status"] != "upcoming"
                or not any(f["color"] == "red" for f in by_player.get(s["yahoo_id"], []))):
            continue
        cands = [{"facts": p, "score": player_score(p["projection"], by_player.get(p["yahoo_id"], []))}
                 for p in pool if p["pos"] == s["pos"] and p["game"]["status"] == "upcoming"]
        out[s["yahoo_id"]] = sorted(cands, key=lambda c: -c["score"])[:n]
    return out
