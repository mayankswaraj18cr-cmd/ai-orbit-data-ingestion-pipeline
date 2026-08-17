"""
YouTube discovery: technical tutorials/demos/reviews via the real
YouTube Data API v3 (search.list). Requires YOUTUBE_API_KEY — if unset,
this source self-disables (`is_available=False`) rather than failing
the run, per the Engineering Principles resilience requirement.
"""
from __future__ import annotations
from typing import Iterator

from src.config import SETTINGS
from src.discovery.base import BaseDiscoverer
from src.schema import RawRecord
from src.utils.http_client import ResilientClient

API_ROOT = "https://www.googleapis.com/youtube/v3"

SEARCH_QUERIES = [
    "AI tool demo 2025",
    "LLM tutorial",
    "open source AI model review",
    "MCP server tutorial",
    "AI agent walkthrough",
]


class YouTubeDiscoverer(BaseDiscoverer):
    source_name = "youtube"

    def __init__(self):
        super().__init__()
        self.client = ResilientClient(self.source_name, rps=SETTINGS.youtube_rps)

    @property
    def is_available(self) -> bool:
        return bool(SETTINGS.youtube_api_key) and self.client.available

    def discover(self, limit: int) -> Iterator[RawRecord]:
        if not SETTINGS.youtube_api_key:
            return
        yielded = 0
        per_query = max(1, limit // len(SEARCH_QUERIES))
        for query in SEARCH_QUERIES:
            if yielded >= limit:
                break
            data = self.client.get(
                f"{API_ROOT}/search",
                params={
                    "part": "snippet", "q": query, "type": "video",
                    "maxResults": min(per_query, 25), "order": "relevance",
                    "key": SETTINGS.youtube_api_key,
                },
            )
            if not data:
                self.log.info("No data for query=%r (quota exhausted or unreachable).", query)
                continue
            for item in data.get("items", []):
                if yielded >= limit:
                    break
                yield self._to_raw(item)
                yielded += 1

    @staticmethod
    def _to_raw(item: dict) -> RawRecord:
        vid = (item.get("id") or {}).get("videoId", "")
        snippet = item.get("snippet", {})
        return RawRecord(
            entity_type="video",
            name=snippet.get("title", "Untitled"),
            description=(snippet.get("description") or "")[:500],
            url=f"https://www.youtube.com/watch?v={vid}" if vid else "",
            categories=["video", "tutorial"],
            source_name="YouTube",
            source_url="https://www.youtube.com",
            metadata={
                "channel": snippet.get("channelTitle"),
                "published_at": snippet.get("publishedAt"),
                "thumbnail": (snippet.get("thumbnails", {}).get("high") or {}).get("url"),
            },
        )
