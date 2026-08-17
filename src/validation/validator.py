"""
Validation stage — final gate before data/entities.json is written.

Checks:
- Required common-schema fields present and non-empty (id, entity_type,
  name, url-or-exempt, source).
- entity_type in the controlled vocabulary.
- Specialized metadata fields present per SPECIALIZED_FIELDS
  (missing fields are filled with an explicit "unspecified" sentinel
  rather than silently dropped — a null is data, not an error).
- URL well-formed (scheme + netloc) when present.
- Computes a 0-1 `quality_score` per entity (completeness-based) so
  downstream consumers can rank/filter without re-deriving it.
- Relationship validation: subject_id/object_id must reference real
  entities in the final set, and predicate must be in the controlled
  vocabulary — dangling edges are dropped and logged, never shipped.
"""
from __future__ import annotations
from urllib.parse import urlsplit

from src.config import ENTITY_TYPES, RELATIONSHIP_TYPES
from src.schema import Entity, Relationship, SPECIALIZED_FIELDS
from src.utils.logger import get_logger

log = get_logger("validation")

REQUIRED_COMMON_FIELDS = ["id", "entity_type", "name"]
URL_EXEMPT_TYPES = {"task"}  # abstract taxonomy entries have no canonical URL


def _valid_url(url: str) -> bool:
    if not url:
        return False
    parts = urlsplit(url)
    return bool(parts.scheme in ("http", "https") and parts.netloc)


def _quality_score(e: Entity) -> float:
    """Weighted completeness score in [0, 1]. Each boolean check
    contributes 1.0 or 0.0; the specialized-fields check contributes a
    fraction (fields filled / fields required)."""
    scores: list[float] = [
        1.0 if e.name else 0.0,
        1.0 if (e.description and len(e.description) >= 20) else 0.0,
        1.0 if (_valid_url(e.url) or e.entity_type in URL_EXEMPT_TYPES) else 0.0,
        1.0 if e.categories else 0.0,
        1.0 if e.source.name else 0.0,
    ]
    specialized = SPECIALIZED_FIELDS.get(e.entity_type)
    if specialized:
        filled = sum(1 for f in specialized if e.metadata.get(f) not in (None, "", "unspecified"))
        scores.append(filled / len(specialized))
    else:
        scores.append(1.0)
    return round(sum(scores) / len(scores), 3)


def validate_stage(entities: list[Entity]) -> tuple[list[Entity], list[dict]]:
    valid: list[Entity] = []
    rejected: list[dict] = []

    for e in entities:
        problems = []
        if not e.id or not e.name:
            problems.append("missing required field (id/name)")
        if e.entity_type not in ENTITY_TYPES:
            problems.append(f"invalid entity_type '{e.entity_type}'")
        if not _valid_url(e.url) and e.entity_type not in URL_EXEMPT_TYPES:
            problems.append("missing/malformed url")

        if problems:
            rejected.append({"stage": "validation", "name": e.name, "entity_type": e.entity_type,
                              "problems": problems})
            continue

        # Backfill specialized fields with explicit sentinel rather than dropping the record
        for field_name in SPECIALIZED_FIELDS.get(e.entity_type, []):
            e.metadata.setdefault(field_name, "unspecified")

        e.quality_score = _quality_score(e)
        valid.append(e)

    log.info("Validation: %d in -> %d valid, %d rejected", len(entities), len(valid), len(rejected))
    return valid, rejected


def validate_relationships(relationships: list[Relationship], entities: list[Entity]) -> tuple[list[Relationship], list[dict]]:
    valid_ids = {e.id for e in entities}
    valid: list[Relationship] = []
    rejected: list[dict] = []

    for r in relationships:
        problems = []
        if r.predicate not in RELATIONSHIP_TYPES:
            problems.append(f"invalid predicate '{r.predicate}'")
        if r.subject_id not in valid_ids:
            problems.append("dangling subject_id")
        if r.object_id not in valid_ids:
            problems.append("dangling object_id")
        if problems:
            rejected.append({"stage": "relationship_validation", "predicate": r.predicate, "problems": problems})
            continue
        valid.append(r)

    log.info("Relationship validation: %d in -> %d valid, %d rejected",
              len(relationships), len(valid), len(rejected))
    return valid, rejected
