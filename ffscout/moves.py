"""Lineup moves: what to change in your lineup, using your bench first and pickups second."""
from ffscout.score import BENCH_SLOTS, player_score

MIN_GAIN = 1.0  # projected points a bench player must add before we suggest a swap
OUT_STATUSES = {"Out", "IR", "Doubtful", "Sus", "PUP"}
SLOT_LETTERS = {"Q": "QB", "W": "WR", "R": "RB", "T": "TE"}


def eligible(slot: str) -> set[str]:
    if "/" in slot:  # flex slots like W/R/T or Q/W/R/T
        return {SLOT_LETTERS[c] for c in slot.split("/") if c in SLOT_LETTERS}
    return {slot}


def _is_out(f: dict) -> bool:
    return isinstance(f["injury"], dict) and f["injury"].get("status") in OUT_STATUSES


def lineup_moves(roster: list[dict], flags: list[dict], reps: dict) -> list[dict]:
    by_id: dict[str, list[dict]] = {}
    for fl in flags:
        by_id.setdefault(fl["yahoo_id"], []).append(fl)
    score = {f["yahoo_id"]: 0.0 if _is_out(f) else player_score(f["projection"], by_id.get(f["yahoo_id"], []))
             for f in roster}
    upcoming = [f for f in roster if f["game"]["status"] == "upcoming"]
    starters = sorted((f for f in upcoming if f["slot"] not in BENCH_SLOTS),
                      key=lambda f: (f["game"]["kickoff_utc"], score[f["yahoo_id"]]))
    bench = [f for f in upcoming if f["slot"] == "BN" and not _is_out(f)]
    used, moves = set(), []
    for s in starters:
        sid = s["yahoo_id"]
        reds = [fl["reason"] for fl in by_id.get(sid, []) if fl["color"] == "red"]
        options = sorted((b for b in bench if b["yahoo_id"] not in used and b["pos"] in eligible(s["slot"])),
                         key=lambda b: -score[b["yahoo_id"]])
        best = options[0] if options else None
        gain = round(score[best["yahoo_id"]] - score[sid], 1) if best else None
        pickup = (reps.get(sid) or [None])[0]
        if _is_out(s):
            kind, reason = "out", f'{s["injury"]["status"]}' + (f' ({s["injury"]["body_part"].lower()})' if s["injury"].get("body_part") else "")
        elif best and s["projection"] is not None and gain >= MIN_GAIN:
            kind, reason = "swap", reds[0] if reds else ""
        elif reds and pickup:
            kind, reason, best = "look", reds[0], None
        else:
            continue
        if best:
            used.add(best["yahoo_id"])
        kicks = [s["game"]["kickoff_utc"]] + ([best["game"]["kickoff_utc"]] if best else [])
        moves.append({"kind": kind, "slot": s["slot"], "starter": s, "bench": best, "pickup": pickup,
                      "delta": gain if kind == "swap" else None, "reason": reason, "locks_utc": min(kicks)})
    return sorted(moves, key=lambda m: m["locks_utc"])
