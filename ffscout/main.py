import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from ffscout import diff, extras, flags, render, score
from ffscout.config import Config, load_config
from ffscout.moves import lineup_moves
from ffscout.facts import build_facts
from ffscout.sources import manual, nflverse, odds, sleeper, weather, yahoo
from ffscout.teams import stadium

POOL_SEND_PER_POS = 8


def should_run(now_utc: datetime, kickoffs_utc: list[datetime], tz: str) -> bool:
    # shortcut: relies on the */30 cron landing in each 30-min window; GitHub cron can be late — if runs get skipped, widen windows and dedupe via state/last_run.
    local = now_utc.astimezone(ZoneInfo(tz))
    if local.hour == 7 and local.minute < 30:
        return True
    return any(timedelta(minutes=60) <= k - now_utc < timedelta(minutes=90) for k in kickoffs_utc)


def baseline_state(prev: dict | None, week: int, today: str, flags_now: list[dict]) -> dict:
    """Changes are shown against the last run of an earlier day in the same week."""
    if not prev or prev.get("week") != week:
        baseline = []
    elif prev["date"] != today:
        baseline = prev["flags"]
    else:
        baseline = prev["baseline"]
    return {"week": week, "date": today, "flags": flags_now, "baseline": baseline}


def make_client(cfg: Config):
    from google import genai
    return genai.Client(api_key=cfg.gemini_api_key)


def _try(label: str, unavailable: list[str], fn, *args):
    try:
        return fn(*args)
    except Exception as e:
        print(f"{label} failed: {e}", file=sys.stderr)
        unavailable.append(label)
        return None


def _send_alerts(cfg: Config, moves: list[dict], week: int, path: Path) -> None:
    """Push each injured-starter alert once; a failed send is retried on the next run."""
    sent = set(json.loads(path.read_text())) if path.exists() else set()
    sent = {k for k in sent if k.startswith(f"{week}:")}  # forget earlier weeks
    for key, title, body in extras.new_alerts(moves, week, sent, cfg.tz):
        try:
            extras.send_ntfy(cfg.ntfy_topic, title, body)
            sent.add(key)
        except Exception as e:
            print(f"Alert failed: {e}", file=sys.stderr)
    path.write_text(json.dumps(sorted(sent)))


