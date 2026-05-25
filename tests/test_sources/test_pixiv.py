"""Tests for Pixiv Encyclopedia engine."""
from crawler.sources.instances.pixiv import create_pixiv_source
import pytest


def test_engine_created():
    source = create_pixiv_source()
    assert source.name == "pixiv"
    assert "dic.pixiv.net" in source.domain


def test_required_methods():
    source = create_pixiv_source()
    assert hasattr(source, "search")
    assert hasattr(source, "fetch_page")
    assert hasattr(source, "parse_page")
    assert hasattr(source, "get_page_links")


@pytest.mark.asyncio
async def test_search_returns_list():
    source = create_pixiv_source()
    results = await source.search("初音ミク")
    assert isinstance(results, list)


def test_parse_html_with_h1():
    source = create_pixiv_source()
    html = "<html><body><h1>初音ミク</h1><div class=\"article\"><p>Vocaloid.</p></div></body></html>"
    result = source.parse_page(html, "https://dic.pixiv.net/a/初音ミク")
    assert result is not None
    assert result.title == "初音ミク"


def test_get_page_links():
    source = create_pixiv_source()
    html = '<html><body><a href="/a/Vocaloid">Vocaloid</a></body></html>'
    links = source.get_page_links(html, "https://dic.pixiv.net/a/Top")
    assert isinstance(links, list)
