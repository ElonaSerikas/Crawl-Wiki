"""Structured logging — JSONL format, rotation, crawl_id context."""
import logging
import json
import os
from logging.handlers import RotatingFileHandler
from datetime import datetime, timezone
from pathlib import Path
import threading


_context = threading.local()


def set_crawl_id(crawl_id: str):
    """Set crawl_id for the current thread's log context."""
    _context.crawl_id = crawl_id


def get_crawl_id() -> str:
    """Get crawl_id from current thread context."""
    return getattr(_context, "crawl_id", "")


_id_counter = 0


def generate_crawl_id() -> str:
    """Generate a unique crawl ID with microsecond precision."""
    global _id_counter
    _id_counter += 1
    now = datetime.now(timezone.utc)
    return f"crawl_{now.strftime('%Y%m%d_%H%M%S')}_{now.microsecond:06d}_{_id_counter}"


class JSONLFormatter(logging.Formatter):
    """Format log records as JSON lines."""

    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "time": datetime.fromtimestamp(record.created, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        # Add crawl_id from thread-local context
        cid = get_crawl_id()
        if cid:
            entry["crawl_id"] = cid

        # Add extra fields from record
        for key in ("source", "url", "status", "duration", "depth", "pages"):
            val = getattr(record, key, None)
            if val is not None:
                entry[key] = val

        return json.dumps(entry, ensure_ascii=False)


def setup_structured_logging(
    log_dir: str = "crawl_output/logs",
    system_log: str = "kamitsubaki_crawl.log",
    level: int = logging.DEBUG,
    max_bytes: int = 10 * 1024 * 1024,
    backup_count: int = 5,
) -> None:
    """Configure structured JSONL logging with rotation.

    Creates two log files:
      - System log:  kamitsubaki_crawl.log  (all modules, rotated)
      - Crawl log:   crawl_*.log           (per-crawl-session)
    """
    log_path = Path(log_dir)
    log_path.mkdir(parents=True, exist_ok=True)

    # Root logger: always DEBUG, let handlers filter
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)

    # Remove existing handlers to avoid duplicates
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)

    # 1. JSONL file handler (system log, rotated)
    sys_log_path = log_path / system_log
    file_handler = RotatingFileHandler(
        str(sys_log_path), maxBytes=max_bytes, backupCount=backup_count,
        encoding="utf-8",
    )
    file_handler.setLevel(level)
    file_handler.setFormatter(JSONLFormatter())
    root_logger.addHandler(file_handler)

    # 2. Console handler (human-readable, no rotation needed)
    console_handler = logging.StreamHandler()
    console_handler.setLevel(level)
    console_fmt = logging.Formatter(
        "%(asctime)s  %(levelname)-7s  %(name)s  %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    console_handler.setFormatter(console_fmt)
    root_logger.addHandler(console_handler)

    # Squash noisy third-party loggers
    for noisy in ("curl_cffi", "urllib3", "chardet"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
