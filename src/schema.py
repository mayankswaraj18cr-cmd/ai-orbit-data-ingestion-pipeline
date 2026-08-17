"""
Common + specialized entity schema.

Every record in the pipeline converges on RawRecord -> Entity before it
reaches data/entities.json. The common schema mirrors section 4.1 of the
spec exactly; specialized metadata (4.2) lives in `metadata` and is
validated per entity_type by src/validation/validator.py.
"""
from __future__ import annotations
import uuid
import hashlib
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any


def new_id(namespace: str, seed: str) -> str:
    """Stable, deterministic UUID5 so re-runs don't mint duplicate IDs
    for the same logical entity (same namespace + natural key)."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"{namespace}:{seed.lower().strip()}"))


def content_hash(*parts: str) -> str:
    """Used for cheap exact-duplicate detection pre-fuzzy-matching."""
    h = hashlib.sha256()
    for p in parts:
        h.update((p or "").strip().lower().encode("utf-8"))
        h.update(b"|")
    return h.hexdigest()[:16]


@dataclass
class Source:
    name: str
    url: str


@dataclass
class RawRecord:
    """Output of the Extraction stage — pre-cleaning, pre-normalization.
    Deliberately permissive; nothing here is assumed trustworthy yet."""
    entity_type: str
    name: str
    description: str = ""
    url: str = ""
    categories: list[str] = field(default_factory=list)
    source_name: str = ""
    source_url: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)
    discovered_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


@dataclass
class Entity:
    """Final, validated record written to data/entities.json."""
    id: str
    entity_type: str
    name: str
    description: str
    url: str
    categories: list[str]
    source: Source
    metadata: dict[str, Any] = field(default_factory=dict)
    quality_score: float = 0.0
    dedup_hash: str = ""
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> dict:
        d = asdict(self)
        d["source"] = asdict(self.source)
        return d

    @staticmethod
    def from_raw(raw: RawRecord) -> "Entity":
        eid = new_id(raw.entity_type, raw.url or raw.name)
        return Entity(
            id=eid,
            entity_type=raw.entity_type,
            name=raw.name,
            description=raw.description,
            url=raw.url,
            categories=raw.categories,
            source=Source(name=raw.source_name, url=raw.source_url),
            metadata=raw.metadata,
            dedup_hash=content_hash(raw.entity_type, raw.name, raw.url),
        )


@dataclass
class Relationship:
    id: str
    subject_id: str
    predicate: str
    object_id: str
    confidence: float = 1.0
    evidence: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def make(subject_id: str, predicate: str, object_id: str,
             confidence: float = 1.0, evidence: str = "") -> "Relationship":
        rid = new_id("relationship", f"{subject_id}:{predicate}:{object_id}")
        return Relationship(rid, subject_id, predicate, object_id, confidence, evidence)


# --- Specialized metadata field requirements (section 4.2) ---
SPECIALIZED_FIELDS: dict[str, list[str]] = {
    "model": ["license", "modalities", "provider"],
    "repository": ["stars", "primary_language", "last_updated"],
    "mcp": ["install_method", "runtime_requirements"],
    "company": ["founding_year", "industry_sector", "headquarters"],
}
