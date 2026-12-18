"""Shared logging setup: one format, to the console and to logs/sandbox.log.

Use `log = get_logger(__name__)` at the top of each module instead of print(),
so rate limits, missing tickers and empty data are always recorded with a
timestamp. Silent failures are how fake-looking results get into a backtest.
"""

from __future__ import annotations

import logging
import sys
import time
from logging.handlers import RotatingFileHandler

import config

_FORMAT = "%(asctime)s UTC | %(levelname)-7s | %(name)s | %(message)s"
_configured = False


def setup_logging(level: str = config.LOG_LEVEL) -> None:
    """Configure the root logger once. Safe to call more than once."""
    global _configured
    if _configured:
        return
    config.LOG_DIR.mkdir(parents=True, exist_ok=True)

    formatter = logging.Formatter(_FORMAT, datefmt="%Y-%m-%d %H:%M:%S")
    formatter.converter = time.gmtime  # log in UTC, matching our data

    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(formatter)
    # Rotate at 2 MB, keep 3 old files, so logs never fill the disk.
    file_handler = RotatingFileHandler(
        config.LOG_DIR / "sandbox.log", maxBytes=2_000_000, backupCount=3,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)

    root = logging.getLogger()
    root.setLevel(level)
    root.addHandler(console)
    root.addHandler(file_handler)
    # Third-party libraries are noisy at INFO; keep their warnings only.
    for noisy in ("urllib3", "yfinance", "peewee", "matplotlib"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    _configured = True


def get_logger(name: str) -> logging.Logger:
    """Return a module logger, configuring logging on first use."""
    setup_logging()
    return logging.getLogger(name)


if __name__ == "__main__":
    log = get_logger("demo")
    log.info("Logging works. File: %s", config.LOG_DIR / "sandbox.log")
    log.warning("Example warning: NVDA options chain empty (weekend?)")
