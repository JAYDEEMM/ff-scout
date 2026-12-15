from types import SimpleNamespace as NS

import ffscout.flags as flags_mod
from ffscout.flags import bye_flags, flags_for, request_flags, validate

KC_FACT = {"yahoo_id": "1", "name": "KC WR", "pos": "WR", "owner": "me", "game": {"status": "upcoming"},
           "weather": {"wind_mph": 21.0}, "lines": {"team_total": 25.0}, "injury": "unavailable"}
FACTS = [KC_FACT]
FACTS_LINES_DOWN = [{**KC_FACT, "lines": "unavailable"}]
BYE_FACT = {"yahoo_id": "2", "name": "Bye Guy", "owner": "me", "game": {"status": "bye"}}
POOL_BYE = {**BYE_FACT, "yahoo_id": "3", "owner": "FA"}
PLAYED_FACT = {"yahoo_id": "4", "name": "PLAYED", "owner": "me", "game": {"status": "played"}}


def flag(**over):
    return {"yahoo_id": "1", "color": "red", "factor": "weather", "reason": "21 mph wind", "evidence": ["weather.wind_mph"], **over}


import json


class RecordingClient:
    def __init__(self, out=None):
        self.out, self.sent_text, self.kwargs = out or [], "", None
        self.models = self

    def generate_content(self, **kw):
        self.kwargs = kw
        self.sent_text = kw["contents"]
        return NS(text=json.dumps({"flags": self.out}))


class RaisingClient:
    models = NS(generate_content=lambda **kw: (_ for _ in ()).throw(RuntimeError("api down")))


def test_drops_unknown_player():
    assert validate([flag(yahoo_id="999")], FACTS) == []


def test_drops_bad_factor_and_color():
    assert validate([flag(factor="vibes"), flag(color="blue")], FACTS) == []


def test_drops_empty_evidence():
    assert validate([flag(evidence=[])], FACTS) == []


def test_drops_bad_evidence_path():
    assert validate([flag(evidence=["weather.hurricane"])], FACTS) == []


def test_drops_evidence_on_unavailable():
    assert validate([flag(evidence=["lines.team_total"])], FACTS_LINES_DOWN) == []
    assert validate([flag(evidence=["injury"])], FACTS) == []


def test_keeps_valid_and_truncates():
    out = validate([flag(reason="x" * 200)], FACTS)
    assert len(out) == 1 and len(out[0]["reason"]) == 90


def test_bye_flag_only_for_roster():
    out = bye_flags([BYE_FACT, POOL_BYE, KC_FACT])
    assert [(f["yahoo_id"], f["factor"], f["color"]) for f in out] == [("2", "bye", "red")]


def test_api_error_falls_back():
    assert flags_for(RaisingClient(), [BYE_FACT, KC_FACT]) == bye_flags([BYE_FACT])
    assert "api down" in flags_mod.last_error


def test_only_upcoming_sent():
    c = RecordingClient()
    request_flags(c, [PLAYED_FACT, KC_FACT])
    assert "PLAYED" not in c.sent_text and "KC WR" in c.sent_text


def test_json_schema_output_and_model():
    c = RecordingClient([flag()])
    assert flags_for(c, FACTS, model="gemini-x") == [flag()]
    cfg = c.kwargs["config"]
    assert c.kwargs["model"] == "gemini-x" and cfg.response_mime_type == "application/json"
    assert cfg.response_json_schema["properties"]["flags"]["items"]["properties"]["factor"]["enum"][0] == "matchup"


def test_garbled_json_falls_back():
    c = RecordingClient()
    c.generate_content = lambda **kw: NS(text="not json")
    assert flags_for(c, [BYE_FACT, KC_FACT]) == bye_flags([BYE_FACT]) and "unavailable" in flags_mod.last_error


def test_nothing_upcoming_skips_api():
    assert request_flags(RaisingClient(), [PLAYED_FACT]) == []


def test_busy_model_falls_back_to_next():
    tried = []

    class Busy(RecordingClient):
        def generate_content(self, **kw):
            tried.append(kw["model"])
            if kw["model"] == "first":
                raise RuntimeError("503 UNAVAILABLE")
            return super().generate_content(**kw)

    assert flags_for(Busy([flag()]), FACTS, model="first") == [flag()]
    assert tried == ["first", flags_mod.FALLBACK_MODEL] and flags_mod.last_error is None
