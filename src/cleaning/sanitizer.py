"""
Cleaning stage: sanitize text extracted from HTML/RSS feeds (spec
section 6, "Sanitization" requirement) and reject structurally broken
records before they reach normalization.
"""
from __future__ import annotations
import re

from src.schema import RawRecord
from src.utils.logger import get_logger

log = get_logger("cleaning")

_TAG_RE = re.compile(r"<[^>]+>")
_MULTI_SPACE_RE = re.compile(r"[ \t]{2,}")
_BOILERPLATE_PATTERNS = [
    re.compile(r"click here to (read more|learn more|subscribe)", re.I),
    re.compile(r"this article (originally )?appeared", re.I),
    re.compile(r"^\s*(advertisement|sponsored)\s*$", re.I),
]
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _strip_html(text: str) -> str:
    return _TAG_RE.sub("", text)


def _strip_boilerplate(text: str) -> str:
    for pattern in _BOILERPLATE_PATTERNS:
        text = pattern.sub("", text)
    return text


def _sanitize(text: str) -> str:
    text = _strip_html(text)
    text = _CONTROL_CHARS_RE.sub("", text)
    text = _strip_boilerplate(text)
    text = _MULTI_SPACE_RE.sub(" ", text).strip()
    return text


def clean_stage(records: list[RawRecord]) -> tuple[list[RawRecord], list[dict]]:
    cleaned: list[RawRecord] = []
    rejected: list[dict] = []

    for rec in records:
        rec.name = _sanitize(rec.name)
        rec.description = _sanitize(rec.description)
        rec.categories = [_sanitize(c) for c in rec.categories]

        if not rec.name.strip():
            rejected.append({"stage": "cleaning", "reason": "empty name after sanitization",
                              "entity_type": rec.entity_type, "source": rec.source_name})
            continue
        if rec.entity_type != "collection" and not rec.url:
            rejected.append({"stage": "cleaning", "reason": "missing url",
                              "entity_type": rec.entity_type, "name": rec.name,
                              "source": rec.source_name})
            continue

        cleaned.append(rec)

    log.info("Cleaning: %d in -> %d cleaned, %d rejected", len(records), len(cleaned), len(rejected))
    return cleaned, rejected
