import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.schema import Entity, RawRecord, Source
from src.validation.validator import validate_stage


def _entity(**overrides):
    base = dict(
        id="id-1", entity_type="tool", name="Test Tool",
        description="A tool that does something useful for at least twenty characters.",
        url="https://example.com/tool", categories=["tools"],
        source=Source(name="Official Site", url="https://example.com"),
        metadata={},
    )
    base.update(overrides)
    return Entity(**base)


def test_valid_entity_passes():
    valid, rejected = validate_stage([_entity()])
    assert len(valid) == 1
    assert len(rejected) == 0
    assert valid[0].quality_score > 0.8


def test_invalid_entity_type_rejected():
    valid, rejected = validate_stage([_entity(entity_type="bogus")])
    assert len(valid) == 0
    assert len(rejected) == 1


def test_missing_url_rejected_for_non_exempt_type():
    valid, rejected = validate_stage([_entity(url="")])
    assert len(valid) == 0


def test_task_exempt_from_url_requirement():
    valid, rejected = validate_stage([_entity(entity_type="task", url="")])
    assert len(valid) == 1


def test_specialized_fields_backfilled():
    valid, _ = validate_stage([_entity(entity_type="model", metadata={"license": "MIT"})])
    assert valid[0].metadata["modalities"] == "unspecified"
    assert valid[0].metadata["provider"] == "unspecified"
    assert valid[0].metadata["license"] == "MIT"
