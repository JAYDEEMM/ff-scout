import argparse
import functools
import json
import shutil
import time
from contextlib import contextmanager
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from ffscout import diff, extras, flags, league, render, score
from ffscout.config import Config, load_config
from ffscout.moves import OUT_STATUSES as OUT, lineup_moves
from ffscout.facts import build_facts
from ffscout.sources import manual, news, nflverse, odds, sleeper, weather, yahoo
from ffscout.teams import stadium

POOL_SEND_PER_POS = 8
# shortcut: Gemini's free tier allows only a few calls a minute; pausing between teams keeps a full league run
# (about two calls per team) under it. Drop it on a paid key.
ASSETS = Path(__file__).resolve().parent.parent / "assets"
TEAM_PAUSE_S = 15
NEWS_STATUSES = {"Questionable", "Doubtful", "Out"}  # IR, Sus and PUP news won't change a lineup this week
MAX_NEWS = 6  # Tavily searches per build; the free plan is ~1,000 a month


def morning_due(now_utc: datetime, tz: str, last_built: str | None) -> bool:
    """The day's full build: any run from 7am on, once per local day. GitHub often starts scheduled runs hours late."""
    local = now_utc.astimezone(ZoneInfo(tz))
    return local.hour >= 7 and last_built != local.date().isoformat()


def should_run(now_utc: datetime, kickoffs_utc: list[datetime], tz: str, last_built: str | None = None) -> bool:
    return morning_due(now_utc, tz, last_built) or any(timedelta(0) < k - now_utc <= timedelta(hours=3) for k in kickoffs_utc)


def _last_built(state_dir: Path) -> str | None:
    p = state_dir / "last_build.txt"
    return p.read_text().strip() if p.exists() else None


def _mark_built(state_dir: Path, now: datetime, tz: str) -> None:
    state_dir.mkdir(parents=True, exist_ok=True)
    (state_dir / "last_build.txt").write_text(now.astimezone(ZoneInfo(tz)).date().isoformat())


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


def _ask_data(team, week, now, roster, roster_flags, moves, reps, pool, extra, tz) -> dict:
    """What the Ask bar's Worker gives Gemini: one team's whole picture, small enough for one prompt."""
    def brief(f: dict) -> dict:
        inj = f["injury"].get("status") if isinstance(f.get("injury"), dict) else None
        return {"name": f["name"], "pos": f["pos"], "team": f["nfl_team"], "projection": f["projection"], "injury": inj}
    names = {f["yahoo_id"]: f["name"] for f in roster}
    m = extra.get("matchup")
    return {
        "team": team, "week": week, "updated": now.isoformat(),
        "roster": [{k: v for k, v in f.items() if k not in ("yahoo_id", "owner")}
                   | {"flags": [{"color": x["color"], "reason": x["reason"]} for x in roster_flags if x["yahoo_id"] == f["yahoo_id"]]}
                   for f in roster],
        "moves": [". ".join(render._move_text(mv, tz)[:2]) for mv in moves],
        "pickups": [brief(r["facts"]) | {"for": who} for r, who in render._pickups(roster, reps)],
        "free_agents": {pos: [brief(f) for f in sorted((f for f in pool if f["pos"] == pos and f["game"]["status"] == "upcoming"),
                                                         key=lambda f: -(f["projection"] or 0))[:5]]
                        for pos in ("QB", "RB", "WR", "TE", "K", "DEF")},
        "opponent": {"name": m["name"], "my_projected": m["me"], "their_projected": m["them"], "win_chance": m["win"],
                     "starters": [brief(f) for f in m["starters"]]} if m else None,
        "coming_weeks": {names[k]: v for k, v in extra.get("coming", {}).items() if k in names},
        "trending_adds": extra.get("trending", []),
    }


