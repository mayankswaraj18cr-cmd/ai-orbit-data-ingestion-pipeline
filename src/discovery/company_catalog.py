"""
Company discoverer.

Specialized company metadata (founding year, industry sector,
headquarters — spec section 4.2) is not reliably exposed by any single
free API across the whole AI-company landscape (GitHub org profiles
and HF org pages are sparse/inconsistent). This is a curated reference
catalog of well-documented, publicly known facts about major AI
ecosystem companies — the same "hand-curated taxonomy" pattern as
task_catalog.py, used here specifically because these companies also
serve as Relationship-Mapping anchors (Company -> develops -> Tool/
Model/Device/Robot). Facts below are common public knowledge (founding
year, HQ) and are labeled evidence-supported, not sourced from a live
API — documented explicitly in README "Technical Decisions".
"""
from __future__ import annotations
from typing import Iterator

from src.discovery.base import BaseDiscoverer
from src.schema import RawRecord

# name -> (description, founding_year, sector, hq, url)
COMPANIES: dict[str, tuple[str, int, str, str, str]] = {
    "OpenAI": ("AI research and deployment company behind GPT and ChatGPT.",
               2015, "AI Research", "San Francisco, USA", "https://openai.com"),
    "Anthropic": ("AI safety company building the Claude model family.",
                  2021, "AI Research", "San Francisco, USA", "https://www.anthropic.com"),
    "Google DeepMind": ("Google's AI research lab behind Gemini and AlphaFold.",
                        2010, "AI Research", "London, UK", "https://deepmind.google"),
    "Meta AI": ("Meta's AI research division, developer of the Llama model family.",
                2013, "AI Research", "Menlo Park, USA", "https://ai.meta.com"),
    "Microsoft": ("Technology company; major investor in and distributor of OpenAI models via Azure.",
                  1975, "Technology", "Redmond, USA", "https://www.microsoft.com"),
    "Mistral AI": ("French open-weight LLM company.",
                   2023, "AI Research", "Paris, France", "https://mistral.ai"),
    "Stability AI": ("Open generative AI company behind Stable Diffusion.",
                     2019, "Generative AI", "London, UK", "https://stability.ai"),
    "xAI": ("AI company founded by Elon Musk, developer of Grok.",
            2023, "AI Research", "San Francisco, USA", "https://x.ai"),
    "Hugging Face": ("Open-source AI platform and model hosting hub.",
                     2016, "AI Infrastructure", "New York, USA", "https://huggingface.co"),
    "NVIDIA": ("Semiconductor company; dominant GPU/AI-hardware provider.",
               1993, "Semiconductors", "Santa Clara, USA", "https://www.nvidia.com"),
    "Cohere": ("Enterprise-focused LLM company.",
               2019, "AI Research", "Toronto, Canada", "https://cohere.com"),
    "Perplexity": ("AI-powered answer engine / search company.",
                   2022, "AI Search", "San Francisco, USA", "https://www.perplexity.ai"),
    "ElevenLabs": ("Voice AI company specializing in speech synthesis and cloning.",
                   2022, "Voice AI", "London, UK", "https://elevenlabs.io"),
    "Runway": ("Generative video and creative-tools AI company.",
               2018, "Generative AI", "New York, USA", "https://runwayml.com"),
    "Boston Dynamics": ("Robotics company known for Spot and Atlas.",
                        1992, "Robotics", "Waltham, USA", "https://bostondynamics.com"),
    "Figure": ("Humanoid robotics company.",
               2022, "Robotics", "Sunnyvale, USA", "https://www.figure.ai"),
    "Unitree": ("Robotics company producing quadruped and humanoid robots.",
                2016, "Robotics", "Hangzhou, China", "https://www.unitree.com"),
}


class CompanyDiscoverer(BaseDiscoverer):
    source_name = "company_catalog"

    @property
    def is_available(self) -> bool:
        return True  # curated reference data — no external dependency

    def discover(self, limit: int) -> Iterator[RawRecord]:
        for name, (desc, year, sector, hq, url) in list(COMPANIES.items())[:limit]:
            yield RawRecord(
                entity_type="company",
                name=name,
                description=desc,
                url=url,
                categories=["companies"],
                source_name="AI Orbit Company Reference",
                source_url="internal://company-catalog/v1",
                metadata={
                    "founding_year": year,
                    "industry_sector": sector,
                    "headquarters": hq,
                    "data_confidence": "evidence-supported",
                },
            )
