# ff-scout — design

Date: 2026-12-11 · Status: draft, awaiting approval

## Intent

A daily scouting report for the owner's Yahoo fantasy football team, read on a phone. For every rostered player it flags anything coming up that could help (green) or hurt (red) their week, and when a starter is in trouble it suggests replacements from the league's free agents. The owner checks the team daily on their phone and makes both lineup and waiver moves.

**Why now:** the owner wants it for this season's fantasy playoffs. **Target: the full version (all goals below) working before Week 16 kickoffs** (first Week 16 game ~Thu 2026-12-17); Week 15 is not a target. Speed to a working version beats polish.

## Goals

- One mobile-friendly web page, regenerated automatically every morning, with extra runs Sunday morning (inactives ~90 min before kickoffs, final weather).
- Per rostered player: red/green flags, each with a one-line reason that cites the data behind it.
- Factors covered: opponent defense vs. the player's position; injury status, practice participation, and players recently returned from injury; weather at outdoor stadiums (wind, rain, snow, cold); travel (distance, time zones crossed, short week); bye weeks; Vegas lines (implied team total, spread); teammate injuries that change usage (e.g. backup RB out).
- Replacements: for each red-flagged starter, the top few available free agents at that position, scored with the same factors.
- "Changed since yesterday" section at the top.

## Non-goals (for the playoff version)

- Multiple leagues (one league, configured by league ID).
- Opponent roster analysis.
- Push notifications, native app.
- Making moves in Yahoo (read-only: Yahoo API permission is Fantasy Sports → Read).
- Historical backtesting or model accuracy tracking.

## Anti-goals

- Flags that state things the gathered data doesn't support. Claude only sees the data the script gathered, and every flag must reference a field from it. A confident wrong flag is worse than no flag.
- Something the owner has to babysit. If a data source fails, the page still builds with that factor marked "unavailable".

## Constraints

- Ready before Week 16's first kickoff (~2026-12-17); built by one person with Claude Code.
- Free data sources; Claude API cost a few cents/day.
- Secrets (Yahoo client ID/secret, Yahoo refresh token, Anthropic API key) never committed: local `.env` (gitignored) and GitHub Actions encrypted secrets.
- The owner registers the Yahoo developer app themselves (redirect URI `https://localhost:8080`, confidential client, Fantasy Sports read) and does the one-time OAuth sign-in.

## Change after approval (2026-12-15)

The owner has no Anthropic API key and uses Google AI Studio's free Gemini key instead. "Claude" below now means the flag-writing model, Gemini (`gemini-flash-latest` by default, set by `GEMINI_MODEL`), with JSON-schema structured output. Same rules: it sees only the gathered facts and every flag must cite them. On the free tier Google may use prompts to improve its products; the prompts are player facts only.

## Approaches considered

- **A. Hand-written rules** (e.g. wind > 15 mph outdoors = red for QB/WR/K). Predictable, free, testable, but every factor needs a rule, fuzzy cases (first game back from injury) are hard, and it would be thin by the playoffs.
- **B. Code gathers data, Claude writes the flags.** Script collects structured facts per player, sends them to Claude, which returns structured flags (player, red/green, factor, reason, cited data). Handles combined and fuzzy factors without a rule each. Costs a few cents a day; risk of unsupported claims is handled by the anti-goal above.
- **Chosen: B** (owner's pick), because "anything that could help or hurt" is open-ended judgment that rules handle poorly, and B gets to useful flags faster.

## Decided shape

- **Language/runtime:** Python script in a new GitHub repo (`ff-scout`).
- **Schedule:** GitHub Actions cron — daily morning run, plus a run ~75 min before every kickoff window in the week (Thu/Sat/Sun/Mon/holiday games, taken from the nflverse schedule rather than hardcoded to Sunday — *builder's call, made during review*). Manual trigger (`workflow_dispatch`) also enabled.
- **Output:** one static HTML page, mobile-first, published by the workflow to **GitHub Pages from a public repo** (owner is fine with the page and data being reachable by anyone with the link). Owner bookmarks it on their phone. Each run's facts/flags JSON is committed alongside the page so the next run can diff against it.
- **Time zone:** a config value, default `America/Chicago` (Central), used to place the morning run (~7am local) and to show kickoff times. *Builder's call: owner hasn't stated it; inferred from their other Kansas City project — confirm.*
- **Pipeline:** fetch → normalize to one JSON "facts" record per player → Claude call(s) returning structured flags → score free agents → render HTML → publish. The facts JSON and the flags JSON are saved each run so "changed since yesterday" is a diff of flags.
- **Data sources (proposed, all free):**
  - Yahoo Fantasy API — roster, lineup slots, league scoring settings, free agents (a Python wrapper library such as `yfpy` or `yahoo_fantasy_api`).
  - Sleeper public API — injury status/practice participation and player ID mapping.
  - nflverse (`nfl_data_py`) — schedule, fantasy points allowed by defense to each position.
  - Open-Meteo — forecast at stadium coordinates for the game hour.
  - The Odds API (free tier) — spreads and totals → implied team totals.
  - Static stadium table in the repo — coordinates, time zone, dome/retractable/outdoor.
- **Replacement pool:** both true free agents and players on waivers, labelled differently ("FA — add now" vs "Waivers — clears <date>"), since a waiver claim may not clear before the game (*builder's call, made during review*).
- **Setup the owner does:** Yahoo developer app + one-time OAuth sign-in; Anthropic API key; free The Odds API key. If the odds key is missing, the odds factor shows "unavailable" and the rest still runs.
- **Replacement scoring:** a simple number — a baseline projection adjusted by the player's flags — so it's testable; Claude's flags feed it, Claude does not pick the replacements directly.

## Left to the builder

- Wrapper library choice for Yahoo, and where the baseline projection comes from (Yahoo projections if the API exposes them, otherwise another free source).
- Claude model choice and prompt design, within the "cite the data" rule; use structured output.
- Exact flag thresholds/tone, page styling, how many free agents to show (proposed: top 3 per position).
- How "recently returned from injury" is detected (e.g. missed games in the last N weeks from nflverse/Sleeper).
- Publishing mechanics (Pages from a branch vs. the Pages deploy action).
