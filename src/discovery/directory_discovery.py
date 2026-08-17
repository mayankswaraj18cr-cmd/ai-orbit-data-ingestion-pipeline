"""
AI directory discovery: listing metadata used for cross-referencing
and enrichment (e.g. confirming a tool's category, catching entities
the primary sources missed). Directories rarely expose open REST APIs,
so — consistent with website_discovery.py — this reads each listing's
OpenGraph/JSON-LD contract rather than parsing arbitrary markup.
"""
from __future__ import annotations
from typing import Iterator

from bs4 import BeautifulSoup

from src.config import SETTINGS
from src.discovery.base import BaseDiscoverer
from src.schema import RawRecord
from src.utils.http_client import ResilientClient

# Curated directory index pages known to list AI tools/collections.
DIRECTORY_SEEDS = [
    ("Product Hunt — AI", "collection", "https://www.producthunt.com/topics/artificial-intelligence"),
    ("Papers with Code", "collection", "https://paperswithcode.com/"),
    ("AI Models Directory", "collection", "https://huggingface.co/models"),
]


class DirectoryDiscoverer(BaseDiscoverer):
    source_name = "ai_directories"

    def __init__(self):
        super().__init__()
        self.client = ResilientClient(self.source_name, rps=SETTINGS.default_rps)

    @property
    def is_available(self) -> bool:
        return self.client.available

    def discover(self, limit: int) -> Iterator[RawRecord]:
        yielded = 0
        for name, entity_type, url in DIRECTORY_SEEDS:
            if yielded >= limit:
                break
            resp = self.client.get(url, expect_json=False)
            if resp is None:
                yield RawRecord(entity_type=entity_type, name=name, url=url,
                                 source_name="AI Directory", source_url=url)
                yielded += 1
                continue
            soup = BeautifulSoup(resp.text, "html.parser")
            og_title = soup.find("meta", attrs={"property": "og:title"})
            og_desc = soup.find("meta", attrs={"property": "og:description"})
            yield RawRecord(
                entity_type=entity_type,
                name=(og_title.get("content").strip() if og_title and og_title.get("content") else name),
                description=(og_desc.get("content").strip()[:500] if og_desc and og_desc.get("content") else ""),
                url=url,
                categories=["collection", "directory"],
                source_name="AI Directory",
                source_url=url,
            )
            yielded += 1
