from datetime import datetime, timezone

from ffscout.render import render

KICK = "2026-12-20T18:00:00+00:00"


def fact(yid, name, pos="WR", slot="WR", owner="me", status="upcoming"):
    g = {"status": status} if status == "bye" else {"status": status, "opponent": "DEN", "home": True, "kickoff_utc": KICK}
    return {"yahoo_id": yid, "name": name, "pos": pos, "nfl_team": "KC", "slot": slot, "owner": owner, "game": g}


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


def test_flags_and_sections_in_order():
    h = render(**case())
    assert h.index("Starters") < h.index("Bench") < h.index("IR")
    assert "21 mph wind" in h and "Faces #31 run D" in h


def test_changes_section_names_player():
    h = render(**case())
    assert "Changed since yesterday" in h and h.index("Changed since yesterday") < h.index("Starters")


def test_no_changes_message():
    assert "No changes" in render(**case(changes=[]))


def test_escapes_names():
    h = render(**case(roster=[fact("1", "<script>x</script>")]))
    assert "<script>" not in h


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
