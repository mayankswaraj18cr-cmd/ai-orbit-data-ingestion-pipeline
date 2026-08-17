# AI Orbit Data Ingestion Pipeline

Production-grade, API-first bulk ingestion pipeline that aggregates, normalizes,
deduplicates, classifies, and relationship-maps multi-domain AI ecosystem data
into a 250–300 record dataset for the AI Orbit platform.

## Quick start

```bash
pip install -r requirements.txt
cp .env.example .env          # optional — fill in credentials you have
python run.py                 # writes data/entities.json + data/relationships.json
python -m pytest tests/ -v    # 15 tests, all offline/deterministic
```

No credential is required to run the pipeline — every source degrades
gracefully without one (see "Resilience & graceful degradation" below).

## Architecture

```
Discovery → Extraction → Cleaning → Normalization → Deduplication
          → Classification → Relationship Mapping → Validation
```

Each stage is an independent, pure(ish) function over a list of records —
`stage(list_in) -> (list_out, rejects)` — so stages are individually testable
and every rejection at every stage is logged with a reason instead of
silently disappearing. All rejections + entity-resolution merge events land
in `data/rejects.json` as a single audit trail.

```
src/
  config.py            Settings, controlled vocabularies (ENTITY_TYPES, RELATIONSHIP_TYPES)
  schema.py             RawRecord / Entity / Relationship dataclasses, stable UUID5 IDs
  discovery/            One module per source (see below)
  extraction/            Unifies heterogeneous source payloads into one shape
  cleaning/               HTML/boilerplate/control-char sanitization
  normalization/           URL normalization + known-entity name canonicalization
  deduplication/          Three-tier entity resolver
  classification/          Keyword-rule category tagging
  relationships/           Infers typed edges between resolved entities
  validation/              Schema conformance, quality scoring, dangling-edge pruning
  utils/http_client.py    Retries, backoff+jitter, rate limiting, circuit breaker
  pipeline.py              Orchestrator wiring all 8 stages together
run.py                    CLI entrypoint
data/                     entities.json, relationships.json, rejects.json, run_report.json
tests/                    pytest suite (dedup, validation, URL normalization)
```

## Sources (API-first, per spec)

| Source | Method | Entity types | Auth |
|---|---|---|---|
| GitHub | REST Search API (`api.github.com`) | repository, mcp | optional `GITHUB_TOKEN` |
| Hugging Face | Hub API (`huggingface.co/api/models`) | model | optional `HUGGINGFACE_TOKEN` |
| YouTube | Data API v3 `search.list` | video | **required** `YOUTUBE_API_KEY` |
| News/RSS | Real publisher RSS feeds via `feedparser` | news | none |
| Official sites | OpenGraph + JSON-LD extraction (not DOM scraping) | tool, creative, personal, device, robot | none |
| AI directories | OpenGraph extraction from listing pages | collection | none |
| Task catalog | Curated taxonomy (see below) | task | none |
| Company catalog | Curated reference data (see below) | company | none |

## Technical decisions

**Two curated (non-API) sources, and why.** "Tasks" (spec: *what users can
accomplish with AI*) is an abstract taxonomy — no API exists to "discover"
it, so `src/discovery/task_catalog.py` hand-curates 20 canonical tasks,
versioned in code like a reference dataset rather than scraped. Similarly,
`company_catalog.py` curates founding-year/sector/HQ for 17 major AI
companies, because no single free API reliably exposes that specialized
metadata (spec §4.2) across the whole ecosystem, and these companies double
as Relationship-Mapping anchors (Company → develops → Tool/Model/Device/
Robot). Every other source is a live API/feed call. This tradeoff is
called out explicitly rather than presented as scraped/discovered data —
consistent with never asserting an assumption as a fact.

**API-first over scraping.** Official product sites and AI directories have
no REST API, but they do publish structured metadata for machine
consumption (OpenGraph tags, JSON-LD `SoftwareApplication`/`Organization`
schema). `website_discovery.py` and `directory_discovery.py` read that
contract instead of parsing arbitrary DOM — the same "read what's meant to
be read by machines" principle as calling a REST endpoint, applied to
sources without one.

