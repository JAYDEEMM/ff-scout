# ff-scout league pages

Approved in chat 2026-12-15. Every team in the league gets the same scouting page as the owner's. A league
page lists all teams, and each manager picks theirs from a dropdown, which is remembered on their phone.

## Approaches

- One league page plus a page per team (chosen) vs only per-team pages vs a single page with all teams
  (too long on a phone).
- Rosters from hand-kept files in `league/` (chosen until Yahoo approves the app; the owner's Chrome session
  fills them once) vs waiting for Yahoo.

## Design

- `league/league.txt` lists this week's matchups, one per line: `Team A vs Team B`. A `*` before a name marks
  the owner's team. Each team has `league/<team-slug>.txt` in the roster format, team name on the first line as
  a comment. When `league/league.txt` exists it replaces `roster.txt` and `opponent.txt`.
- Pickups become real free agents: players on no team in the league files, with no "probably rostered" skip.
- The morning run builds every team. Before-kickoff runs rebuild only the owner's team; other teams keep their
  morning page, saved in `state/<slug>/`. Phone alerts are for the owner's team only. This keeps Gemini to
  about two calls per team per day.
- Each team's opponent comes from `league.txt`, so the matchup view needs no extra file.
- `site/index.html` is the league page: a team dropdown, a button to open the remembered team, and a table of
  every team with this week's opponent, starters flagged, moves to make and win chance. Team pages live at
  `site/<slug>/` and carry the same dropdown plus a link back to the league.
- Data downloads (schedule, stats, projections, weather, trending) happen once per run, not once per team.

## Left to the builder

Slug rules, table styling (matches the Broadcast layout), and the order of teams (by matchup).
