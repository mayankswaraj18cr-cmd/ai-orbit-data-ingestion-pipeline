"""Structured logging setup shared across all pipeline stages."""
from __future__ import annotations
import logging
import sys
from pathlib import Path

_CONFIGURED = False


def get_logger(name: str) -> logging.Logger:
    global _CONFIGURED
    log = logging.getLogger(name)
    if not _CONFIGURED:
        root = logging.getLogger()
        root.setLevel(logging.INFO)

        fmt = logging.Formatter(
            "%(asctime)s | %(levelname)-7s | %(name)-28s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

        stream = logging.StreamHandler(sys.stdout)
        stream.setFormatter(fmt)
        root.addHandler(stream)

        try:
            log_dir = Path(__file__).resolve().parent.parent.parent / "logs"
            log_dir.mkdir(exist_ok=True)
            file_handler = logging.FileHandler(log_dir / "pipeline.log")
            file_handler.setFormatter(fmt)
            root.addHandler(file_handler)
        except OSError:
            pass  # read-only fs / sandbox — stdout logging still works

        _CONFIGURED = True
    return log
