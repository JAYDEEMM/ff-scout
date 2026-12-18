from datetime import datetime, timezone

from ffscout.render import render

KICK = "2026-12-20T18:00:00+00:00"


def fact(yid, name, pos="WR", slot="WR", owner="me", status="upcoming"):
    g = {"status": status} if status == "bye" else {"status": status, "opponent": "DEN", "home": True, "kickoff_utc": KICK}
    return {"yahoo_id": yid, "name": name, "pos": pos, "nfl_team": "KC", "slot": slot, "owner": owner, "game": g,
            "projection": None, "injury": "unavailable"}


RED = {"yahoo_id": "1", "color": "red", "factor": "weather", "reason": "21 mph wind", "evidence": ["weather.wind_mph"]}
GREEN = {"yahoo_id": "2", "color": "green", "factor": "matchup", "reason": "Faces #31 run D", "evidence": ["matchup"]}
ROSTER = [fact("1", "Red Starter"), fact("2", "Green RB", "RB", "RB"), fact("3", "Bench Guy", slot="BN"),
          fact("4", "IR Guy", slot="IR"), fact("5", "Done Guy", status="played")]
REPS = {"1": [{"facts": fact("9", "Waiver Pickup", slot=None, owner="W"), "score": 9.1},
              {"facts": fact("8", "FA Pickup", slot=None, owner="FA"), "score": 7.0}]}


def case(**over):
    return {"roster": ROSTER, "flags": [RED, GREEN], "reps": REPS,
            "changes": [{"yahoo_id": "1", "kind": "new", "flag": RED}],
            "generated_at": datetime(2026, 12, 18, 13, 5, tzinfo=timezone.utc), "tz": "America/Chicago",
            "unavailable": [], "error": None, **over}


def test_red_starter_shows_pickups():
    h = render(**case())
    assert "Pickups" in h and "Waiver Pickup" in h and "Waivers" in h and "Add now" in h


def view(h, name):
    start = h.index(f'id="view-{name}"')
    return h[start:h.index("</section>", start)]


def test_three_tabs_and_views():
    h = render(**case())
    for name, label in (("a", "Wristband"), ("b", "Gridiron"), ("c", "Broadcast")):
        assert f'id="tab-{name}"' in h and f">{label}</label>" in h and f'id="view-{name}"' in h
    assert 'id="tab-c" checked' in h


def test_wristband_sections_in_order():
    a = view(render(**case()), "a")
    assert a.index("Starters") < a.index("Bench") < a.index(">IR<")
    assert "21 mph wind" in a and "Faces #31 run D" in a


def test_each_view_shows_moves_and_flags():
    roster = ROSTER + [{**fact("6", "Bench Star", "WR", "BN"), "projection": 20.0}]
    h = render(**case(roster=[{**r, "projection": 5.0} if r["yahoo_id"] == "1" else r for r in roster]))
    for name in "abc":
        assert "Start Bench Star over Red Starter" in view(h, name)


def test_no_moves_message():
    assert "Your lineup looks set" in render(**case(flags=[], reps={}))


def test_changes_section_names_player():
    h = render(**case())
    assert "Changed since yesterday" in h and h.index("Changed since yesterday") < h.index("Starters")


def test_no_changes_message():
    assert "No changes" in render(**case(changes=[]))


def test_escapes_names():
    h = render(**case(roster=[fact("1", "<script>x</script>")]))
    assert "<script>x" not in h and "&lt;script&gt;x" in h


def test_banner_lists_unavailable_and_error():
    h = render(**case(unavailable=["Weather"], error="Claude flags unavailable: boom"))
    assert "Weather unavailable" in h and "Claude flags unavailable: boom" in h


def test_kickoff_local_time():
    assert "Sun 12:00 PM" in render(**case())


def test_updated_local_time():
    assert "Updated Fri 7:05 AM" in render(**case())


def test_played_marked():
    assert "Played" in render(**case())


def test_viewport_meta():
    assert 'name="viewport"' in render(**case())


def test_check_availability_label_and_notes():
    reps = {"1": [{"facts": fact("7", "Maybe Free", slot=None, owner="check"), "score": 5.0}]}
    h = render(**case(reps=reps, notes=["Yahoo is not connected"]))
    assert "Check availability" in h and "Yahoo is not connected" in h


EXTRAS = {"coming": {"1": [{"week": 16, "opp": "DEN", "home": True, "tier": "soft"}, {"week": 17, "bye": True}]},
          "trending": [{"name": "Hot Rookie", "pos": "WR", "team": "TEN", "adds": 5123}],
          "streamers": {"DEF": [fact("d", "NYJ Defense", "DEF", None, owner="check")], "K": []}}


