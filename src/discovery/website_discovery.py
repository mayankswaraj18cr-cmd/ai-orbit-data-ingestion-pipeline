"""
Official product site discovery.

Rather than brute-force HTML scraping, this extracts structured
metadata that sites publish specifically for machine consumption:
OpenGraph tags (og:title, og:description) and JSON-LD
(schema.org/SoftwareApplication or Organization). This is the
"API-first mindset" applied to sources with no formal REST API —
we read the structured contract the site already exposes instead of
parsing arbitrary DOM.
"""
from __future__ import annotations
import json
import re
from typing import Iterator

from bs4 import BeautifulSoup

from src.config import SETTINGS
from src.discovery.base import BaseDiscoverer
from src.schema import RawRecord
from src.utils.http_client import ResilientClient

# Curated seed list: (product name, entity_type, official URL)
# In production this list is sourced from src/discovery/seeds/products.yaml
# and can grow without code changes.
PRODUCT_SEEDS = [
    ("OpenAI Platform", "tool", "https://openai.com"),
    ("Anthropic Claude", "tool", "https://www.anthropic.com"),
    ("Perplexity", "tool", "https://www.perplexity.ai"),
    ("Runway", "creative", "https://runwayml.com"),
    ("ElevenLabs", "creative", "https://elevenlabs.io"),
    ("Midjourney", "creative", "https://www.midjourney.com"),
    ("Notion AI", "personal", "https://www.notion.so"),
    ("GitHub Copilot", "tool", "https://github.com/features/copilot"),
    ("Figma AI", "creative", "https://www.figma.com"),
    ("Zapier", "tool", "https://zapier.com"),
    ("Boston Dynamics Spot", "robot", "https://bostondynamics.com/products/spot/"),
    ("Figure 02", "robot", "https://www.figure.ai"),
    ("Unitree G1", "robot", "https://www.unitree.com"),
    ("NVIDIA Jetson Orin", "device", "https://www.nvidia.com/en-us/autonomous-machines/embedded-systems/jetson-orin/"),
    ("Rabbit R1", "device", "https://www.rabbit.tech"),
    ("Humane AI Pin", "device", "https://www.humane.com"),
]


class WebsiteDiscoverer(BaseDiscoverer):
    source_name = "official_sites"

    def __init__(self):
        super().__init__()
        self.client = ResilientClient(self.source_name, rps=SETTINGS.default_rps)

    @property
    def is_available(self) -> bool:
        return self.client.available

    def discover(self, limit: int) -> Iterator[RawRecord]:
        yielded = 0
        for name, entity_type, url in PRODUCT_SEEDS:
            if yielded >= limit:
                break
            resp = self.client.get(url, expect_json=False)
            if resp is None:
                self.log.info("Unreachable, falling back to seed name only: %s", url)
                yield RawRecord(entity_type=entity_type, name=name, url=url,
                                 source_name="Official Site", source_url=url)
                yielded += 1
                continue
            rec = self._extract(resp.text, name, entity_type, url)
            yield rec
            yielded += 1

    @staticmethod
    def _extract(html: str, fallback_name: str, entity_type: str, url: str) -> RawRecord:
        soup = BeautifulSoup(html, "html.parser")

        def meta(prop: str) -> str | None:
            tag = soup.find("meta", attrs={"property": prop}) or soup.find("meta", attrs={"name": prop})
            return tag.get("content", "").strip() if tag and tag.get("content") else None

        name = meta("og:title") or fallback_name
        description = meta("og:description") or meta("description") or ""

        json_ld_data = {}
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                payload = json.loads(script.string or "{}")
                if isinstance(payload, list):
                    payload = payload[0] if payload else {}
                if payload.get("@type") in ("SoftwareApplication", "Organization", "Product"):
                    json_ld_data = payload
                    break
            except (json.JSONDecodeError, TypeError):
                continue

        # Strip name of common suffixes (" | Home", " - Official Site" etc.)
        name = re.sub(r"\s*[|\-–]\s*(Home|Official Site)?\s*$", "", name).strip() or fallback_name

        return RawRecord(
            entity_type=entity_type,
            name=name,
            description=description[:500],
            url=url,
            categories=[entity_type],
            source_name="Official Site",
            source_url=url,
            metadata={
                "structured_data_found": bool(json_ld_data),
                **({"applicationCategory": json_ld_data.get("applicationCategory")}
                   if json_ld_data.get("applicationCategory") else {}),
            },
        )
