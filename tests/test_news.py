from types import SimpleNamespace as NS

import pytest

from ffscout.sources import news


def fake_post(results, seen):
    def post(url, headers, json, timeout):
        seen.update(url=url, headers=headers, body=json)
        return NS(raise_for_status=lambda: None, json=lambda: {"results": results})
    return post


def test_fetch_news_keeps_two_safe_headlines(monkeypatch):
    seen = {}
    monkeypatch.setattr(news.requests, "post", fake_post([
        {"title": "Kraft post on IG", "url": "https://www.instagram.com/p/1"},
        {"title": "LinkedIn take", "url": "https://linkedin.com/posts/2"},
        {"title": "Bad link", "url": "javascript:alert(1)"},
        {"title": " Kraft out for season ", "url": "https://www.espn.com/nfl/story/1"},
        {"title": "Kraft MCL update", "url": "https://sports.yahoo.com/a"},
        {"title": "Third", "url": "https://nbcsports.com/b"}], seen))
    assert news.fetch_news("Tucker Kraft", "GB", "tv-key") == [
        {"title": "Kraft out for season", "url": "https://www.espn.com/nfl/story/1", "source": "espn.com"},
        {"title": "Kraft MCL update", "url": "https://sports.yahoo.com/a", "source": "sports.yahoo.com"}]
    assert seen["url"] == "https://api.tavily.com/search"
    assert seen["headers"]["Authorization"] == "Bearer tv-key"
    assert seen["body"]["query"] == "Tucker Kraft GB injury" and seen["body"]["topic"] == "news" and seen["body"]["days"] == 3


def test_fetch_news_raises_on_http_error(monkeypatch):
    def post(*a, **k):
        return NS(raise_for_status=lambda: (_ for _ in ()).throw(RuntimeError("432 out of credits")))
    monkeypatch.setattr(news.requests, "post", post)
    with pytest.raises(RuntimeError):
        news.fetch_news("A B", "KC", "k")
