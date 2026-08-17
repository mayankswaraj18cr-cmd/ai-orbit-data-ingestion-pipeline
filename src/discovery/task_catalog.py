"""
Task discoverer.

"Tasks" (spec: "what users can accomplish with AI") is an abstract
taxonomy, not something any external API exposes directly — there is
no "tasks API" to call. Rather than force a scraping workaround, this
is a hand-curated canonical catalog, versioned in code like any other
reference dataset. It is intentionally NOT disabled by network
failures — it's always available, since it has no external dependency.

Every other entity_type in this pipeline comes from a live API; this
is the one deliberate, documented exception (see README "Technical
Decisions").
"""
from __future__ import annotations
from typing import Iterator

from src.discovery.base import BaseDiscoverer
from src.schema import RawRecord

TASKS: list[tuple[str, str, list[str]]] = [
    ("Text Generation", "Producing coherent written content from a prompt.", ["nlp", "generation"]),
    ("Code Generation", "Writing or completing source code from natural language.", ["coding", "generation"]),
    ("Image Generation", "Creating images from text or reference prompts.", ["creative", "generation"]),
    ("Video Generation", "Producing video clips from text or image prompts.", ["creative", "generation"]),
    ("Music Generation", "Composing audio/music from prompts or references.", ["creative", "generation"]),
    ("Voice Cloning", "Synthesizing speech in a specific speaker's voice.", ["audio", "creative"]),
    ("Speech Recognition", "Transcribing spoken audio into text.", ["audio", "nlp"]),
    ("Summarization", "Condensing long text into a shorter representative form.", ["nlp"]),
    ("Translation", "Converting text between languages.", ["nlp"]),
    ("Question Answering", "Producing direct answers to natural-language questions.", ["nlp"]),
    ("Image Classification", "Assigning labels/categories to images.", ["vision"]),
    ("Object Detection", "Locating and identifying objects within images.", ["vision"]),
    ("Semantic Search", "Finding relevant content by meaning rather than keyword.", ["search", "nlp"]),
    ("Fine-Tuning", "Adapting a pretrained model to a specific dataset or task.", ["mlops"]),
    ("Agentic Automation", "Chaining tool calls autonomously to complete multi-step goals.", ["agents"]),
    ("Data Extraction", "Pulling structured fields out of unstructured documents.", ["nlp", "data"]),
    ("Code Review", "Automated analysis of code for bugs, style, or security issues.", ["coding"]),
    ("Recommendation", "Suggesting relevant items based on user behavior/context.", ["ml"]),
    ("Anomaly Detection", "Flagging outliers or unusual patterns in data streams.", ["ml", "security"]),
    ("Robotic Control", "Translating high-level goals into physical actuator commands.", ["robotics"]),
]


class TaskCatalogDiscoverer(BaseDiscoverer):
    source_name = "task_catalog"

    @property
    def is_available(self) -> bool:
        return True  # no external dependency — always on

    def discover(self, limit: int) -> Iterator[RawRecord]:
        for name, description, cats in TASKS[:limit]:
            yield RawRecord(
                entity_type="task",
                name=name,
                description=description,
                url="",
                categories=cats,
                source_name="AI Orbit Task Taxonomy",
                source_url="internal://task-catalog/v1",
                metadata={"catalog_version": "1.0"},
            )
