"""Tests for Bangumi engine."""
from crawler.sources.instances.bangumi import create_bangumi_source
import pytest


def test_engine_created():
    source = create_bangumi_source()
    assert source.name == "bangumi"
    assert "bgm.tv" in source.domain


def test_required_methods():
    source = create_bangumi_source()
    assert hasattr(source, "search")
    assert hasattr(source, "fetch_page")
    assert hasattr(source, "parse_page")
    assert hasattr(source, "get_page_links")


@pytest.mark.asyncio
async def test_search_returns_list():
    source = create_bangumi_source()
    results = await source.search("原神")
    assert isinstance(results, list)


def test_parse_html_with_h1():
    source = create_bangumi_source()
    html = "<html><body><h1>原神</h1><div class=\"wrapper\"><p>Game</p></div></body></html>"
    result = source.parse_page(html, "https://bgm.tv/subject/1")
    assert result is not None
    assert result.title == "原神"


def test_get_page_links():
    source = create_bangumi_source()
    html = '<html><body><a href="/subject/1">Title</a></body></html>'
    links = source.get_page_links(html, "https://bgm.tv/")
    assert isinstance(links, list)