def run(cfg: Config, *, force: bool, out_dir: Path, state_dir: Path, now: datetime | None = None,
        roster_path: Path = Path("roster.txt"), opponent_path: Path = Path("opponent.txt"),
        league_rostered: list[dict] | None = None, alerts: bool = True, league: dict | None = None) -> int:
    """Build one team's page. With league_rostered (league mode) Yahoo is skipped and pickups are players on no
    team in the league files."""
    now = now or datetime.now(timezone.utc)
    season = now.year if now.month >= 3 else now.year - 1
    try:
        sched = nflverse.load_schedule(season)
    except Exception as e:
        print(f"Schedule failed, keeping previous page: {e}", file=sys.stderr)
        return 1
    kickoffs = [datetime.fromisoformat(nflverse._kickoff_utc(d, t)) for d, t in sched.select("gameday", "gametime").iter_rows()
                if d and t]
    if not force and not should_run(now, kickoffs, cfg.tz, _last_built(state_dir)):
        print("Not a scheduled window; nothing to do.")
        return 0
    unavailable, notes = [], []
    try:
        if league_rostered is not None:
            # shortcut: league mode always uses the league files; switch to Yahoo rosters once the app is approved
            raise RuntimeError("league mode")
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
        if league_rostered is None:
            pool = manual.pool_from_sleeper(players, mine, projections or {}, cfg.scoring)
            notes.append(f"Yahoo is not connected, so this uses {roster_path.name}. Pickups are the best players "
                         "not on your roster: check each is free in your league.")
        else:
            pool = manual.pool_from_sleeper(players, league_rostered, projections or {}, cfg.scoring, likely_rostered={})
            notes.append("Rosters come from the league files, updated by hand. Pickups are players on no team in "
                         "those files: confirm in Yahoo before you claim one.")
        y = {"roster": mine, "pool": pool, "scoring": cfg.scoring, "week": week}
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
             "trending": extras.trending(raw_trending or [], players or {}, league_rostered or roster, red_positions)}

    if alerts and cfg.tavily_api_key:  # your own team only
        hurt = [f for f in roster if isinstance(f["injury"], dict) and f["injury"].get("status") in NEWS_STATUSES]
        for f in hurt[:MAX_NEWS]:
            got = _try("News", unavailable, news.fetch_news, f["name"], f["nfl_team"], cfg.tavily_api_key)
            if got is None:
                break  # Tavily down or out of credits: stop spending searches this build
            f["news"] = got
    state_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    prev_path = state_dir / "flags.json"
    state = baseline_state(json.loads(prev_path.read_text()) if prev_path.exists() else None, week,
                           now.astimezone(ZoneInfo(cfg.tz)).date().isoformat(), roster_flags)
    proj_path = state_dir / "proj.json"  # same day/week baseline rule as flags, keyed by player
    proj = baseline_state(json.loads(proj_path.read_text()) if proj_path.exists() else None, week,
                          state["date"], {f["yahoo_id"]: f["projection"] for f in roster})
    for f in roster:
        b = (proj["baseline"] or {}).get(f["yahoo_id"])
        f["proj_change"] = (round(f["projection"] - b, 1) or None) if b is not None and f["projection"] is not None else None
    proj_path.write_text(json.dumps(proj))
    live = {f["yahoo_id"] for f in roster if f["game"]["status"] in ("upcoming", "bye")}
    changes = diff.changes([f for f in state["baseline"] if f["yahoo_id"] in live], roster_flags)
    moves = lineup_moves(roster, roster_flags, reps)
    if cfg.ntfy_topic and alerts:
        _send_alerts(cfg, moves, week, state_dir / "alerts.json")
    html = render.render(roster, roster_flags, reps, changes, generated_at=now, tz=cfg.tz,
                         unavailable=unavailable, error=error, notes=notes, extras=extra, league=league,
                         ask_url=cfg.ask_url)
    (out_dir / "index.html").write_text(html)
    team = next((n for n, slug in league["teams"] if slug == league["current"]), None) if league else None
    (out_dir / "data.json").write_text(json.dumps(
        _ask_data(team, week, now, roster, roster_flags, moves, reps, pool, extra, cfg.tz), default=str))
    (state_dir / "page.html").write_text(html)  # league mode reuses it on runs that skip this team
    red = {x["yahoo_id"] for x in roster_flags if x["color"] == "red"}
    flagged = sum(f["slot"] not in score.BENCH_SLOTS and f["game"]["status"] == "upcoming"
                  and (f["yahoo_id"] in red or (isinstance(f["injury"], dict) and f["injury"].get("status") in OUT))
                  for f in roster)
    (state_dir / "summary.json").write_text(json.dumps(
        {"moves": len(moves), "flagged": flagged, "win": extra_matchup["win"] if extra_matchup else None}))
    (state_dir / "facts.json").write_text(json.dumps(roster, indent=1))
    if error is None:  # a failed AI call would otherwise wipe the flags and show everything as gone, then new
        prev_path.write_text(json.dumps(state, indent=1))
    if not force:  # single-team mode; league mode tracks its own day
        _mark_built(state_dir, now, cfg.tz)
    print(f"Wrote {out_dir / 'index.html'}: {len(roster)} players, {len(roster_flags)} flags, week {week}")
    return 0


