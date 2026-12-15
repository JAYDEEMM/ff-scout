# ff-scout

A daily, phone-friendly scouting page for a Yahoo fantasy football team: red/green flags for every rostered player (matchup, injuries, return from injury, weather, travel, bye, betting lines, teammate injuries) and suggested pickups from free agents and waivers. Flags are written by Gemini (free Google AI Studio key) from gathered data and must cite that data.

## Setup

1. **Yahoo app** at developer.yahoo.com/apps/create: Redirect URI `https://localhost:8080`, OAuth Client Type *Confidential Client*, API Permissions *Fantasy Sports → Read*.
2. `cp .env.example .env` and fill in `LEAGUE_ID` (the number in your league URL), `YAHOO_CLIENT_ID`, `YAHOO_CLIENT_SECRET`, `GEMINI_API_KEY` (free at aistudio.google.com → Get API key), and optionally `ODDS_API_KEY` (free at the-odds-api.com), `TZ`, and `GEMINI_MODEL` (default `gemini-flash-latest`).
3. Install: `uv venv --python 3.12 && uv pip install -e '.[dev]'`
4. Sign in to Yahoo once: `.venv/bin/python scripts/yahoo_auth.py` (writes `YAHOO_REFRESH_TOKEN` to `.env`).
5. Try it: `.venv/bin/python -m ffscout.main --force`, then open `site/index.html`.

## If Yahoo refuses access (403 "not authorized")

Since mid-2026 Yahoo reportedly only lets approved apps use the Fantasy API; apply at sports.yahoo.com/developer/access/.
Until then, list your players in `roster.txt` (format explained at the top of that file) and set `SCORING` (`ppr`, `half` or `std`) in `.env`.
The report tries Yahoo first on every run and uses `roster.txt` only when Yahoo fails. Pickups are then the best
players not on your roster, labelled "Check availability", since the app can't see your league's free agents.

## Running it daily (GitHub)

1. Push this repo to a **public** GitHub repo.
2. Settings → Secrets and variables → Actions:
   - Secrets: `YAHOO_CLIENT_ID`, `YAHOO_CLIENT_SECRET`, `YAHOO_REFRESH_TOKEN`, `GEMINI_API_KEY`, `ODDS_API_KEY`
   - Variables: `LEAGUE_ID`, `TZ` (and `GEMINI_MODEL` only to override the default)
3. Settings → Pages → Source: **GitHub Actions**.
4. Actions → scout → Run workflow. The page appears at `https://<you>.github.io/ff-scout/`. Bookmark it on your phone.

The workflow checks every 30 minutes and does real work around 7am local time and 60–90 minutes before each kickoff window.

Note: the page and the `state/` data are public to anyone with the link.
