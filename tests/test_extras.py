from ffscout import extras

KICK = "2026-12-20T18:00:00+00:00"


def f(yid, name, pos, slot, team="KC", proj=10.0, status="upcoming", owner="me", injury=None):
    return {"yahoo_id": yid, "name": name, "pos": pos, "slot": slot, "nfl_team": team, "owner": owner,
            "projection": proj, "injury": {"status": injury, "body_part": None, "practice": None},
            "game": {"status": status, "kickoff_utc": KICK}}


def out_move(starter, bench=None, pickup=None):
    return {"kind": "out", "slot": starter["slot"], "starter": starter, "bench": bench, "pickup": pickup,
            "delta": None, "reason": "Out (knee)", "locks_utc": KICK}


# ---- alerts ----

def test_alert_for_out_starter_names_bench_replacement():
    kraft, ej = f("k", "Tucker Kraft", "TE", "W/R/T", injury="Out"), f("e", "Emmett Johnson", "RB", "BN")
    alerts = extras.new_alerts([out_move(kraft, bench=ej)], week=15, sent=set(), tz="America/Chicago")
    assert alerts == [("15:k:Out", "Tucker Kraft is Out", "Start Emmett Johnson instead. Locks Sun 12:00 PM.")]


def test_alert_points_to_pickup_without_bench_option():
    kraft = f("k", "Tucker Kraft", "TE", "TE", injury="Doubtful")
    pick = {"facts": f("g", "Mike Gesicki", "TE", None, owner="check"), "score": 7.4}
    (_, title, body), = extras.new_alerts([out_move(kraft, pickup=pick)], 15, set(), "America/Chicago")
    assert title == "Tucker Kraft is Doubtful" and body.startswith("Add Mike Gesicki (check availability).")


def test_alert_sent_once_and_ignores_other_moves():
    kraft = f("k", "Tucker Kraft", "TE", "TE", injury="Out")
    swap = {**out_move(f("g", "Goff", "QB", "QB")), "kind": "swap"}
    assert extras.new_alerts([out_move(kraft), swap], 15, {"15:k:Out"}, "America/Chicago") == []


def test_send_ntfy_posts_to_topic(monkeypatch):
    seen = {}

    class R:
        def raise_for_status(self):
            pass

    def post(url, data, headers, timeout):
        seen.update(url=url, data=data, headers=headers)
        return R()

    monkeypatch.setattr(extras.requests, "post", post)
    extras.send_ntfy("my-topic", "Tucker Kraft is Out", "Start Emmett Johnson instead.")
    assert seen["url"] == "https://ntfy.sh/my-topic" and seen["data"] == "Start Emmett Johnson instead.".encode()
    assert seen["headers"]["Title"] == "Tucker Kraft is Out" and seen["headers"]["Priority"] == "high"


# ---- coming weeks ----

def test_coming_weeks_tiers_and_bye():
    roster = [f("r", "Rice", "WR", "WR", team="KC"), f("b", "Bills", "DEF", "DEF", team="BUF"), f("x", "Bench", "WR", "BN")]
    games = {16: {"KC": {"opponent": "DEN", "home": True}, "DEN": {"opponent": "KC", "home": False}},
             17: {"BUF": {"opponent": "NYJ", "home": False}}}
    ranks = {("DEN", "WR"): {"def_rank_vs_pos": 3}}
    out = extras.coming_weeks(roster, games, ranks)
    assert out["r"] == [{"week": 16, "opp": "DEN", "home": True, "tier": "soft"}, {"week": 17, "bye": True}]
    assert out["b"][1] == {"week": 17, "opp": "NYJ", "home": False, "tier": None}
    assert "x" not in out


def test_tier_cutoffs():
    assert [extras.tier(r) for r in (1, 8, 9, 24, 25, 32, None)] == ["soft", "soft", None, None, "tough", "tough", None]


# ---- trending ----

PLAYERS = {"1": {"player_id": "1", "full_name": "Hot Rookie", "position": "WR", "team": "TEN"},
           "2": {"player_id": "2", "full_name": "Rashee Rice", "position": "WR", "team": "KC"},
           "3": {"player_id": "3", "full_name": "Backup RB", "position": "RB", "team": "NYJ"},
           "4": {"player_id": "4", "full_name": "Line Man", "position": "OL", "team": "NYJ"},
           "KC": {"player_id": "KC", "position": "DEF", "team": "KC"}}


def test_trending_skips_roster_and_non_fantasy_and_puts_flagged_positions_first():
    raw = [{"player_id": "2", "count": 900}, {"player_id": "3", "count": 800}, {"player_id": "4", "count": 700},
           {"player_id": "1", "count": 500}, {"player_id": "KC", "count": 400}, {"player_id": "zz", "count": 1}]
    roster = [f("2", "Rashee Rice", "WR", "WR")]
    out = extras.trending(raw, PLAYERS, roster, flagged_positions={"WR"})
    assert [(t["name"], t["adds"]) for t in out] == [("Hot Rookie", 500), ("Backup RB", 800), ("KC Defense", 400)]


# ---- streaming ----

def test_streamers_top_by_projection_upcoming_only():
    pool = [f("d1", "A Defense", "DEF", None, proj=6), f("d2", "B Defense", "DEF", None, proj=9),
            f("d3", "C Defense", "DEF", None, proj=12, status="played"), f("k1", "Kicker", "K", None, proj=8),
            f("w", "WR guy", "WR", None, proj=30), f("d4", "D Defense", "DEF", None, proj=None)]
    s = extras.streamers(pool, n=2)
    assert [p["name"] for p in s["DEF"]] == ["B Defense", "A Defense"] and [p["name"] for p in s["K"]] == ["Kicker"]


# ---- opponent ----

def test_matchup_totals_skip_bench_and_injured_and_give_win_chance():
    mine = [f("a", "A", "QB", "QB", proj=20), f("b", "B", "WR", "BN", proj=50), f("c", "C", "TE", "TE", proj=9, injury="Out")]
    theirs = [f("x", "X", "QB", "QB", proj=20)]
    m = extras.matchup(mine, theirs, "Rival Team")
    assert (m["name"], m["me"], m["them"], m["win"]) == ("Rival Team", 20.0, 20.0, 50)
    assert extras.matchup([f("a", "A", "QB", "QB", proj=48)], theirs, "R")["win"] == 84  # +28 = one spread


def test_opponent_name_from_first_comment():
    assert extras.opponent_name("# Rival Team\nQB Josh Allen\n") == "Rival Team"
    assert extras.opponent_name("QB Josh Allen\n") == "Your opponent"


def test_matchup_handles_unavailable_injury_data():
    d = {**f("d", "Bills", "DEF", "DEF", proj=6), "injury": "unavailable"}
    assert extras.matchup([d], [], "R")["me"] == 6.0
