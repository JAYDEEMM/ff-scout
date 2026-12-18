from urllib.parse import urlparse

import requests

SOCIAL = ("instagram.com", "linkedin.com", "facebook.com", "x.com", "twitter.com", "tiktok.com", "youtube.com", "reddit.com")


def fetch_news(name: str, team: str, key: str, limit: int = 2) -> list[dict]:
    """Latest news headlines about one player from Tavily (one search credit). Raises on HTTP errors."""
    r = requests.post("https://api.tavily.com/search", headers={"Authorization": f"Bearer {key}"}, timeout=20,
                      json={"query": f"{name} {team} injury", "topic": "news", "days": 3,
                            "search_depth": "basic", "max_results": 6})
    r.raise_for_status()
    out = []
    for x in r.json().get("results", []):
        url = x.get("url") or ""
        host = (urlparse(url).hostname or "").removeprefix("www.")
        if urlparse(url).scheme not in ("http", "https") or any(host == s or host.endswith("." + s) for s in SOCIAL):
            continue
        out.append({"title": (x.get("title") or host).strip(), "url": url, "source": host})
        if len(out) == limit:
            break
    return out
