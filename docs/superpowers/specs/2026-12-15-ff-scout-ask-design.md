# ff-scout Ask bar

Approved in chat 2026-12-15. Managers type a question on their team page ("Should I start Daniels or Goff?")
and get a short answer from Gemini, using the team's data first and Google Search for anything newer.

## Approaches

- Page data only vs page data plus web search (chosen by the owner: news and practice reports matter).
- Web search via Gemini's built-in Google Search tool (chosen: one call, no extra key) vs a separate search API.
- Key in the page (rejected: public page, anyone could copy it) vs a Cloudflare Worker holding it (chosen; same
  pattern as kc-live-intel/chat-worker, which the owner already runs).

## Design

- Each run also writes `site/<slug>/data.json`: the team's facts, flags, lineup moves, pickups, the opponent's
  starters and the free-agent pool's best players by position. League page writes nothing new.
- `ask-worker/` (Cloudflare Worker, copied from the KC one): POST `{team, question}`. It checks the team slug,
  loads that team's `data.json` from the Pages site, asks Gemini with the Google Search tool on, and returns
  `{answer, sources, suggestions}`. Only the Pages origin may call it, 10 questions a minute per visitor,
  questions up to 300 characters. Its own Gemini key (separate Google Cloud project), so questions don't use the
  morning flags' quota.
- The answer prompt: 2–4 sentences, name players and reasons, prefer the page data, say when something came
  from the web, never invent stats.
- Ask bar at the top of every team page, above the layout tabs. Answer below it with source links and Google's
  search suggestions (required by Google when answers use Search). Hidden while `ASK_URL` is unset.
- If search is unavailable on the key, the Worker answers from page data and says so.

## Change after approval (2026-12-15)

Web search removed. Google's free tier gave the owner's key no search allowance, and the owner won't pay for
Gemini. The Worker makes one call with no tools and answers from the team's data only.

## Web search via Tavily (2026-12-15)

Owner asked for web search without paying. The Worker calls Tavily's free search (about 1,000 credits a month)
for news-type questions only (keyword match: injury, playing, practice, weather, status…), passes up to 5
results to Gemini as text, and returns their links. Start/sit questions skip the search to save the allowance.
A missing key or failed search falls back to page data with a note.
