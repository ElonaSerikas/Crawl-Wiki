"""Tests for config module."""
from crawler.config import CrawlConfig
import json


def test_default_config():
    config = CrawlConfig.default()
    assert config.keywords == []
    assert config.max_depth == 5
    assert config.max_pages_per_source == 2000
    assert config.output_formats == ["md", "ai_md", "json"]


def test_config_custom_values():
    config = CrawlConfig(keywords=["原神"], max_depth=5, proxy_url="http://127.0.0.1:7890")
    assert config.keywords == ["原神"]
    assert config.max_depth == 5
    assert config.proxy_url == "http://127.0.0.1:7890"


def test_config_json_roundtrip():
    config = CrawlConfig(keywords=["原神"], max_depth=5)
    raw = config.to_json()
    restored = CrawlConfig.from_json(raw)
    assert restored.keywords == ["原神"]
    assert restored.max_depth == 5


def test_config_from_json_unknown_fields():
    """Unknown fields should be silently ignored."""
    raw = json.dumps({"keywords": ["test"], "unknown_field": "x", "max_depth": 2})
    config = CrawlConfig.from_json(raw)
    assert config.keywords == ["test"]
    assert config.max_depth == 2


def test_config_defaults_are_independent():
    config1 = CrawlConfig.default()
    config2 = CrawlConfig.default()
    config1.keywords.append("test")
    assert config2.keywords == []


def test_config_to_json_valid():
    config = CrawlConfig(keywords=["原神"])
    raw = config.to_json()
    data = json.loads(raw)
    assert data["keywords"] == ["原神"]
    assert data["debug"] is True