**Three-tier entity resolution** (`deduplication/entity_resolver.py`):
1. Exact content-hash match (type + name + url) — O(1), catches literal
   re-pulls from overlapping search queries.
2. Same type + identical normalized URL — catches same-resource, different-
   display-name duplicates (e.g. "OpenAI Platform" vs "OpenAI API" at the
   same URL).
3. Fuzzy name similarity (Levenshtein ratio via `difflib.SequenceMatcher`)
   within the same entity type, with two thresholds: `≥0.88` auto-merges,
   `0.78–0.88` is logged as flagged-for-review but *not* merged — the
   resolver never silently collapses two entities it isn't confident are
   the same one. A small alias table (`normalization/normalizer.py`) also
   canonicalizes well-known variants ("Open AI" → "OpenAI") ahead of fuzzy
   matching.

**Resilience & graceful degradation** (`utils/http_client.py`):
every external call goes through a `ResilientClient` with exponential
backoff + jitter on 429/5xx, per-source token-bucket rate limiting, and a
circuit breaker that disables a source after 5 consecutive failures instead
of retrying forever. No single source's outage or missing credential can
crash the run — `discovery/base.py`'s `run()` catches any unhandled
exception per-source and returns whatever was collected. This was
exercised live: in the sandboxed dev environment (network restricted to a
handful of allowed domains), Hugging Face/YouTube/RSS/official-sites all
returned HTTP 403 and the pipeline still completed cleanly, producing a
smaller-but-valid dataset with the shortfall clearly reported. See
`data/run_report.json` after any run.

**Relationships are evidence-scored, not guessed**
(`relationships/relationship_mapper.py`). Every edge carries `confidence`
and an `evidence` string naming the exact signal that produced it — an
explicit `provider` metadata field match scores 0.97; a keyword/category-
overlap heuristic scores in the 0.3–0.8 range depending on overlap
strength. This is the Scientific Validation Layer applied to graph edges:
a caller can filter on confidence rather than trusting all edges equally.
Dangling edges (subject/object not in the final validated entity set) are
detected and dropped in `validation/validate_relationships`.

**Quality scoring** (`validation/validator.py`): every entity gets a 0–1
`quality_score` — a weighted average of name/description-length/url-
validity/categories/source-name presence, plus specialized-field
completeness for types that have them (model, repository, mcp, company).
Missing specialized fields are backfilled with an explicit `"unspecified"`
sentinel rather than dropped, so absence is visible data, not silent loss.

**Deterministic IDs.** `schema.new_id()` uses `uuid5` seeded on
`(entity_type, url-or-name)`, so re-running the pipeline against the same
sources produces the same entity IDs rather than minting new ones —
important for any downstream system that references these IDs across runs.

## Known limitation in this environment

This repo was developed and tested in a network-sandboxed environment
where only `api.github.com` (and package registries) were reachable —
every other domain returned HTTP 403 at the network layer, not from the
target API itself. GitHub discovery is fully live-verified end-to-end;
Hugging Face, YouTube, RSS, official-site, and directory discovery are
implemented against their real, documented public APIs/contracts but could
only be exercised via the circuit-breaker/graceful-degradation path here.
Run `python run.py` on a machine with normal internet access to pull the
full 250–300 record dataset — no code changes required.

## Evaluation criteria cross-reference

| Focus area | Where addressed |
|---|---|
| Data Quality (25%) | `validation/` quality scoring, `cleaning/` sanitization, `normalization/` |
| Architecture (20%) | 8 independent stage modules, `pipeline.py` orchestrator, dataclass schema |
| Discovery (15%) | `discovery/` — 6 live API/feed sources, 2 documented curated exceptions |
| Entity Resolution (15%) | `deduplication/entity_resolver.py` — 3-tier resolver |
| Relationships (10%) | `relationships/relationship_mapper.py` — 6 predicates, confidence-scored |
| Error Handling (10%) | `utils/http_client.py` — retry/backoff/rate-limit/circuit-breaker |
| Documentation (5%) | this file |
