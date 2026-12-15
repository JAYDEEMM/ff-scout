# ff-scout extras: alerts, outlook, trending, streaming, ranges, opponent

Approved in chat 2026-12-15. The owner feels least sure about lineup calls, the weekly matchup and pickups,
and wants all six additions, built in this order. Week 16 locks Thu 2026-12-24, so 1–4 come first.

## Approaches

- Alerts: ntfy.sh push (chosen: free, no account, the owner installs the ntfy app) vs email (needs SMTP
  credentials) vs SMS (paid).
- Floor and ceiling: each player's own weekly spread this season from nflverse (chosen) vs a paid projection
  source with ranges (none free).
- Opponent: `opponent.txt` kept by hand (chosen until Yahoo approves the app) vs waiting for Yahoo.

## Design

1. **Phone alerts.** New optional setting `NTFY_TOPIC` (a GitHub secret: anyone who knows the topic can read
   it). Each run sends one push per starter whose injury makes him unplayable (the "out" lineup move), naming
   the replacement. Already-sent alerts are remembered in `state/alerts.json` per week, so each one goes once.
   A failed send never stops the page.
2. **Coming weeks.** For each starter, the opponent and how soft that defense is against his position for
   every week after this one up to `LAST_WEEK` (default 17). Soft = top 8 in points allowed, tough = bottom 8.
   Kickers and defenses show the opponent only.
3. **Trending adds.** Sleeper's most-added players in the last 24 hours, not on your roster, positions with a
   flagged starter first, top 6.
4. **Streaming.** Top 3 defenses and top 3 kickers from the pickup pool by projection, for this week.
5. **Floor and ceiling.** 20th and 80th percentile of a player's weekly points this season in your scoring
   (half PPR = average of standard and PPR), only with 4+ games. Shown next to the projection.
6. **Opponent.** Optional `opponent.txt` in the roster format; first comment line `# Name` is their team name.
   Shows both projected totals and a win chance from a normal model (shortcut: fixed spread of 28 points on the
   difference).

All sections appear in all three layouts, in each layout's style. Every new data source is wrapped so its
failure only drops its section.
