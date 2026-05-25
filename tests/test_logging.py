"""Tests for structured logging module."""
from crawler.logging_setup import generate_crawl_id, set_crawl_id, get_crawl_id, JSONLFormatter
import json
import logging


def test_generate_crawl_id():
    cid = generate_crawl_id()
    assert cid.startswith("crawl_")
    assert len(cid) > 10


def test_crawl_id_unique():
    ids = {generate_crawl_id() for _ in range(10)}
    assert len(ids) == 10


def test_set_and_get_crawl_id():
    set_crawl_id("test_001")
    assert get_crawl_id() == "test_001"


def test_set_crawl_id_thread_local():
    """crawl_id should be thread-local, not global."""
    set_crawl_id("main_task")
    def check_empty():
        assert get_crawl_id() != "main_task"
    import threading
    t = threading.Thread(target=check_empty)
    t.start()
    t.join()


def test_jsonl_formatter_includes_crawl_id():
    set_crawl_id("crawl_001")
    formatter = JSONLFormatter()
    record = logging.LogRecord("test", logging.INFO, "", 0, "hello", (), None)
    output = formatter.format(record)
    data = json.loads(output)
    assert data["crawl_id"] == "crawl_001"
    assert data["message"] == "hello"
    assert data["level"] == "INFO"
    assert data["logger"] == "test"


def test_jsonl_formatter_no_crawl_id():
    set_crawl_id("")
    formatter = JSONLFormatter()
    record = logging.LogRecord("test", logging.WARNING, "", 0, "warn", (), None)
    output = formatter.format(record)
    data = json.loads(output)
    assert "crawl_id" not in data
    assert data["level"] == "WARNING"


def test_jsonl_formatter_extra_fields():
    formatter = JSONLFormatter()
    record = logging.LogRecord("test", logging.INFO, "", 0, "msg", (), None)
    record.source = "moegirl"
    record.url = "https://example.com"
    output = formatter.format(record)
    data = json.loads(output)
    assert data["source"] == "moegirl"
    assert data["url"] == "https://example.com"


def test_jsonl_formatter_timestamp_format():
    formatter = JSONLFormatter()
    record = logging.LogRecord("test", logging.INFO, "", 0, "msg", (), None)
    output = formatter.format(record)
    data = json.loads(output)
    assert "T" in data["time"]
    assert data["time"].endswith("Z")
