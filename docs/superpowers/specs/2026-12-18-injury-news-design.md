# Injury news for my team — short design

**Why:** Sleeper gives only an injury tag (Questionable, Out). The owner wants the latest news on their own injured players on the page, using the Tavily key they already have. Approved 2026-12-18.

**What:** under each of my players tagged Questionable, Doubtful or Out, a "Latest news" list of up to 2 headlines, each with its source site and a link. Headlines as published; no AI summary.

**Rules**
- My team only (the team built with alerts on). IR, suspended and PUP players are skipped.
- Every build of my page (daily build and game-time builds). At most 6 searches per build; ~1,000 free searches a month is the budget.
- Tavily `/search`, `topic: news`, last 3 days, query `"<name> <NFL team> injury"`. Social sites (Instagram, LinkedIn, Facebook, X/Twitter, TikTok, YouTube, Reddit) and non-http(s) links are dropped.
- Any Tavily failure stops further searches that build and shows "News unavailable"; the page still builds.
- Headlines are stored on the player's facts as `news`, so they reach `data.json` for the Ask bar.
- Key: `TAVILY_API_KEY`, from `.env` locally and a GitHub Actions secret in the workflow.

**Approaches considered:** news for every team (runs out of credits in days); Tavily's AI answer text (could be wrong, and unlabeled); headlines only for my injured players (picked).
