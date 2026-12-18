import json

import pytest

from ffscout.config import load_config, write_oauth_file

REQUIRED = {
    "LEAGUE_ID": "123456",
    "YAHOO_CLIENT_ID": "cid",
    "YAHOO_CLIENT_SECRET": "csecret",
    "YAHOO_REFRESH_TOKEN": "rtok",
    "GEMINI_API_KEY": "gkey",
}


def test_load_config_defaults_tz():
    cfg = load_config({**REQUIRED})
    assert cfg.tz == "America/Chicago" and cfg.odds_api_key is None and cfg.gemini_model == "gemini-3.5-flash"


def test_load_config_model_override():
    assert load_config({**REQUIRED, "GEMINI_MODEL": "gemini-x"}).gemini_model == "gemini-x"


def test_load_config_missing_required_names_the_var():
    env = {**REQUIRED}
    del env["LEAGUE_ID"]
    with pytest.raises(SystemExit, match="LEAGUE_ID"):
        load_config(env)


def test_load_config_blank_optional_is_none():
    assert load_config({**REQUIRED, "ODDS_API_KEY": "", "TZ": ""}).odds_api_key is None


def test_write_oauth_file_forces_refresh(tmp_path):
    write_oauth_file(load_config(REQUIRED), tmp_path / "o.json")
    d = json.loads((tmp_path / "o.json").read_text())
    assert d["refresh_token"] == REQUIRED["YAHOO_REFRESH_TOKEN"] and d["token_time"] == 0


def test_oauth_file_refreshes_without_interactive_login(tmp_path, monkeypatch):
    import yahoo_oauth.oauth as yo
    calls = []
    monkeypatch.setattr(yo.OAuth2, "handler", lambda self: (_ for _ in ()).throw(AssertionError("interactive login")))
    monkeypatch.setattr(yo.OAuth2, "refresh_access_token", lambda self: calls.append(self.callback_uri) or {})
    path = tmp_path / "o.json"
    write_oauth_file(load_config(REQUIRED), path)
    yo.OAuth2(None, None, from_file=str(path))
    assert calls == ["https://localhost:8080"]


def test_optional_alert_topic_and_last_week():
    cfg = load_config({**REQUIRED})
    assert cfg.ntfy_topic is None and cfg.last_week == 17
    cfg = load_config({**REQUIRED, "NTFY_TOPIC": "abc", "LAST_WEEK": "16"})
    assert cfg.ntfy_topic == "abc" and cfg.last_week == 16


def test_optional_ask_url():
    assert load_config({**REQUIRED}).ask_url is None
    assert load_config({**REQUIRED, "ASK_URL": "https://ask.test/"}).ask_url == "https://ask.test/"


def test_optional_tavily_key():
    assert load_config({**REQUIRED}).tavily_api_key is None
    assert load_config({**REQUIRED, "TAVILY_API_KEY": "tv"}).tavily_api_key == "tv"
