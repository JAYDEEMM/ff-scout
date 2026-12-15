import json

DEFAULT_MODEL = "gemini-3.5-flash"
FALLBACK_MODEL = "gemini-3.5-flash-lite"  # tried when the main model is busy (503) or missing
FACTORS = ["matchup", "injury", "recent_return", "weather", "travel", "bye", "lines", "teammates"]
COLORS = ["red", "green"]
MAX_REASON = 90
SYSTEM = ("You are a fantasy football analyst. You will receive JSON facts for each player. Flag anything that "
          "meaningfully helps (green) or hurts (red) this player's fantasy output this week. Use only the facts "
          "given; never use outside knowledge about players or games. Every flag must list in `evidence` the dotted "
          "fact paths it relies on. Skip players with nothing notable. Keep each reason under 90 characters and "
          "plain-spoken.")
SCHEMA = {"type": "object", "required": ["flags"], "properties": {"flags": {"type": "array", "items": {
        "type": "object", "required": ["yahoo_id", "color", "factor", "reason", "evidence"],
        "properties": {
            "yahoo_id": {"type": "string"},
            "color": {"type": "string", "enum": COLORS},
            "factor": {"type": "string", "enum": FACTORS},
            "reason": {"type": "string"},
            "evidence": {"type": "array", "items": {"type": "string"}},
        }}}}}

last_error: str | None = None


def request_flags(client, facts: list[dict], model: str = DEFAULT_MODEL) -> list[dict]:
    from google.genai import types
    upcoming = [f for f in facts if f["game"]["status"] == "upcoming"]
    if not upcoming:
        return []
    resp = client.models.generate_content(
        model=model, contents=json.dumps(upcoming, separators=(",", ":")),
        config=types.GenerateContentConfig(system_instruction=SYSTEM, response_mime_type="application/json",
                                           response_json_schema=SCHEMA))
    return json.loads(resp.text).get("flags", [])


def _resolve(obj, path: str):
    for part in path.split("."):
        if not isinstance(obj, dict) or part not in obj:
            return None
        obj = obj[part]
    return obj


def validate(flags: list[dict], facts: list[dict]) -> list[dict]:
    by_id = {f["yahoo_id"]: f for f in facts}
    out = []
    for fl in flags:
        fact = by_id.get(str(fl.get("yahoo_id")))
        ev = fl.get("evidence") or []
        if (fact is None or fl.get("color") not in COLORS or fl.get("factor") not in FACTORS or not ev
                or any(_resolve(fact, p) in (None, "unavailable") for p in ev)):
            continue
        out.append({"yahoo_id": str(fl["yahoo_id"]), "color": fl["color"], "factor": fl["factor"],
                    "reason": str(fl.get("reason", ""))[:MAX_REASON], "evidence": list(ev)})
    return out


def bye_flags(facts: list[dict]) -> list[dict]:
    return [{"yahoo_id": f["yahoo_id"], "color": "red", "factor": "bye", "reason": "On bye this week",
             "evidence": ["game.status"]} for f in facts if f["owner"] == "me" and f["game"]["status"] == "bye"]


def flags_for(client, facts: list[dict], model: str = DEFAULT_MODEL) -> list[dict]:
    global last_error
    last_error = None
    found = []
    for m in dict.fromkeys([model, FALLBACK_MODEL]):
        try:
            found = validate(request_flags(client, facts, m), facts)
            last_error = None
            break
        except Exception as e:
            last_error = f"AI flags unavailable: {e}"
    return found + bye_flags(facts)
