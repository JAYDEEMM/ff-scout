from datetime import datetime
from zoneinfo import ZoneInfo

import nflreadpy
import polars as pl

from ffscout.teams import norm_team

POSITIONS = ("QB", "RB", "WR", "TE")


def load_schedule(season: int) -> pl.DataFrame:
    return nflreadpy.load_schedules(season)


def load_stats(season: int) -> pl.DataFrame:
    return nflreadpy.load_player_stats(season)


def _kickoff_utc(gameday: str, gametime: str) -> str:
    et = datetime.fromisoformat(f"{gameday}T{gametime}").replace(tzinfo=ZoneInfo("America/New_York"))
    return et.astimezone(ZoneInfo("UTC")).isoformat()


def week_games(schedule: pl.DataFrame, season: int, week: int) -> dict[str, dict]:
    out = {}
    rows = schedule.filter((pl.col("season") == season) & (pl.col("week") == week) & (pl.col("game_type") == "REG"))
    for g in rows.iter_rows(named=True):
        home, away = norm_team(g["home_team"]), norm_team(g["away_team"])
        base = {"kickoff_utc": _kickoff_utc(g["gameday"], g["gametime"]), "venue_team": home,
                "roof": g["roof"], "spread": g["spread_line"], "total": g["total_line"]}
        out[home] = {**base, "opponent": away, "home": True, "rest_days": g["home_rest"]}
        out[away] = {**base, "opponent": home, "home": False, "rest_days": g["away_rest"]}
    return out


def team_weeks(schedule: pl.DataFrame, season: int, team: str) -> list[int]:
    rows = schedule.filter((pl.col("season") == season) & (pl.col("game_type") == "REG"))
    return sorted(w for w, h, a in rows.select("week", "home_team", "away_team").iter_rows()
                  if team in (norm_team(h), norm_team(a)))


def def_ranks(stats: pl.DataFrame, season: int, before_week: int) -> dict[tuple[str, str], dict]:
    s = stats.filter((pl.col("season") == season) & (pl.col("week") < before_week)
                     & (pl.col("season_type") == "REG") & pl.col("position").is_in(POSITIONS))
    per_game = s.group_by("opponent_team", "position", "week").agg(pl.col("fantasy_points_ppr").sum())
    avg = per_game.group_by("opponent_team", "position").agg(pl.col("fantasy_points_ppr").mean().alias("avg"))
    out = {}
    for pos in POSITIONS:
        ranked = avg.filter(pl.col("position") == pos).sort("avg", descending=True)
        for i, (team, _, a) in enumerate(ranked.iter_rows(), 1):
            out[(norm_team(team), pos)] = {"def_rank_vs_pos": i, "pts_allowed_avg": round(a, 1)}
    return out


def recent_return(stats: pl.DataFrame, gsis_id: str, team_weeks: list[int], before_week: int) -> dict:
    window = [w for w in team_weeks if before_week - 4 <= w < before_week]
    played = set(stats.filter(pl.col("player_id") == gsis_id)["week"].to_list())
    missed = [w for w in window if w not in played]
    back = [w for w in window if missed and w > max(missed) and w in played]
    return {"games_missed_last_4": len(missed), "weeks_since_return": before_week - back[0] if back else None}


def gsis_by_name(stats: pl.DataFrame) -> dict[tuple[str, str], str]:
    from ffscout.sources.sleeper import name_key
    return {(name_key(n), norm_team(t)): pid
            for pid, n, t in stats.select("player_id", "player_display_name", "team").unique().iter_rows() if n and t}


def stats_team_weeks(stats: pl.DataFrame, team: str) -> list[int]:
    # weeks the team has stats for: skips byes and games whose stats haven't been published yet
    return sorted(set(stats.filter(pl.col("team") == team)["week"].to_list()))


def weekly_ranges(stats: pl.DataFrame, season: int, scoring: str, min_games: int = 4) -> dict[str, tuple[float, float]]:
    """Floor and ceiling per player: 20th and 80th percentile of this season's weekly points."""
    pts = {"std": pl.col("fantasy_points"), "ppr": pl.col("fantasy_points_ppr"),
           "half": (pl.col("fantasy_points") + pl.col("fantasy_points_ppr")) / 2}[scoring]
    s = stats.filter((pl.col("season") == season) & (pl.col("season_type") == "REG")
                     & pl.col("player_id").is_not_null()).with_columns(pts.alias("pts"))
    agg = s.group_by("player_id").agg(pl.len().alias("n"), pl.col("pts").quantile(0.2, "linear").alias("lo"),
                                      pl.col("pts").quantile(0.8, "linear").alias("hi"))
    return {pid: (round(lo, 1), round(hi, 1)) for pid, n, lo, hi in agg.iter_rows() if n >= min_games}
