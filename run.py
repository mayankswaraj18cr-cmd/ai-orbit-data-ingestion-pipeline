#!/usr/bin/env python3
"""
AI Orbit Data Ingestion Pipeline — CLI entrypoint.

Usage:
    python run.py                          # default: target 300 records
    python run.py --target 250             # smaller target dataset
    python run.py --per-source-limit 50    # discover more per source before trim/dedup
    python run.py --quiet                  # suppress INFO-level stage logs

Environment variables (all optional — see .env.example):
    GITHUB_TOKEN        raises GitHub API rate limit 60/hr -> 5000/hr
    YOUTUBE_API_KEY     required for YouTube discovery (disabled without it)
    HUGGINGFACE_TOKEN   raises Hugging Face Hub API rate limit
"""
from __future__ import annotations
import argparse
import json
import logging
import sys

from src.pipeline import run_pipeline


def main() -> int:
    parser = argparse.ArgumentParser(description="AI Orbit Data Ingestion Pipeline")
    parser.add_argument("--target", type=int, default=300,
                         help="Target final dataset size (default: 300, spec range 250-300)")
    parser.add_argument("--per-source-limit", type=int, default=40,
                         help="Max records to pull per source before dedup/trim (default: 40)")
    parser.add_argument("--quiet", action="store_true", help="Suppress INFO-level logs")
    args = parser.parse_args()

    if args.quiet:
        logging.getLogger().setLevel(logging.WARNING)

    report = run_pipeline(target_records=args.target, per_source_limit=args.per_source_limit)

    print("\n" + "=" * 60)
    print("AI ORBIT INGESTION PIPELINE — RUN REPORT")
    print("=" * 60)
    print(json.dumps(report, indent=2))
    print("=" * 60)

    if not report["within_target_range"]:
        print(f"WARNING: final_entity_count={report['final_entity_count']} is outside the "
              f"250-300 target range. Try raising --per-source-limit or check source "
              f"availability above (network/credentials).", file=sys.stderr)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
