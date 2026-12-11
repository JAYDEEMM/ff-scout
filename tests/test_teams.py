import pytest

from ffscout.teams import ALL_TEAMS, norm_team, stadium, travel


@pytest.mark.parametrize("raw,want", [
    ("JAC", "JAX"), ("LAR", "LA"), ("WSH", "WAS"), ("Kansas City Chiefs", "KC"), ("kc", "KC"),
    ("Los Angeles Rams", "LA"), ("Washington Commanders", "WAS"), ("Jax", "JAX"),
])
def test_norm_team(raw, want):
    assert norm_team(raw) == want


def test_norm_team_unknown_raises():
    with pytest.raises(KeyError):
        norm_team("XYZ")


def test_travel_home_game_is_zero():
    assert travel("KC", "KC", 7) == {"miles": 0, "tz_shift_hours": 0, "rest_days": 7}


def test_travel_west_to_east():
    t = travel("SEA", "MIA", 6)
    assert 2700 < t["miles"] < 2800 and t["tz_shift_hours"] == 3


def test_stadium_table_complete():
    assert len(ALL_TEAMS) == 32 and {stadium(t)["roof"] for t in ALL_TEAMS} == {"outdoors", "dome", "retractable"}
