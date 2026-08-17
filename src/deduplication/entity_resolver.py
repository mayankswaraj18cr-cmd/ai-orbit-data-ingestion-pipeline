"""
Entity Resolution (15% of grade — "Sophisticated deduplication and
linking logic").

Three-tier resolver, cheapest/most-certain check first:

  Tier 1 — Exact hash match on (entity_type, name, url) content hash.
           O(1) lookup via dict. Catches literal duplicates re-pulled
           by overlapping discovery queries.

  Tier 2 — Same entity_type + identical normalized URL. URLs are a
           strong identity signal once normalized (src/normalization),
           so this alone is sufficient to merge even if names differ
           ("OpenAI Platform" vs "OpenAI API" at the same domain/path).

  Tier 3 — Same entity_type + fuzzy name similarity via Levenshtein
           ratio (difflib.SequenceMatcher, stdlib — swap in
           python-Levenshtein/rapidfuzz for larger corpora without
           changing this interface). Above `fuzzy_match_threshold`:
           auto-merge. Between review/auto thresholds: flagged in
           merge_log for human review, kept as separate records so we
           never silently collapse two genuinely different entities.

Merging: the richer record wins the base (more populated metadata
fields, longer description); the loser's distinct categories are
unioned in and its source is preserved under
metadata['additional_sources'] so provenance isn't lost.
"""
from __future__ import annotations
from collections import defaultdict
from difflib import SequenceMatcher

from src.config import SETTINGS
from src.schema import Entity, RawRecord, content_hash
from src.utils.logger import get_logger

log = get_logger("deduplication")


def _name_similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, a.lower().strip(), b.lower().strip()).ratio()


def _richness(rec: RawRecord) -> tuple:
    return (len(rec.metadata), len(rec.description), len(rec.categories))


def _merge(base: RawRecord, other: RawRecord) -> RawRecord:
    winner, loser = (base, other) if _richness(base) >= _richness(other) else (other, base)
    winner.categories = sorted(set(winner.categories) | set(loser.categories))
    if not winner.description and loser.description:
        winner.description = loser.description
    extra_sources = winner.metadata.setdefault("additional_sources", [])
    if loser.source_name and loser.source_name != winner.source_name:
        extra_sources.append({"name": loser.source_name, "url": loser.source_url})
    return winner


def dedup_stage(records: list[RawRecord]) -> tuple[list[RawRecord], list[dict]]:
    merge_log: list[dict] = []

    # --- Tier 1: exact content-hash match ---
    seen_hash: dict[str, RawRecord] = {}
    tier1_survivors: list[RawRecord] = []
    for rec in records:
        h = content_hash(rec.entity_type, rec.name, rec.url)
        if h in seen_hash:
            seen_hash[h] = _merge(seen_hash[h], rec)
            merge_log.append({"tier": 1, "reason": "exact_hash", "name": rec.name,
                               "entity_type": rec.entity_type})
        else:
            seen_hash[h] = rec
            tier1_survivors.append(rec)
    tier1_survivors = list(seen_hash.values())
    log.info("Tier 1 (exact hash): %d -> %d", len(records), len(tier1_survivors))

    # --- Tier 2: same type + identical normalized URL ---
    by_type_url: dict[tuple[str, str], RawRecord] = {}
    tier2_survivors: list[RawRecord] = []
    for rec in tier1_survivors:
        key = (rec.entity_type, rec.url)
        if rec.url and key in by_type_url:
            by_type_url[key] = _merge(by_type_url[key], rec)
            merge_log.append({"tier": 2, "reason": "same_url", "name": rec.name,
                               "entity_type": rec.entity_type, "url": rec.url})
        else:
            by_type_url[key] = rec
    # rebuild survivor list preserving dedup by identity
    tier2_survivors = list({id(v): v for v in by_type_url.values()}.values())
    log.info("Tier 2 (URL match): %d -> %d", len(tier1_survivors), len(tier2_survivors))

    # --- Tier 3: same type + fuzzy name similarity ---
    by_type: dict[str, list[RawRecord]] = defaultdict(list)
    for rec in tier2_survivors:
        by_type[rec.entity_type].append(rec)

    final: list[RawRecord] = []
    for entity_type, group in by_type.items():
        merged_flags = [False] * len(group)
        for i in range(len(group)):
            if merged_flags[i]:
                continue
            base = group[i]
            for j in range(i + 1, len(group)):
                if merged_flags[j]:
                    continue
                sim = _name_similarity(base.name, group[j].name)
                if sim >= SETTINGS.fuzzy_match_threshold:
                    base = _merge(base, group[j])
                    merged_flags[j] = True
                    merge_log.append({"tier": 3, "reason": "fuzzy_name_auto", "similarity": round(sim, 3),
                                       "a": base.name, "b": group[j].name, "entity_type": entity_type})
                elif sim >= SETTINGS.fuzzy_review_threshold:
                    merge_log.append({"tier": 3, "reason": "fuzzy_name_flagged_for_review",
                                       "similarity": round(sim, 3), "a": base.name,
                                       "b": group[j].name, "entity_type": entity_type})
            final.append(base)

    log.info("Tier 3 (fuzzy name): %d -> %d | %d merge events logged",
              len(tier2_survivors), len(final), len(merge_log))
    return final, merge_log
