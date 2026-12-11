import json
from pathlib import Path

from ffscout.sources.weather import at_kickoff

FC = json.loads((Path(__file__).parent / "fixtures/open_meteo.json").read_text())


def test_at_kickoff_picks_hour():
    assert at_kickoff(FC, "2026-12-20T18:00:00+00:00") == {"wind_mph": 21.3, "precip_mm": 0.4, "snow_cm": 0.0, "temp_f": 29.5}


def test_at_kickoff_rounds_to_nearest_hour():
    assert at_kickoff(FC, "2026-12-20T18:40:00+00:00")["wind_mph"] == 22.0


def test_at_kickoff_out_of_range():
    assert at_kickoff(FC, "2027-02-01T18:00:00+00:00") == "unavailable"
