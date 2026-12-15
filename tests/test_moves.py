from ffscout.moves import eligible, lineup_moves

KICK_THU, KICK_SUN, KICK_MON = "2026-12-18T01:15:00+00:00", "2026-12-20T18:00:00+00:00", "2026-12-22T01:15:00+00:00"


def p(yid, pos, slot, proj, kick=KICK_SUN, injury=None, status="upcoming", owner="me"):
    return {"yahoo_id": yid, "name": yid, "pos": pos, "slot": slot, "owner": owner, "projection": proj,
            "injury": {"status": injury, "body_part": "Knee" if injury else None, "practice": None},
            "game": {"status": status, "kickoff_utc": kick}, "nfl_team": "KC"}


def red(yid, reason="Tough matchup"):
    return {"yahoo_id": yid, "color": "red", "factor": "matchup", "reason": reason, "evidence": []}


def kinds(moves):
    return [(m["kind"], m["starter"]["yahoo_id"], m["bench"]["yahoo_id"] if m["bench"] else None) for m in moves]


def test_eligible_slots():
    assert eligible("W/R/T") == {"WR", "RB", "TE"} and eligible("Q/W/R/T") == {"QB", "WR", "RB", "TE"}
    assert eligible("QB") == {"QB"} and eligible("DEF") == {"DEF"}


def test_out_starter_replaced_by_best_eligible_bench_player():
    roster = [p("kraft", "TE", "W/R/T", None, injury="Out"), p("ej", "RB", "BN", 6.2), p("qb2", "QB", "BN", 30)]
    assert kinds(lineup_moves(roster, [], {})) == [("out", "kraft", "ej")]


def test_out_starter_with_no_bench_option_points_to_pickup():
    roster = [p("kraft", "TE", "TE", None, injury="Out")]
    reps = {"kraft": [{"facts": p("gesicki", "TE", None, 7.4, owner="check"), "score": 7.4}]}
    m = lineup_moves(roster, [], reps)[0]
    assert (m["kind"], m["bench"], m["pickup"]["facts"]["yahoo_id"]) == ("out", None, "gesicki")


def test_bench_swap_when_clearly_better():
    roster = [p("goff", "QB", "QB", 15.6), p("daniels", "QB", "BN", 19.8)]
    m = lineup_moves(roster, [red("goff")], {})[0]
    assert (m["kind"], m["bench"]["yahoo_id"]) == ("swap", "daniels") and m["delta"] == 6.5  # 15.6 * 0.85 = 13.26


def test_no_swap_for_small_gain():
    assert lineup_moves([p("a", "WR", "WR", 10.0), p("b", "WR", "BN", 10.5)], [], {}) == []


def test_bench_player_used_once():
    roster = [p("w1", "WR", "WR", 5), p("w2", "WR", "WR", 6), p("b", "WR", "BN", 12)]
    assert kinds(lineup_moves(roster, [], {})) == [("swap", "w1", "b")]


def test_look_move_for_red_starter_without_bench_fix():
    roster = [p("lemon", "WR", "WR", 4.6)]
    reps = {"lemon": [{"facts": p("ayo", "WR", None, 7.9, owner="check"), "score": 7.9}]}
    m = lineup_moves(roster, [red("lemon", "Low team total")], reps)[0]
    assert (m["kind"], m["reason"], m["pickup"]["facts"]["yahoo_id"]) == ("look", "Low team total", "ayo")


def test_played_games_ignored():
    roster = [p("a", "WR", "WR", 1, status="played"), p("b", "WR", "BN", 20), p("c", "WR", "WR", 1), p("d", "WR", "BN", 20, status="played")]
    assert kinds(lineup_moves(roster, [], {})) == [("swap", "c", "b")]


def test_sorted_by_first_lock():
    roster = [p("late", "RB", "RB", 1, kick=KICK_MON), p("early", "K", "K", 1, kick=KICK_THU),
              p("rb2", "RB", "BN", 20, kick=KICK_MON), p("k2", "K", "BN", 20, kick=KICK_SUN)]
    assert [m["starter"]["yahoo_id"] for m in lineup_moves(roster, [], {})] == ["early", "late"]
    assert lineup_moves(roster, [], {})[0]["locks_utc"] == KICK_THU


def test_no_swap_when_starter_projection_unknown():
    assert lineup_moves([p("a", "WR", "WR", None), p("b", "WR", "BN", 12)], [], {}) == []
