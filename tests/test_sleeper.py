import json
from pathlib import Path

from ffscout.sources.sleeper import index_by_yahoo, injury, projection, teammates_out

PLAYERS = json.loads((Path(__file__).parent / "fixtures/sleeper_players.json").read_text())


def test_index_skips_missing_yahoo_id():
    assert set(index_by_yahoo(PLAYERS)) == {"30121", "35000", "35001", "35002", "35003"}


def test_injury_fields():
    assert injury(PLAYERS["4034"]) == {"status": "Questionable", "body_part": "Hamstring", "practice": "Limited"}


def test_teammates_out_only_top_depth_and_out():
    assert [p["name"] for p in teammates_out(PLAYERS, "KC", {"RB"})] == ["Isiah Pacheco"]


def test_teammates_out_normalizes_team():
    assert teammates_out(PLAYERS, "JAX", {"K"}) == []


def test_projection_by_scoring():
    assert projection({"pts_ppr": 14.2, "pts_std": 10.1}, "std") == 10.1


def test_projection_missing_is_none():
    assert projection({}, "ppr") is None
