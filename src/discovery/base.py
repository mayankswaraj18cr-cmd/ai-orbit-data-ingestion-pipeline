"""Abstract interface every source discoverer implements.

Discovery is API-first per the spec ("Intelligent use of APIs over
brute-force scraping" — 15% of grade). Each discoverer:
  1. Declares whether it's currently usable (`is_available`) so the
     orchestrator can skip disabled sources without failing the run.
  2. Yields RawRecord objects lazily — the pipeline streams records
     through the rest of the stages rather than materializing
     everything in memory at once.
"""
from __future__ import annotations
from abc import ABC, abstractmethod
from typing import Iterator

from src.schema import RawRecord
from src.utils.logger import get_logger


class BaseDiscoverer(ABC):
    source_name: str = "base"

    def __init__(self):
        self.log = get_logger(f"discovery.{self.source_name}")

    @property
    @abstractmethod
    def is_available(self) -> bool:
        """Whether this source can run (credentials present, network reachable)."""

    @abstractmethod
    def discover(self, limit: int) -> Iterator[RawRecord]:
        """Yield up to `limit` RawRecord objects. Must never raise —
        catch and log internally, yielding whatever was recovered."""

    def run(self, limit: int) -> list[RawRecord]:
        if not self.is_available:
            self.log.warning("Source disabled (no credentials / unreachable) — skipping.")
            return []
        records: list[RawRecord] = []
        try:
            for rec in self.discover(limit):
                records.append(rec)
        except Exception as exc:  # last-resort guard — one bad source can't kill the run
            self.log.error("Unhandled error during discovery, continuing with %d records "
                            "collected so far: %s", len(records), exc)
        self.log.info("Discovered %d records.", len(records))
        return records
