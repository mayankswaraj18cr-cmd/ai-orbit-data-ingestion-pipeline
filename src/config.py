"""
Central configuration for the AI Orbit ingestion pipeline.

All external credentials are read from environment variables so the
pipeline never hardcodes secrets. Missing keys degrade the relevant
discovery source gracefully rather than crashing the run (see
src/utils/http_client.py + each discovery module).
"""
from __future__ import annotations
import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
LOG_DIR = ROOT_DIR / "logs"


@dataclass(frozen=True)
class Settings:
    # --- Credentials (all optional; source disables itself if absent) ---
    github_token: str | None = field(default_factory=lambda: os.getenv("GITHUB_TOKEN"))
    youtube_api_key: str | None = field(default_factory=lambda: os.getenv("YOUTUBE_API_KEY"))
    huggingface_token: str | None = field(default_factory=lambda: os.getenv("HUGGINGFACE_TOKEN"))

    # --- HTTP behavior ---
    request_timeout_s: float = 15.0
    max_retries: int = 3
    backoff_base_s: float = 1.5
    user_agent: str = "AIOrbitIngestionBot/1.0 (+https://ai-orbit.example.com/bot)"

    # --- Rate limiting (requests per second, per source) ---
    default_rps: float = 2.0
    github_rps: float = 2.0  # 5000/hr authenticated -> well under this
    huggingface_rps: float = 3.0
    youtube_rps: float = 1.0
    rss_rps: float = 2.0

    # --- Dataset targets ---
    target_records_min: int = 250
    target_records_max: int = 300

    # --- Entity resolution ---
    fuzzy_match_threshold: float = 0.88  # normalized similarity cutoff for auto-merge
    fuzzy_review_threshold: float = 0.78  # below auto-merge but flagged for review

    # --- Output ---
    entities_file: Path = DATA_DIR / "entities.json"
    relationships_file: Path = DATA_DIR / "relationships.json"
    rejects_file: Path = DATA_DIR / "rejects.json"
    run_report_file: Path = DATA_DIR / "run_report.json"


SETTINGS = Settings()

# Canonical entity types (drives classification + schema validation)
ENTITY_TYPES = [
    "tool", "task", "company", "news", "video", "robot", "device",
    "model", "repository", "mcp", "collection", "personal", "creative",
]

# Canonical relationship predicates (drives relationship_mapper + validation)
RELATIONSHIP_TYPES = [
    "develops",        # Company -> Tool | Model | Device | Robot
    "solves",          # Tool -> Task
    "integrates_with",  # MCP -> Tool
    "runs",            # Device -> Model
    "publishes",       # Company -> News
    "produces",        # Company -> Video
    "documents",       # Video -> Tool | Model | Repository
    "hosts",           # Repository -> Model
    "belongs_to",      # Tool -> Collection
]
