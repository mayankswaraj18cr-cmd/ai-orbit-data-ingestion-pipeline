"""
Extraction stage: bridges heterogeneous discovery output (each source
speaks a different dialect — GitHub JSON, RSS/Atom, HTML meta tags,
YouTube search results) into one consistent RawRecord shape the rest
of the pipeline can treat uniformly.

Responsibilities:
- HTML entity / unicode decoding (RSS + scraped HTML both leak entities
  like &amp; and smart quotes).
- Whitespace collapsing.
- Dropping records with no usable identity (no name AND no url) —
  these are unrecoverable, not "dirty", so they're rejected here
  rather than limping into Cleaning.
- Field length capping to keep the dataset well-formed.
"""
from __future__ import annotations
import html
import re

from src.schema import RawRecord
from src.utils.logger import get_logger

log = get_logger("extraction")

MAX_NAME_LEN = 200
MAX_DESC_LEN = 800
_WS_RE = re.compile(r"\s+")


def _clean_text(value: str, max_len: int) -> str:
    if not value:
        return ""
    value = html.unescape(value)
    value = _WS_RE.sub(" ", value).strip()
    return value[:max_len]


def extract_stage(raw_records: list[RawRecord]) -> tuple[list[RawRecord], list[dict]]:
    """Returns (extracted, rejected) — rejected entries carry a reason
    for the run report / rejects.json audit trail."""
    extracted: list[RawRecord] = []
    rejected: list[dict] = []

    for rec in raw_records:
        if not rec.name and not rec.url:
            rejected.append({"stage": "extraction", "reason": "no name or url",
                              "entity_type": rec.entity_type, "source": rec.source_name})
            continue

        rec.name = _clean_text(rec.name, MAX_NAME_LEN) or rec.url
        rec.description = _clean_text(rec.description, MAX_DESC_LEN)
        rec.categories = [_clean_text(c, 60) for c in rec.categories if c and c.strip()]
        extracted.append(rec)

    log.info("Extraction: %d in -> %d extracted, %d rejected",
              len(raw_records), len(extracted), len(rejected))
    return extracted, rejected
