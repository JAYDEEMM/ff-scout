import json

import pytest

from ffscout.config import load_config, write_oauth_file

REQUIRED = {
    "LEAGUE_ID": "123456",
    "YAHOO_CLIENT_ID": "cid",
    "YAHOO_CLIENT_SECRET": "csecret",
    "YAHOO_REFRESH_TOKEN": "rtok",
    "ANTHROPIC_API_KEY": "akey",
}


def test_load_config_defaults_tz():
    cfg = load_config({**REQUIRED})
    assert cfg.tz == "America/Chicago" and cfg.odds_api_key is None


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
