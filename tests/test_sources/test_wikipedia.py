"""Tests for Wikipedia engine."""
from crawler.sources.instances.wikipedia import create_wikipedia_source
import pytest


def test_engine_created():
    source = create_wikipedia_source()
    assert source.name == "wikipedia"
    assert "wikipedia.org" in source.domain


def test_required_methods():
    source = create_wikipedia_source()
    assert hasattr(source, "search")
    assert hasattr(source, "fetch_page")
    assert hasattr(source, "parse_page")
    assert hasattr(source, "get_page_links")


@pytest.mark.asyncio
async def test_search_returns_list():
    source = create_wikipedia_source()
    results = await source.search("原神")
    assert isinstance(results, list)


def test_parse_html_with_h1():
    source = create_wikipedia_source()
    html = "<html><body><h1>原神</h1><div id=\"mw-content-text\"><p>Content</p></div></body></html>"
    result = source.parse_page(html, "https://zh.wikipedia.org/wiki/原神")
    assert result is not None
    assert result.title == "原神"


def test_parse_page_infobox():
    source = create_wikipedia_source()
    html = """<html><body>
    <h1>Genshin</h1>
    <table class="infobox"><tr><th>Developer</th><td>miHoYo</td></tr></table>
    <div class="mw-parser-output"><p>Game content.</p></div>
    </body></html>"""
    result = source.parse_page(html, "https://zh.wikipedia.org/wiki/Genshin")
    assert result is not None
    assert result.infobox.get("Developer") == "miHoYo"


def test_get_page_links():
    source = create_wikipedia_source()
    html = '<html><body><a href="/wiki/Genshin_Impact">Genshin Impact</a></body></html>'
    links = source.get_page_links(html, "https://zh.wikipedia.org/wiki/Main")
    assert isinstance(links, list)
