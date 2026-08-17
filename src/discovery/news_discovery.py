"""
News/RSS discovery: industry announcements + press releases via real
public RSS feeds. Uses feedparser (handles malformed XML gracefully,
which raw RSS feeds frequently are — part of the Sanitization
requirement in the spec).
"""
from __future__ import annotations
from typing import Iterator

import feedparser

from src.config import SETTINGS
from src.discovery.base import BaseDiscoverer
from src.schema import RawRecord
from src.utils.http_client import ResilientClient

FEEDS = [
    ("TechCrunch AI", "https://techcrunch.com/category/artificial-intelligence/feed/"),
    ("VentureBeat AI", "https://venturebeat.com/category/ai/feed/"),
    ("MIT Technology Review", "https://www.technologyreview.com/feed/"),
    ("The Verge AI", "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml"),
    ("Ars Technica AI", "https://arstechnica.com/ai/feed/"),
]


class NewsDiscoverer(BaseDiscoverer):
    source_name = "news_rss"

    def __init__(self):
        super().__init__()
        self.client = ResilientClient(self.source_name, rps=SETTINGS.rss_rps)

    @property
    def is_available(self) -> bool:
        return self.client.available

    def discover(self, limit: int) -> Iterator[RawRecord]:
        yielded = 0
        per_feed = max(1, limit // len(FEEDS))
        for feed_name, feed_url in FEEDS:
            if yielded >= limit:
                break
            resp = self.client.get(feed_url, expect_json=False)
            if resp is None:
                self.log.info("Feed unreachable: %s", feed_name)
                continue
            try:
                parsed = feedparser.parse(resp.content)
            except Exception as exc:
                self.log.warning("Failed to parse feed %s: %s", feed_name, exc)
                continue
            for entry in parsed.entries[:per_feed]:
                if yielded >= limit:
                    break
                yield self._to_raw(entry, feed_name, feed_url)
                yielded += 1

    @staticmethod
    def _to_raw(entry, feed_name: str, feed_url: str) -> RawRecord:
        summary = getattr(entry, "summary", "") or ""
        return RawRecord(
            entity_type="news",
            name=getattr(entry, "title", "Untitled"),
            description=summary[:500],
            url=getattr(entry, "link", ""),
            categories=["news"],
            source_name=feed_name,
            source_url=feed_url,
            metadata={
                "published_at": getattr(entry, "published", None),
                "author": getattr(entry, "author", None),
            },
        )
