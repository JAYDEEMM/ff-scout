# ff-scout Ask Worker

A [Cloudflare Worker](https://developers.cloudflare.com/workers/) behind the Ask bar on every team page. The page
sends `{team, question}`; the Worker loads that team's `data.json` from the live site, asks Gemini to answer
from that data only, and returns a short answer. There is no web search: Gemini charges for it, and this project
stays on the free tier. The Gemini key lives only in the Worker as a secret, never in the public page.

Limits built in:
- Only `https://jaydeemm.github.io` (and `http://localhost:8792` for testing) may call it from a browser.
- 10 questions a minute per visitor IP; questions of 300 characters at most.

Use a **separate Gemini key** from the one the daily runs use (make it in a different Google Cloud project in
AI Studio), so leaguemates' questions can't use up the morning flags' quota. On a key without billing, use is
free and stops at the free quota.

## Deploy

Needs your free Cloudflare account (the same one as KC Live Intel). From this folder:

```bash
npx wrangler login                     # opens a browser to sign in to Cloudflare
npx wrangler deploy                    # prints the Worker's https://…workers.dev address
npx wrangler secret put GEMINI_API_KEY # paste the key when asked; it isn't shown or saved locally
```

Then set `ASK_URL` to the printed address as a GitHub secret (and in `.env` for local runs). Without `ASK_URL`
the bar stays hidden.

## Test

`node --test ask-worker/` from the repo root runs the Worker's tests with Gemini stubbed, so no key is needed.
