"""One-time Yahoo sign-in. Run: python scripts/yahoo_auth.py

Needs YAHOO_CLIENT_ID and YAHOO_CLIENT_SECRET in .env. Saves YAHOO_REFRESH_TOKEN to .env.
"""
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ffscout.config import read_dotenv  # noqa: E402

REDIRECT = "https://localhost:8080"


def main() -> None:
    env_path = Path(".env")
    env = read_dotenv(env_path)
    cid, secret = env.get("YAHOO_CLIENT_ID"), env.get("YAHOO_CLIENT_SECRET")
    if not cid or not secret:
        sys.exit("Put YAHOO_CLIENT_ID and YAHOO_CLIENT_SECRET in .env first.")
    url = "https://api.login.yahoo.com/oauth2/request_auth?" + urlencode(
        {"client_id": cid, "redirect_uri": REDIRECT, "response_type": "code", "scope": "fspt-r"})
    print("1. Open this URL, sign in and click Agree:\n\n" + url + "\n")
    print("2. The browser will land on a page that fails to load. That's expected.")
    pasted = input("3. Paste the full address from the address bar (or just the code): ").strip()
    code = parse_qs(urlparse(pasted).query).get("code", [pasted])[0]
    r = requests.post("https://api.login.yahoo.com/oauth2/get_token", auth=(cid, secret), timeout=30,
                      data={"grant_type": "authorization_code", "code": code, "redirect_uri": REDIRECT})
    if r.status_code != 200:
        sys.exit(f"Yahoo rejected the code (HTTP {r.status_code}). Codes expire fast: run this again.")
    token = r.json()["refresh_token"]
    lines = [l for l in env_path.read_text().splitlines() if not l.startswith("YAHOO_REFRESH_TOKEN=")]
    env_path.write_text("\n".join(lines + [f"YAHOO_REFRESH_TOKEN={token}"]) + "\n")
    print("Refresh token saved to .env. Add the same value as the YAHOO_REFRESH_TOKEN GitHub secret.")


if __name__ == "__main__":
    main()
