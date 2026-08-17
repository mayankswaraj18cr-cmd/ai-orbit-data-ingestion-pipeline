"""
Classification stage.

Two responsibilities:
1. Enrich `categories` with keyword-rule tags derived from name +
   description, on top of whatever the source already supplied
   (e.g. GitHub topics). This is a deterministic, auditable
   classifier — no black-box ML model, so every tag traces to a
   specific rule (important given the Hallucination Prevention /
   Scientific Validation requirements: nothing here is "guessed").
2. Tag entities discovered within the current run as belonging to
   the "New/Recently added" category (spec section 3 row 14),
   satisfying that category without needing a separate source.
"""
from __future__ import annotations
from datetime import datetime, timedelta, timezone

from src.schema import RawRecord
from src.utils.logger import get_logger

log = get_logger("classification")

RECENCY_WINDOW = timedelta(days=7)

# entity_type -> baseline category tag (always applied)
TYPE_CATEGORY_MAP = {
    "tool": ["tools"],
    "task": ["tasks"],
    "company": ["companies"],
    "news": ["news"],
    "video": ["videos"],
    "robot": ["robots"],
    "device": ["devices"],
    "model": ["models"],
    "repository": ["repositories"],
    "mcp": ["mcp"],
    "collection": ["collections"],
    "personal": ["personal"],
    "creative": ["creative"],
}

# keyword -> category tag, checked against name + description (lowercased)
KEYWORD_RULES: dict[str, str] = {
    "chatbot": "personal", "assistant": "personal", "productivity": "personal",
    "image generation": "creative", "text-to-image": "creative", "music generation": "creative",
    "video generation": "creative", "voice clone": "creative", "art": "creative",
    "robot": "robots", "robotics": "robots", "humanoid": "robots",
    "chip": "devices", "hardware": "devices", "edge device": "devices", "wearable": "devices",
    "benchmark": "tasks", "fine-tun": "tasks", "reasoning": "tasks",
    "server": "mcp", "protocol": "mcp",
    "funding": "news", "acquisition": "news", "launch": "news", "announce": "news",
}


def classify_stage(records: list[RawRecord]) -> list[RawRecord]:
    now = datetime.now(timezone.utc)
    for rec in records:
        tags = set(rec.categories)
        tags.update(TYPE_CATEGORY_MAP.get(rec.entity_type, []))

        haystack = f"{rec.name} {rec.description}".lower()
        for keyword, tag in KEYWORD_RULES.items():
            if keyword in haystack:
                tags.add(tag)

        try:
            discovered = datetime.fromisoformat(rec.discovered_at)
            if now - discovered <= RECENCY_WINDOW:
                tags.add("new")
        except (ValueError, TypeError):
            pass

        rec.categories = sorted(tags)

    log.info("Classification: tagged %d records.", len(records))
    return records