def run(cfg: Config, *, force: bool, out_dir: Path, state_dir: Path, now: datetime | None = None,
        roster_path: Path = Path("roster.txt"), opponent_path: Path = Path("opponent.txt")) -> int:
    now = now or datetime.now(timezone.utc)
    season = now.year if now.month >= 3 else now.year - 1
    try:
        sched = nflverse.load_schedule(season)
    except Exception as e:
        print(f"Schedule failed, keeping previous page: {e}", file=sys.stderr)
        return 1
    kickoffs = [datetime.fromisoformat(nflverse._kickoff_utc(d, t)) for d, t in sched.select("gameday", "gametime").iter_rows()
                if d and t]
    if not force and not should_run(now, kickoffs, cfg.tz):
        print("Not a scheduled window; nothing to do.")
        return 0
    unavailable, notes = [], []
    try:
        y = yahoo.fetch_all(yahoo.connect(cfg, Path("oauth2.json")))
    except Exception as e:
        if not roster_path.exists():
            print(f"Yahoo failed and there is no {roster_path}, keeping previous page: {e}", file=sys.stderr)
            return 1
        print(f"Yahoo failed, using {roster_path}: {e}", file=sys.stderr)
        y = None
    players = _try("Injuries", unavailable, sleeper.fetch_players)
    week = y["week"] if y else manual.current_week(sched, season, now)
    projections = _try("Projections", unavailable, sleeper.fetch_projections, season, week)
    if y is None:
        if players is None:
            print("Roster file needs Sleeper's player list, which failed; keeping previous page.", file=sys.stderr)
            return 1
        try:
            mine = manual.parse_roster(roster_path.read_text(), players)
        except manual.RosterError as e:
            print(f"{roster_path} {e}; keeping previous page.", file=sys.stderr)
            return 1
        y = {"roster": mine, "pool": manual.pool_from_sleeper(players, mine, projections or {}, cfg.scoring),
             "scoring": cfg.scoring, "week": week}
        notes.append(f"Yahoo is not connected, so this uses {roster_path.name}. Pickups are the best players "
                     "not on your roster: check each is free in your league.")
    games = nflverse.week_games(sched, season, week)
    stats = _try("Matchups", unavailable, nflverse.load_stats, season)
    lines = _try("Betting lines", unavailable, lambda: odds.team_lines(odds.fetch_odds(cfg.odds_api_key))) \
        if cfg.odds_api_key else None

    forecasts: dict[str, dict] = {}

    def forecast_at(venue: str, kick: str):
        if venue not in forecasts:
            try:
                s = stadium(venue)
                forecasts[venue] = weather.fetch_forecast(s["lat"], s["lon"])
            except Exception:
                if "Weather" not in unavailable:
                    unavailable.append("Weather")
                raise
        return weather.at_kickoff(forecasts[venue], kick)

    stats_fn = None
    if stats is not None:
        gsis_lookup = nflverse.gsis_by_name(stats)

        def stats_fn(gsis: str | None, name: str, team: str):
            gsis = gsis or gsis_lookup.get((sleeper.name_key(name), team))
            if not gsis:
                raise LookupError(f"no nflverse id for {name}")
            return nflverse.recent_return(stats, gsis, nflverse.stats_team_weeks(stats, team), week)

    common = dict(sleeper_by_yahoo=sleeper.index_by_yahoo(players) if players else None, sleeper_all=players,
                  projections=projections, scoring=y["scoring"], games=games,
                  def_ranks=nflverse.def_ranks(stats, season, week) if stats is not None else None,
                  stats_fn=stats_fn, forecasts_fn=forecast_at, lines=lines, now_utc=now)
    roster = build_facts(y["roster"], **common)
    pool = build_facts(y["pool"], **common)

    if stats is not None:
        ranges = _try("Floor and ceiling", unavailable, nflverse.weekly_ranges, stats, season, y["scoring"]) or {}
        for f in roster + pool:  # nflverse has no kicking or team-defense points
            f["range"] = None if f["pos"] in ("K", "DEF") else ranges.get(gsis_lookup.get((sleeper.name_key(f["name"]), f["nfl_team"])))

    client = make_client(cfg)
    roster_flags = flags.flags_for(client, roster, cfg.gemini_model)
    error = flags.last_error
    red_positions = {f["pos"] for f in roster if f["slot"] not in score.BENCH_SLOTS and f["game"]["status"] == "upcoming"
                     and any(x["yahoo_id"] == f["yahoo_id"] and x["color"] == "red" for x in roster_flags)}
    # Only flag pool players who could replace a red starter, to keep each run to two small AI calls.
    to_send = [p for pos in sorted(red_positions)
               for p in sorted((p for p in pool if p["pos"] == pos and p["game"]["status"] == "upcoming"),
                               key=lambda p: -(p["projection"] or 0))[:POOL_SEND_PER_POS]]
    pool_flags = []
    if to_send:
        try:
            pool_flags = flags.validate(flags.request_flags(client, to_send, cfg.gemini_model), to_send)
        except Exception as e:
            print(f"Pool flags failed: {e}", file=sys.stderr)
    reps = score.replacements(roster, pool, roster_flags + pool_flags)
    ranks = common["def_ranks"] or {}
    coming = extras.coming_weeks(roster, {w: nflverse.week_games(sched, season, w)
                                          for w in range(week + 1, cfg.last_week + 1)}, ranks)
    if opponent_path.exists() and players:
        try:
            text = opponent_path.read_text()
            theirs = build_facts([{**o, "owner": "opp"} for o in manual.parse_roster(text, players)], **common)
            extra_matchup = extras.matchup(roster, theirs, extras.opponent_name(text))
        except manual.RosterError as e:
            notes.append(f"{opponent_path.name} {e}")
            extra_matchup = None
    else:
        extra_matchup = None
    raw_trending = _try("Trending adds", unavailable, sleeper.fetch_trending)
    extra = {"matchup": extra_matchup, "coming": coming, "streamers": extras.streamers(pool),
             "trending": extras.trending(raw_trending or [], players or {}, roster, red_positions)}

    state_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    prev_path = state_dir / "flags.json"
    state = baseline_state(json.loads(prev_path.read_text()) if prev_path.exists() else None, week,
                           now.astimezone(ZoneInfo(cfg.tz)).date().isoformat(), roster_flags)
    live = {f["yahoo_id"] for f in roster if f["game"]["status"] in ("upcoming", "bye")}
    changes = diff.changes([f for f in state["baseline"] if f["yahoo_id"] in live], roster_flags)
    if cfg.ntfy_topic:
        _send_alerts(cfg, lineup_moves(roster, roster_flags, reps), week, state_dir / "alerts.json")
    html = render.render(roster, roster_flags, reps, changes, generated_at=now, tz=cfg.tz,
                         unavailable=unavailable, error=error, notes=notes, extras=extra)
    (out_dir / "index.html").write_text(html)
    (state_dir / "facts.json").write_text(json.dumps(roster, indent=1))
    if error is None:  # a failed AI call would otherwise wipe the flags and show everything as gone, then new
        prev_path.write_text(json.dumps(state, indent=1))
    print(f"Wrote {out_dir / 'index.html'}: {len(roster)} players, {len(roster_flags)} flags, week {week}")
    return 0


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the ff-scout page.")
    ap.add_argument("--force", action="store_true", help="run even outside the scheduled windows")
    args = ap.parse_args()
    sys.exit(run(load_config(), force=args.force, out_dir=Path("site"), state_dir=Path("state")))


if __name__ == "__main__":
    main()
