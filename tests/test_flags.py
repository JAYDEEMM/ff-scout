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


class RecordingClient:
    def __init__(self, out=None):
        self.out, self.sent_text, self.kwargs = out or [], "", None
        self.messages = self

    def create(self, **kw):
        self.kwargs = kw
        self.sent_text = kw["messages"][0]["content"]
        return NS(content=[NS(type="tool_use", input={"flags": self.out})])


class RaisingClient:
    messages = NS(create=lambda **kw: (_ for _ in ()).throw(RuntimeError("api down")))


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


def test_forced_tool_call():
    c = RecordingClient([flag()])
    assert flags_for(c, FACTS) == [flag()]
    assert c.kwargs["tool_choice"] == {"type": "tool", "name": "report_flags"} and c.kwargs["model"] == "claude-sonnet-5-5"


def test_nothing_upcoming_skips_api():
    assert request_flags(RaisingClient(), [PLAYED_FACT]) == []
