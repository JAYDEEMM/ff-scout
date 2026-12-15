import pytest

from ffscout import league
from ffscout.sources.manual import RosterError

PLAYERS = {"s1": {"player_id": "s1", "full_name": "KC WR", "team": "KC", "position": "WR"},
           "s2": {"player_id": "s2", "full_name": "DEN WR", "team": "DEN", "position": "WR"}}


def test_slug():
    assert league.slug("E’s Nuts") == "es-nuts" and league.slug("📣BillsMafia") == "billsmafia"
    assert league.slug("STARSKY&HUTCHinson") == "starsky-hutchinson" and league.slug("No Place Like Mahomes") == "no-place-like-mahomes"


def test_parse_league_matchups_byes_and_mine():
    lg = league.parse_league("# comment\n*Alpha vs Beta\nGamma\n")
    assert lg == {"mine": "Alpha", "opp": {"Alpha": "Beta", "Beta": "Alpha", "Gamma": None},
                  "order": ["Alpha", "Beta", "Gamma"]}


def test_parse_league_needs_your_team():
    with pytest.raises(RosterError, match=r"\*"):
        league.parse_league("Alpha vs Beta\n")


def write(tmp_path, files):
    d = tmp_path / "league"
    d.mkdir()
    for name, text in files.items():
        (d / name).write_text(text)
    return d


def test_load_league_reads_each_team(tmp_path):
    d = write(tmp_path, {"league.txt": "*Alpha vs Beta\n", "alpha.txt": "# Alpha\nWR KC WR\n", "beta.txt": "# Beta\nWR DEN WR\n"})
    teams = league.load_league(d, PLAYERS)
    assert [(t["name"], t["slug"], t["opp"], t["mine"]) for t in teams] == [
        ("Alpha", "alpha", "Beta", True), ("Beta", "beta", "Alpha", False)]
    assert teams[0]["roster"][0]["name"] == "KC WR" and teams[0]["path"] == d / "alpha.txt"


def test_load_league_names_missing_team_file(tmp_path):
    d = write(tmp_path, {"league.txt": "*Alpha vs Beta\n", "alpha.txt": "# Alpha\nWR KC WR\n"})
    with pytest.raises(RosterError, match="Beta"):
        league.load_league(d, PLAYERS)


def test_load_league_names_team_missing_from_matchups(tmp_path):
    d = write(tmp_path, {"league.txt": "*Alpha\n", "alpha.txt": "# Alpha\nWR KC WR\n", "beta.txt": "# Beta\nWR DEN WR\n"})
    with pytest.raises(RosterError, match="Beta"):
        league.load_league(d, PLAYERS)