def test_every_view_shows_extras():
    h = render(**case(extras=EXTRAS))
    for name in "abc":
        v = view(h, name)
        assert "Trending adds" in v and "Hot Rookie" in v and "5,123 adds" in v
        assert "Streaming" in v and "NYJ Defense" in v
        assert "Coming weeks" in v and "Week 16" in v and "vs DEN" in v and "Bye" in v


def test_extras_sections_hidden_when_empty():
    h = render(**case())
    assert "Trending adds" not in h and "Coming weeks" not in h


def test_projection_shows_range():
    roster = [{**fact("1", "Ranged Guy"), "projection": 10.26, "range": (6.0, 15.4)}]
    assert "10.3 (6–15)" in render(**case(roster=roster, flags=[], reps={}))


def test_every_view_shows_matchup():
    m = {"name": "Rival Team", "me": 112.4, "them": 105.1, "win": 60,
         "starters": [{**fact("o1", "Their QB", "QB", "QB", owner="opp"), "projection": 21.0}]}
    h = render(**case(extras={"matchup": m}))
    for name in "abc":
        v = view(h, name)
        assert "Rival Team" in v and "112.4" in v and "105.1" in v and "60% to win" in v and "Their QB" in v


def test_team_page_has_league_picker():
    lg = {"teams": [("Alpha & Co", "alpha"), ("Beta", "beta")], "current": "alpha"}
    h = render(**case(league=lg))
    assert 'href="../"' in h and '<option value="alpha" selected>Alpha &amp; Co</option>' in h


def test_league_page_lists_teams_with_summary():
    from ffscout.render import render_league
    rows = [{"name": "Alpha", "slug": "alpha", "opp": "Beta", "moves": 2, "flagged": 3, "win": 61, "mine": True},
            {"name": "<Gamma>", "slug": "gamma", "opp": None, "moves": 0, "flagged": 0, "win": None, "mine": False}]
    h = render_league(rows, generated_at=datetime(2026, 12, 18, 13, 5, tzinfo=timezone.utc), tz="America/Chicago")
    assert '<option value="alpha">Alpha</option>' in h and "&lt;Gamma&gt;" in h and "<Gamma>" not in h
    assert "61%" in h and "Bye" in h and 'href="alpha/"' in h and "Updated Fri 7:05 AM" in h


def test_ask_bar_only_with_worker_address_and_team():
    lg = {"teams": [("Alpha", "alpha")], "current": "alpha"}
    h = render(**case(league=lg, ask_url="https://ask.test/"))
    assert 'class="ask"' in h and 'data-url="https://ask.test/"' in h and 'data-team="alpha"' in h
    assert h.index('class="ask"') < h.index('id="tab-a"')
    assert 'class="ask"' not in render(**case(league=lg)) and 'class="ask"' not in render(**case(ask_url="https://ask.test/"))


def test_logo_on_league_page_and_team_pages():
    from ffscout.render import render_league
    rows = [{"name": "Alpha", "slug": "alpha", "opp": None, "moves": 0, "flagged": 0, "win": None, "mine": True}]
    lg = render_league(rows, generated_at=datetime(2026, 12, 18, 13, 5, tzinfo=timezone.utc), tz="America/Chicago")
    assert '<img src="logo.jpg" alt="Moneyball Analytics"' in lg and 'href="favicon.png"' in lg
    assert "<title>Moneyball Analytics" in lg
    team = render(**case(league={"teams": [("Alpha", "alpha")], "current": "alpha"}))
    assert 'src="../logo-mark.png"' in team and 'href="../favicon.png"' in team
    assert 'href="favicon.png"' in render(**case())  # single-team page sits next to the assets


def test_projection_shows_change_since_yesterday():
    roster = [{**fact("1", "Down Guy"), "projection": 8.9, "proj_change": -1.3},
              {**fact("2", "Up Guy"), "projection": 21.3, "proj_change": 0.8},
              {**fact("3", "Flat Guy"), "projection": 7.8, "proj_change": None}]
    h = render(**case(roster=roster, flags=[], reps={}))
    assert "▼1.3" in h and "▲0.8" in h and h.count("▼1.3") == 2 and "▲0.0" not in h  # both views; flat player untagged


def test_injured_player_shows_news_links():
    hl = [{"title": "Kraft <out> for season", "url": "https://www.espn.com/x?a=1&b=2", "source": "espn.com"}]
    roster = [{**fact("1", "Hurt Guy"), "news": hl}]
    h = render(**case(roster=roster, flags=[], reps={}))
    assert h.count('href="https://www.espn.com/x?a=1&amp;b=2"') == 2  # Wristband and Broadcast
    assert "Kraft &lt;out&gt; for season" in h and "espn.com" in h and 'rel="noopener"' in h
