"""End-to-end integration test."""
from crawler.config import CrawlConfig
from crawler.output import generate_human_md, generate_ai_md, generate_json, save_result
from crawler.sources.base import PageResult
from pathlib import Path
import json
import pytest


def test_project_modules_importable():
    """All core modules should import without errors."""
    from crawler import config, anti_crawl, output, pipeline
    from crawler.sources import base
    from crawler.sources.engines import mediawiki
    from crawler.sources.instances import moegirl
    assert True


def test_e2e_pipeline_imports():
    """Verify key classes are importable."""
    from crawler.config import CrawlConfig
    from crawler.anti_crawl import AntiCrawlFetcher
    from crawler.sources.base import PageResult, BaseSource
    from crawler.sources.engines.mediawiki import MediaWikiEngine
    from crawler.sources.instances.moegirl import create_moegirl_source
    from crawler.output import generate_human_md, generate_ai_md, generate_json, save_result
    from crawler.pipeline import CrawlPipeline
    from crawler.orchestrator import Orchestrator
    assert True


def test_e2e_output_all_three_formats(tmp_path):
    """Generate all 3 output formats and verify them."""
    result = PageResult(
        title="Test Page",
        url="https://example.com/Test_Page",
        source="test",
        source_domain="example.com",
        depth=1,
        text="This is the body text for testing.",
        summary="A test page summary.",
        categories=["test", "example"],
        infobox={"Key": "Value"},
    )

    # Generate all 3
    human = generate_human_md(result)
    ai = generate_ai_md(result)
    json_str = generate_json(result)

    # Verify human format
    assert human.startswith("#")
    assert "Test Page" in human
    assert "## 摘要" in human
    assert "## 正文" in human

    # Verify AI format
    assert ai.startswith("---")
    assert "schema_version:" in ai
    assert "normalized_title:" in ai

    # Verify JSON format
    data = json.loads(json_str)
    assert data["title"] == "Test Page"
    assert data["_schema_version"] == "1.0"
    assert data["quality"]["has_infobox"] is True

    # Verify save all 3
    paths = save_result(result, tmp_path, topic="e2e")
    assert paths["human_md"].exists()
    assert paths["ai_md"].exists()
    assert paths["json"].exists()


def test_e2e_normalized_title_safety():
    """Verify that titles with special chars get safe filenames."""
    result = PageResult(
        title="A/B:C*D?E<F>G|H",
        url="x", source="x", source_domain="x",
        text="test",
    )
    assert "/" not in result.normalized_title
    assert result.normalized_title == "A_B_C_D_E_F_G_H"


def test_e2e_config_serialization():
    """Verify config round-trips correctly."""
    config = CrawlConfig(
        keywords=["原神", "崩坏3"],
        max_depth=5,
        max_pages_per_source=200,
        proxy_url="http://127.0.0.1:7890",
        debug=False,
    )
    raw = config.to_json()
    restored = CrawlConfig.from_json(raw)
    assert restored.keywords == ["原神", "崩坏3"]
    assert restored.max_depth == 5
    assert restored.proxy_url == "http://127.0.0.1:7890"
    assert restored.debug is False


def test_e2e_config_unknown_fields_ignored():
    """Verify that JSON with unknown fields loads safely."""
    import json
    raw = json.dumps({
        "keywords": ["test"],
        "unknown_field": "should_be_ignored",
        "max_depth": 3,
    })
    config = CrawlConfig.from_json(raw)
    assert config.keywords == ["test"]
    assert config.max_depth == 3
