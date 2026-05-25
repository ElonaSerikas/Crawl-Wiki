"""Tests for orchestrator and pipeline."""
from crawler.orchestrator import Orchestrator
from crawler.pipeline import CrawlPipeline
from crawler.config import CrawlConfig
from crawler.sources.base import BaseSource, PageResult
from pathlib import Path
import pytest


class MockSource(BaseSource):
    """Mock source for testing."""
    def __init__(self):
        super().__init__("mock", "mock.example.com")

    async def search(self, keyword, lang="auto"):
        return [
            {"title": "Result1", "url": "https://mock.example.com/Page1", "description": ""},
            {"title": "Result2", "url": "https://mock.example.com/Page2", "description": ""},
        ]

    async def fetch_page(self, url):
        return f"<html><body><h1>Page</h1><p>Content for {url}</p></body></html>"

    def parse_page(self, html, url, depth=0):
        return PageResult(
            title=f"Page from {url}",
            url=url,
            source=self.name,
            source_domain=self.domain,
            depth=depth,
            text="Test content",
            summary="Test summary",
        )

    def get_page_links(self, html, url):
        return []


def test_orchestrator_initialization():
    config = CrawlConfig(keywords=["原神"], selected_sources=["moegirl"])
    orch = Orchestrator(config)
    assert orch.config.keywords == ["原神"]
    assert orch.fetcher is not None


def test_orchestrator_init_pipelines():
    config = CrawlConfig(keywords=["原神"], selected_sources=["moegirl"])
    orch = Orchestrator(config)
    orch._init_pipelines("原神")
    assert "moegirl" in orch.pipelines


def test_orchestrator_pipeline_stats():
    config = CrawlConfig.default()
    orch = Orchestrator(config)
    orch._init_pipelines("test")
    for pipe in orch.pipelines.values():
        stats = pipe.get_stats()
        assert "pages_crawled" in stats
        assert "pages_failed" in stats


@pytest.mark.asyncio
async def test_crawl_pipeline_process_url(tmp_path):
    source = MockSource()
    pipe = CrawlPipeline(source, tmp_path, "test")
    result, html = await pipe.process_url("https://mock.example.com/Test", depth=0)
    assert result is not None
    assert html is not None
    assert pipe.pages_crawled == 1


@pytest.mark.asyncio
async def test_crawl_pipeline_fetch_fails(tmp_path):
    class FailsOnFetch(MockSource):
        async def fetch_page(self, url):
            return None
    source = FailsOnFetch()
    pipe = CrawlPipeline(source, tmp_path, "test")
    result, html = await pipe.process_url("https://mock.example.com/Fail")
    assert result is None
    assert html is None
    assert pipe.pages_failed == 1


@pytest.mark.asyncio
async def test_crawl_pipeline_parse_fails(tmp_path):
    class FailsOnParse(MockSource):
        def parse_page(self, html, url, depth=0):
            return None
    source = FailsOnParse()
    pipe = CrawlPipeline(source, tmp_path, "test")
    result, html = await pipe.process_url("https://mock.example.com/Fail")
    assert result is None
    assert html is None
    assert pipe.pages_failed == 1


@pytest.mark.asyncio
async def test_orchestrator_crawl_keyword_returns_dict(tmp_path):
    config = CrawlConfig(max_pages_per_source=1, output_dir=str(tmp_path))
    orch = Orchestrator(config)
    # Override factories to use mock
    orch._init_pipelines = lambda kw: orch.pipelines.update({
        "mock": CrawlPipeline(MockSource(), tmp_path, kw)
    })
    results = await orch.crawl_keyword("test")
    assert isinstance(results, dict)