@contextmanager
def _download_once():
    """Within one league run, each data download happens once and is shared by every team."""
    targets = [(nflverse, "load_schedule"), (nflverse, "load_stats"), (sleeper, "fetch_players"),
               (sleeper, "fetch_projections"), (sleeper, "fetch_trending"), (weather, "fetch_forecast"),
               (odds, "fetch_odds")]
    originals = [getattr(mod, name) for mod, name in targets]
    for mod, name in targets:
        setattr(mod, name, functools.cache(getattr(mod, name)))
    try:
        yield
    finally:
        for (mod, name), fn in zip(targets, originals):
            setattr(mod, name, fn)


def run_league(cfg: Config, *, force: bool, league_path: Path, out_dir: Path, state_dir: Path,
               now: datetime | None = None) -> int:
    """Morning (or --force): every team. Before kickoffs: only your team; others keep their morning page."""
    now = now or datetime.now(timezone.utc)
    season = now.year if now.month >= 3 else now.year - 1
    with _download_once():
        try:
            sched = nflverse.load_schedule(season)
            players = sleeper.fetch_players()
            teams = league.load_league(league_path, players)
        except Exception as e:
            print(f"League setup failed, keeping previous pages: {e}", file=sys.stderr)
            return 1
        kickoffs = [datetime.fromisoformat(nflverse._kickoff_utc(d, t))
                    for d, t in sched.select("gameday", "gametime").iter_rows() if d and t]
        last = _last_built(state_dir)
        morning = morning_due(now, cfg.tz, last)
        if not force and not should_run(now, kickoffs, cfg.tz, last):
            print("Not a scheduled window; nothing to do.")
            return 0
        everyone = [p for t in teams for p in t["roster"]]
        nav = [(t["name"], t["slug"]) for t in teams]
        by_name = {t["name"]: t for t in teams}
        status, built = 0, 0
        for t in teams:
            team_out, team_state = out_dir / t["slug"], state_dir / t["slug"]
            if force or morning or t["mine"]:
                if built:
                    time.sleep(TEAM_PAUSE_S)
                built += 1
                opp = by_name[t["opp"]]["path"] if t["opp"] else Path("/nonexistent")
                status |= run(cfg, force=True, out_dir=team_out, state_dir=team_state, now=now,
                              roster_path=t["path"], opponent_path=opp, league_rostered=everyone,
                              alerts=t["mine"], league={"teams": nav, "current": t["slug"]})
            elif (team_state / "page.html").exists():
                team_out.mkdir(parents=True, exist_ok=True)
                shutil.copy(team_state / "page.html", team_out / "index.html")
    if force or morning:
        _mark_built(state_dir, now, cfg.tz)
    rows = []
    for t in teams:
        p = state_dir / t["slug"] / "summary.json"
        summary = json.loads(p.read_text()) if p.exists() else {"moves": None, "flagged": None, "win": None}
        rows.append({"name": t["name"], "slug": t["slug"], "opp": t["opp"], "mine": t["mine"], **summary})
    (out_dir / "index.html").write_text(render.render_league(rows, generated_at=now, tz=cfg.tz))
    for f in ASSETS.iterdir():  # logo and icons, shared by every page
        shutil.copy(f, out_dir / f.name)
    print(f"Wrote league page for {len(teams)} teams")
    return status


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the ff-scout page.")
    ap.add_argument("--force", action="store_true", help="run even outside the scheduled windows")
    args = ap.parse_args()
    cfg, lg = load_config(), Path("league")
    if (lg / "league.txt").exists():
        sys.exit(run_league(cfg, force=args.force, league_path=lg, out_dir=Path("site"), state_dir=Path("state")))
    sys.exit(run(cfg, force=args.force, out_dir=Path("site"), state_dir=Path("state")))


if __name__ == "__main__":
    main()
