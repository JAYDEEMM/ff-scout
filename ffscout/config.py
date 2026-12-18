import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

REQUIRED = ["LEAGUE_ID", "YAHOO_CLIENT_ID", "YAHOO_CLIENT_SECRET", "YAHOO_REFRESH_TOKEN", "GEMINI_API_KEY"]


@dataclass(frozen=True)
class Config:
    league_id: str
    tz: str
    yahoo_client_id: str
    yahoo_client_secret: str
    yahoo_refresh_token: str
    gemini_api_key: str
    odds_api_key: str | None
    gemini_model: str = "gemini-3.5-flash"
    scoring: str = "half"  # used only when Yahoo is unavailable: ppr, half or std
    ntfy_topic: str | None = None  # phone alerts via ntfy.sh; keep it secret, anyone with the name can read it
    last_week: int = 17  # last week of your fantasy playoffs, for the coming-weeks outlook
    ask_url: str | None = None  # address of the deployed ask-worker; the Ask bar is hidden without it
    tavily_api_key: str | None = None  # injury news for your own players; no news without it


def read_dotenv(path: Path = Path(".env")) -> dict[str, str]:
    if not path.exists():
        return {}
    out = {}
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def load_config(env: Mapping[str, str] | None = None) -> Config:
    if env is None:
        env = {**read_dotenv(), **{k: v for k, v in os.environ.items() if v}}
    missing = [k for k in REQUIRED if not env.get(k)]
    if missing:
        raise SystemExit(f"Missing required config: {', '.join(missing)} (see .env.example)")
    return Config(
        league_id=env["LEAGUE_ID"],
        tz=env.get("TZ") or "America/Chicago",
        yahoo_client_id=env["YAHOO_CLIENT_ID"],
        yahoo_client_secret=env["YAHOO_CLIENT_SECRET"],
        yahoo_refresh_token=env["YAHOO_REFRESH_TOKEN"],
        gemini_api_key=env["GEMINI_API_KEY"],
        odds_api_key=env.get("ODDS_API_KEY") or None,
        gemini_model=env.get("GEMINI_MODEL") or "gemini-3.5-flash",
        scoring=(env.get("SCORING") or "half").lower(),
        ntfy_topic=env.get("NTFY_TOPIC") or None,
        last_week=int(env.get("LAST_WEEK") or 17),
        ask_url=env.get("ASK_URL") or None,
        tavily_api_key=env.get("TAVILY_API_KEY") or None,
    )


def write_oauth_file(cfg: Config, path: Path) -> None:
    # yahoo_oauth only refreshes when access_token is non-empty (else it starts an interactive login);
    # token_time 0 marks this placeholder as expired so the first use refreshes it.
    path.write_text(json.dumps({
        "consumer_key": cfg.yahoo_client_id,
        "consumer_secret": cfg.yahoo_client_secret,
        "refresh_token": cfg.yahoo_refresh_token,
        "access_token": "expired",
        "callback_uri": "https://localhost:8080",
        "token_time": 0,
        "token_type": "bearer",
    }))
    path.chmod(0o600)
