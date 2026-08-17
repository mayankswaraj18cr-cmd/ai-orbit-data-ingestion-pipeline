"""
Hugging Face discovery: AI/ML models via the real Hub API
(huggingface.co/api/models). No auth required for public read access;
HUGGINGFACE_TOKEN raises rate limits if set.
"""
from __future__ import annotations
from typing import Iterator

from src.config import SETTINGS
from src.discovery.base import BaseDiscoverer
from src.schema import RawRecord
from src.utils.http_client import ResilientClient

API_ROOT = "https://huggingface.co/api"

MODEL_QUERIES = [
    ("text-generation", 30),
    ("text-to-image", 20),
    ("automatic-speech-recognition", 15),
    ("image-classification", 15),
]


class HuggingFaceDiscoverer(BaseDiscoverer):
    source_name = "huggingface"

    def __init__(self):
        super().__init__()
        headers = {}
        if SETTINGS.huggingface_token:
            headers["Authorization"] = f"Bearer {SETTINGS.huggingface_token}"
        self.client = ResilientClient(self.source_name, rps=SETTINGS.huggingface_rps, default_headers=headers)

    @property
    def is_available(self) -> bool:
        return self.client.available

    def discover(self, limit: int) -> Iterator[RawRecord]:
        yielded = 0
        per_query = max(1, limit // len(MODEL_QUERIES))
        for pipeline_tag, cap in MODEL_QUERIES:
            if yielded >= limit:
                break
            n = min(per_query, cap)
            data = self.client.get(
                f"{API_ROOT}/models",
                params={"pipeline_tag": pipeline_tag, "sort": "downloads",
                        "direction": -1, "limit": n},
            )
            if not data:
                self.log.info("No data for pipeline_tag=%r (source unreachable).", pipeline_tag)
                continue
            for item in data:
                if yielded >= limit:
                    break
                yield self._to_raw(item, pipeline_tag)
                yielded += 1

    @staticmethod
    def _to_raw(item: dict, pipeline_tag: str) -> RawRecord:
        model_id = item.get("id") or item.get("modelId", "unknown")
        provider = model_id.split("/")[0] if "/" in model_id else "unknown"
        tags = item.get("tags") or []
        return RawRecord(
            entity_type="model",
            name=model_id,
            description=f"{pipeline_tag.replace('-', ' ').title()} model on Hugging Face Hub.",
            url=f"https://huggingface.co/{model_id}",
            categories=[pipeline_tag] + tags[:5],
            source_name="Hugging Face",
            source_url="https://huggingface.co",
            metadata={
                "license": next((t.split(":", 1)[1] for t in tags if t.startswith("license:")), "unspecified"),
                "modalities": [pipeline_tag],
                "provider": provider,
                "downloads": item.get("downloads", 0),
                "likes": item.get("likes", 0),
                "last_updated": item.get("lastModified"),
            },
        )
