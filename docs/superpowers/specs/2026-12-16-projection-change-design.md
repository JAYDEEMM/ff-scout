# Day-over-day projection change — short design

**Why:** the owner wants to see at a glance how each player's projected points moved since yesterday, to decide start/sit faster. Approved 2026-12-16.

**What:** each player card in the Wristband and Broadcast views shows a small tag beside the projection: `▼1.3` (red) or `▲0.8` (green). Changes under 0.1 show nothing. No reasons are given (Sleeper's projection is one number with no breakdown; guessing why was rejected).

**Rules**
- "Yesterday" = the last projection seen on the previous local day (cfg.tz). The first run of a day promotes the last saved numbers to the baseline; later runs that day compare against that same baseline.
- A new week resets the baseline, so Week 16 is never compared with Week 15.
- Stored per team in `state/<team>/proj.json` (`{week, date, flags: {id: proj}, baseline: {id: proj}}`), reusing `baseline_state` from `main.py`. The workflow already commits `state/`.
- The change is set on each roster fact as `proj_change`, so it also reaches `data.json` for the Ask bar.
- Gridiron view shows no projection today, so it gets no tag.

**Approaches considered:** (1) explain why with rules from tracked facts; (2) Gemini-written reasons; (3) just the number change. Owner picked (3): nothing invented, no quota.

**Not done:** backfilling today from git history (first tags appear the day after deploy).
