"""Tests for CLI module."""
from crawler.cli import run_crawl
import pytest


@pytest.mark.asyncio
async def test_run_crawl_returns_dict():
    results = await run_crawl(
        keyword="test",
        max_pages=0,
        debug=False,
    )
    assert isinstance(results, dict)
    assert "total_crawled" in results
    assert "total_failed" in results
