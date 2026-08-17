"""
Normalization stage: apply URL normalization, canonicalize known name
variants (spec example: "OpenAI" vs "Open AI"), normalize dates to
ISO-8601, and constrain entity_type to the controlled vocabulary.
"""
from __future__ import annotations
import re
from datetime import datetime, timezone

from dateutil import parser as dateutil_parser

from src.config import ENTITY_TYPES
from src.normalization.url_normalizer import normalize_url
from src.schema import RawRecord
from src.utils.logger import get_logger

log = get_logger("normalization")

# Small seed alias table for well-known entities with common name
# variants. Extended over time as new variants are observed in data
# (see src/deduplication/entity_resolver.py for the fuzzy-match layer
# that catches variants NOT in this table).
NAME_ALIASES: dict[str, str] = {
    "open ai": "OpenAI",
    "openai inc": "OpenAI",
    "google deepmind": "Google DeepMind",
    "deepmind": "Google DeepMind",
    "meta ai": "Meta AI",
    "meta platforms": "Meta AI",
    "microsoft corp": "Microsoft",
    "microsoft corporation": "Microsoft",
    "anthropic pbc": "Anthropic",
    "hugging face": "Hugging Face",
    "huggingface": "Hugging Face",
    "stability ai": "Stability AI",
    "stabilityai": "Stability AI",
    "mistral": "Mistral AI",
    "x ai": "xAI",
    "elevenlabs": "ElevenLabs",
    "eleven labs": "ElevenLabs",
}

_TRAILING_PUNCT_RE = re.compile(r"[\s\-–—|:]+$")


def _canonicalize_name(name: str) -> str:
    key = name.strip().lower()
    if key in NAME_ALIASES:
        return NAME_ALIASES[key]
    return _TRAILING_PUNCT_RE.sub("", name.strip())


def _normalize_date(value) -> str | None:
    if not value:
        return None
    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(value, tz=timezone.utc).isoformat()
        except (ValueError, OSError):
            return None
    try:
        dt = dateutil_parser.parse(str(value))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    except (ValueError, OverflowError, TypeError):
        return None


def normalize_stage(records: list[RawRecord]) -> tuple[list[RawRecord], list[dict]]:
    normalized: list[RawRecord] = []
    rejected: list[dict] = []

    for rec in records:
        if rec.entity_type not in ENTITY_TYPES:
            rejected.append({"stage": "normalization", "reason": f"unknown entity_type '{rec.entity_type}'",
                              "name": rec.name, "source": rec.source_name})
            continue

        rec.url = normalize_url(rec.url)
        rec.name = _canonicalize_name(rec.name)
        rec.categories = sorted({c.strip().lower() for c in rec.categories if c.strip()})

        for date_field in ("last_updated", "published_at"):
            if date_field in rec.metadata:
                rec.metadata[date_field] = _normalize_date(rec.metadata[date_field])

        normalized.append(rec)

    log.info("Normalization: %d in -> %d normalized, %d rejected",
              len(records), len(normalized), len(rejected))
    return normalized, rejected
