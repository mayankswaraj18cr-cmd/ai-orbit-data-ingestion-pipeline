import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.deduplication.entity_resolver import dedup_stage
from src.schema import RawRecord


def _rec(name, url, entity_type="tool", **kw):
    return RawRecord(entity_type=entity_type, name=name, url=url, **kw)


def test_exact_hash_duplicate_merged():
    recs = [_rec("OpenAI", "https://openai.com"), _rec("OpenAI", "https://openai.com")]
    out, log = dedup_stage(recs)
    assert len(out) == 1
    assert any(e["tier"] == 1 for e in log)


def test_same_url_different_name_merged():
    recs = [_rec("OpenAI Platform", "https://openai.com"), _rec("OpenAI API", "https://openai.com")]
    out, log = dedup_stage(recs)
    assert len(out) == 1


def test_fuzzy_name_variant_merged():
    recs = [_rec("Open AI", "https://a.example.com"), _rec("OpenAI", "https://b.example.com")]
    out, log = dedup_stage(recs)
    assert len(out) == 1
    assert any(e["tier"] == 3 and e["reason"] == "fuzzy_name_auto" for e in log)


def test_genuinely_different_entities_not_merged():
    recs = [_rec("Anthropic", "https://anthropic.com"), _rec("OpenAI", "https://openai.com")]
    out, log = dedup_stage(recs)
    assert len(out) == 2


def test_different_entity_types_not_merged_even_if_same_name():
    recs = [_rec("Llama", "https://a.example.com", entity_type="model"),
            _rec("Llama", "https://b.example.com", entity_type="tool")]
    out, log = dedup_stage(recs)
    assert len(out) == 2
