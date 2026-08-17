"""
Pipeline orchestrator.

Discovery -> Extraction -> Cleaning -> Normalization -> Deduplication
-> Classification -> Relationship Mapping -> Validation

Each stage is called independently, logs its own in/out counts, and
every rejection at every stage is captured (not silently dropped) into
a single rejects.json audit trail. This is the "chunk, solve, verify,
merge" discipline applied at the pipeline level: each source is its
own chunk, discovered independently, and only merged into one dataset
at the deduplication boundary.
"""
from __future__ import annotations
import json
import time
from datetime import datetime, timezone

from src.classification import classify_stage
from src.cleaning import clean_stage
from src.config import SETTINGS
from src.deduplication import dedup_stage
from src.discovery import ALL_DISCOVERERS
from src.extraction import extract_stage
from src.normalization import normalize_stage
from src.relationships import map_relationships
from src.schema import Entity, RawRecord
from src.utils.logger import get_logger
from src.validation import validate_relationships, validate_stage

log = get_logger("pipeline")


def _run_discovery(per_source_limit: int) -> list[RawRecord]:
    all_records: list[RawRecord] = []
    source_counts: dict[str, int] = {}
    for discoverer_cls in ALL_DISCOVERERS:
        discoverer = discoverer_cls()
        log.info("--- Discovery: %s (limit=%d) ---", discoverer.source_name, per_source_limit)
        records = discoverer.run(per_source_limit)
        all_records.extend(records)
        source_counts[discoverer.source_name] = len(records)
    log.info("Discovery totals: %s", source_counts)
    return all_records


def run_pipeline(target_records: int = SETTINGS.target_records_max,
                  per_source_limit: int = 40) -> dict:
    started = time.monotonic()
    all_rejects: list[dict] = []

    # 1. Discovery
    raw = _run_discovery(per_source_limit)

    # 2. Extraction
    extracted, rej = extract_stage(raw)
    all_rejects.extend(rej)

    # 3. Cleaning
    cleaned, rej = clean_stage(extracted)
    all_rejects.extend(rej)

    # 4. Normalization
    normalized, rej = normalize_stage(cleaned)
    all_rejects.extend(rej)

    # 5. Deduplication (Entity Resolution)
    deduped, merge_log = dedup_stage(normalized)

    # 6. Classification
    classified = classify_stage(deduped)

    # Trim to target dataset size (250-300), prioritizing highest-signal
    # records: entities with richer metadata sort first.
    classified.sort(key=lambda r: (len(r.metadata), len(r.description)), reverse=True)
    final_raw = classified[:target_records]

    # Convert to final Entity records (assigns stable UUIDs)
    entities = [Entity.from_raw(r) for r in final_raw]

    # 7. Relationship Mapping (runs on final entity set — needs real IDs)
    relationships = map_relationships(entities)

    # 8. Validation
    valid_entities, entity_rejects = validate_stage(entities)
    all_rejects.extend(entity_rejects)
    valid_relationships, rel_rejects = validate_relationships(relationships, valid_entities)
    all_rejects.extend(rel_rejects)

    elapsed = time.monotonic() - started

    report = {
        "run_at": datetime.now(timezone.utc).isoformat(),
        "elapsed_seconds": round(elapsed, 2),
        "raw_discovered": len(raw),
        "final_entity_count": len(valid_entities),
        "final_relationship_count": len(valid_relationships),
        "entities_by_type": _count_by(valid_entities, lambda e: e.entity_type),
        "relationships_by_predicate": _count_by(valid_relationships, lambda r: r.predicate),
        "total_rejected": len(all_rejects),
        "merge_events": len(merge_log),
        "within_target_range": SETTINGS.target_records_min <= len(valid_entities) <= SETTINGS.target_records_max,
    }

    _write_outputs(valid_entities, valid_relationships, all_rejects + merge_log, report)
    log.info("Pipeline complete in %.1fs — %d entities, %d relationships, %d rejected.",
              elapsed, len(valid_entities), len(valid_relationships), len(all_rejects))
    return report


def _count_by(items, keyfn) -> dict:
    counts: dict[str, int] = {}
    for item in items:
        k = keyfn(item)
        counts[k] = counts.get(k, 0) + 1
    return dict(sorted(counts.items(), key=lambda kv: -kv[1]))


def _write_outputs(entities: list[Entity], relationships, rejects: list[dict], report: dict) -> None:
    SETTINGS.entities_file.parent.mkdir(parents=True, exist_ok=True)

    with open(SETTINGS.entities_file, "w", encoding="utf-8") as f:
        json.dump([e.to_dict() for e in entities], f, indent=2, ensure_ascii=False)

    with open(SETTINGS.relationships_file, "w", encoding="utf-8") as f:
        json.dump([r.to_dict() for r in relationships], f, indent=2, ensure_ascii=False)

    with open(SETTINGS.rejects_file, "w", encoding="utf-8") as f:
        json.dump(rejects, f, indent=2, ensure_ascii=False, default=str)

    with open(SETTINGS.run_report_file, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    log.info("Wrote outputs to %s", SETTINGS.entities_file.parent)
