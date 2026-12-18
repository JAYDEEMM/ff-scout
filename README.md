# ff-scout

A daily, phone-friendly scouting page for a Yahoo fantasy football team: red/green flags for every rostered player (matchup, injuries, return from injury, weather, travel, bye, betting lines, teammate injuries) and suggested pickups from free agents and waivers. Flags are written by Gemini (free Google AI Studio key) from gathered data and must cite that data.

## Setup

1. **Yahoo app** at developer.yahoo.com/apps/create: Redirect URI `https://localhost:8080`, OAuth Client Type *Confidential Client*, API Permissions *Fantasy Sports → Read*.
2. `cp .env.example .env` and fill in `LEAGUE_ID` (the number in your league URL), `YAHOO_CLIENT_ID`, `YAHOO_CLIENT_SECRET`, `GEMINI_API_KEY` (free at aistudio.google.com → Get API key), and optionally `ODDS_API_KEY` (free at the-odds-api.com), `TZ`, `GEMINI_MODEL` (default `gemini-3.5-flash`), `NTFY_TOPIC` (phone alerts, see below) and `LAST_WEEK` (last week of your playoffs, default 17).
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
2. Upload every setting in `.env` as encrypted GitHub secrets: `gh secret set -f .env -R <you>/ff-scout`
3. Settings → Pages → Source: **GitHub Actions**.
4. Actions → scout → Run workflow. The page appears at `https://<you>.github.io/ff-scout/`. Bookmark it on your phone.

The workflow checks every 30 minutes and does real work around 7am local time and 60–90 minutes before each kickoff window.

Note: the page and the `state/` data are public to anyone with the link.

## Phone alerts

Install the free ntfy app, subscribe to a long random topic name (it works like a password), and set
`NTFY_TOPIC` to that name in `.env` and as a GitHub secret. You get one push per starter ruled out, naming who
to start instead.

## This week's opponent

Until Yahoo approves the app, add `opponent.txt` next to `roster.txt`, in the same format, with their team name
on the first line as a comment:

```
# Their Team Name
QB Josh Allen
RB Bijan Robinson
...
```

The page then shows both projected totals and your chance to win. Update or delete it each week.

## League pages

With `league/league.txt` present, every team in the league gets a page and `site/index.html` becomes a league
page where each manager picks their team (remembered on their phone).

- `league/league.txt`: this week's matchups, one per line (`Team A vs Team B`; a team alone has a bye). Put `*`
  before your team's name. Update it each week.
- `league/<team>.txt`: one file per team in the `roster.txt` format, team name on the first line as `# Name`.
  Update a file when that team changes its roster.

The morning run builds every team; the before-kickoff runs rebuild only your team. Alerts are for your team only.
Pickups are players on no team in these files. In league mode `roster.txt` and `opponent.txt` are not used.

## Ask bar

Team pages can carry an Ask bar for plain-English questions ("Should I start Daniels or Goff?"). Answers come from
Gemini using that team's data, plus a free Tavily web search for news-type questions. It runs through a small
Cloudflare Worker in `ask-worker/` that keeps the Gemini key secret: deploy it (see `ask-worker/README.md`), then
set `ASK_URL` to its address as a GitHub secret.

## Injury news

With a `TAVILY_API_KEY` GitHub secret, your team page shows the latest news headlines (with links) under each of
your players tagged Questionable, Doubtful or Out. At most 6 searches per build, from the last 3 days; social sites
are skipped. Without the key, no news is shown.
