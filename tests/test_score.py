from ffscout.score import player_score, replacements


def red(yid="x", factor="weather"):
    return {"yahoo_id": yid, "color": "red", "factor": factor, "reason": "", "evidence": []}


def green(yid="x"):
    return {"yahoo_id": yid, "color": "green", "factor": "matchup", "reason": "", "evidence": []}


def fact(yid, pos, owner="FA", slot=None, status="upcoming", proj=10.0):
    return {"yahoo_id": yid, "pos": pos, "owner": owner, "slot": slot, "game": {"status": status}, "projection": proj}


ROSTER = [fact("wr1", "WR", "me", "WR"), fact("rb1", "RB", "me", "RB"), fact("bn", "WR", "me", "BN"),
          fact("ir", "WR", "me", "IR"), fact("done", "WR", "me", "WR", "played")]
POOL = [fact("a", "WR", proj=5), fact("b", "WR", "W", proj=12), fact("c", "WR", proj=9), fact("d", "WR", proj=1),
        fact("played_wr", "WR", status="played", proj=30), fact("bye_wr", "WR", status="bye", proj=30), fact("r", "RB", proj=20)]
FLAGS = [red("wr1"), green("rb1"), red("bn"), red("ir"), red("done"), red("c")]


def ids(reps):
    return [r["facts"]["yahoo_id"] for r in reps]


def test_score_penalizes_red():
    assert player_score(10, [red()]) == 8.5


def test_score_rewards_green():
    assert player_score(10, [green(), green()]) == 11.6


def test_score_none_projection():
    assert player_score(None, [green()]) == 0


def test_score_floor_zero():
    assert player_score(10, [red()] * 8) == 0


def test_replacements_only_red_upcoming_starters():
    assert set(replacements(ROSTER, POOL, FLAGS)) == {"wr1"}


def test_replacements_same_pos_upcoming_sorted():
    r = replacements(ROSTER, POOL, FLAGS)["wr1"]
    assert ids(r) == ["b", "c", "a"] and r[1]["score"] == 7.65


def test_replacements_skip_played_and_bye_pool():
    assert not {"played_wr", "bye_wr"} & set(ids(replacements(ROSTER, POOL, FLAGS, n=10)["wr1"]))
