import polars as pl

from ffscout.sources.nflverse import def_ranks, recent_return, team_weeks, week_games

SCHED = pl.DataFrame({
    "season": [2026, 2026, 2026], "game_type": ["REG"] * 3, "week": [16, 16, 10],
    "gameday": ["2026-12-20", "2026-12-24", "2026-11-15"], "gametime": ["13:00", "20:15", "13:00"],
    "away_team": ["DEN", "HOU", "KC"], "home_team": ["KC", "PHI", "BUF"],
    "away_rest": [7, 4, 7], "home_rest": [7, 4, 7], "roof": ["outdoors", "outdoors", "outdoors"],
    "spread_line": [3.0, None, 1.0], "total_line": [47.0, None, 45.0], "location": ["Home"] * 3,
})


def stat(pid, week, team, opp, pos, pts):
    return {"player_id": pid, "season": 2026, "season_type": "REG", "week": week, "team": team,
            "opponent_team": opp, "position": pos, "fantasy_points_ppr": pts}


STATS = pl.DataFrame([
    stat("r1", 1, "KC", "NYJ", "RB", 30.0), stat("r2", 1, "BUF", "MIA", "RB", 5.0),
    stat("r1", 2, "KC", "NYJ", "RB", 20.0), stat("r2", 2, "BUF", "MIA", "RB", 7.0),
    stat("w1", 2, "KC", "NYJ", "WR", 99.0),
    # 00-1 played 11, missed 12-13, back 14-15
    stat("00-1", 11, "KC", "LV", "WR", 1), stat("00-1", 14, "KC", "LV", "WR", 1), stat("00-1", 15, "KC", "LV", "WR", 1),
    *[stat("00-2", w, "KC", "LV", "WR", 1) for w in (12, 13, 14, 15)],
])


def test_week_games_bye_team_absent():
    assert "KC" not in week_games(SCHED, 2026, 16) or "BUF" not in week_games(SCHED, 2026, 16)
    assert "BUF" not in week_games(SCHED, 2026, 16)


def test_week_games_kickoff_utc():
    assert week_games(SCHED, 2026, 16)["KC"]["kickoff_utc"] == "2026-12-20T18:00:00+00:00"


def test_week_games_both_sides():
    g = week_games(SCHED, 2026, 16)
    assert g["KC"]["home"] and not g["DEN"]["home"] and g["DEN"]["opponent"] == "KC" and g["DEN"]["venue_team"] == "KC"
    assert g["KC"]["spread"] == 3.0 and g["HOU"]["spread"] is None and g["HOU"]["rest_days"] == 4


def test_def_rank_1_allows_most():
    d = def_ranks(STATS, 2026, 16)
    assert d[("NYJ", "RB")] == {"def_rank_vs_pos": 1, "pts_allowed_avg": 25.0}
    assert d[("MIA", "RB")]["def_rank_vs_pos"] == 2


def test_def_rank_ignores_later_weeks():
    assert ("NYJ", "RB") not in def_ranks(STATS, 2026, 1)


def test_recent_return_counts_missed():
    assert recent_return(STATS, "00-1", [11, 12, 13, 14, 15], 16) == {"games_missed_last_4": 2, "weeks_since_return": 2}


def test_recent_return_healthy():
    assert recent_return(STATS, "00-2", [12, 13, 14, 15], 16) == {"games_missed_last_4": 0, "weeks_since_return": None}


def test_team_weeks():
    assert team_weeks(SCHED, 2026, "KC") == [10, 16]


def test_gsis_by_name_team():
    from ffscout.sources.nflverse import gsis_by_name
    stats = pl.DataFrame([{**stat("00-7", 14, "LA", "SF", "RB", 9.0), "player_display_name": "Kyren Williams Jr."}])
    assert gsis_by_name(stats) == {("kyren williams", "LA"): "00-7"}


def test_stats_team_weeks_only_weeks_with_data():
    from ffscout.sources.nflverse import stats_team_weeks
    # KC has a scheduled week 16 game but no stats rows yet → not counted as a week the player could miss
    assert stats_team_weeks(STATS, "KC") == [1, 2, 11, 12, 13, 14, 15]


def test_weekly_ranges_by_scoring_needs_four_games():
    from ffscout.sources.nflverse import weekly_ranges
    s = pl.DataFrame({"player_id": ["a"] * 5 + ["b"] * 3, "season": [2026] * 8, "season_type": ["REG"] * 8,
                      "week": [1, 2, 3, 4, 5, 1, 2, 3],
                      "fantasy_points": [0.0, 5.0, 10.0, 15.0, 20.0, 9.0, 9.0, 9.0],
                      "fantasy_points_ppr": [2.0, 7.0, 12.0, 17.0, 22.0, 9.0, 9.0, 9.0]})
    assert weekly_ranges(s, 2026, "std") == {"a": (4.0, 16.0)}
    assert weekly_ranges(s, 2026, "half") == {"a": (5.0, 17.0)}
    assert weekly_ranges(s, 2026, "ppr")["a"] == (6.0, 18.0)


def test_weekly_ranges_skip_rows_without_player_id():
    from ffscout.sources.nflverse import weekly_ranges
    s = pl.DataFrame({"player_id": [None] * 4, "season": [2026] * 4, "season_type": ["REG"] * 4, "week": [1, 2, 3, 4],
                      "fantasy_points": [0.0] * 4, "fantasy_points_ppr": [0.0] * 4})
    assert weekly_ranges(s, 2026, "half") == {}
