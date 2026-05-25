"""Tests for Bilibili Wiki engine."""
from crawler.sources.instances.bilibili_wiki import create_bilibili_source
import pytest


def test_engine_created():
    source = create_bilibili_source()
    assert source.name == "bilibili_wiki"
    assert "wiki.biligame.com" in source.domain


def test_required_methods():
    source = create_bilibili_source()
    assert hasattr(source, "search")
    assert hasattr(source, "fetch_page")
    assert hasattr(source, "parse_page")
    assert hasattr(source, "get_page_links")


@pytest.mark.asyncio
async def test_search_returns_list():
    source = create_bilibili_source()
    results = await source.search("原神")
    assert isinstance(results, list)


def test_parse_html_with_h1():
    source = create_bilibili_source()
    html = "<html><body><h1>角色</h1><div id=\"mw-content-text\"><p>Content</p></div></body></html>"
    result = source.parse_page(html, "https://wiki.biligame.com/角色")
    assert result is not None
    assert result.title == "角色"


def test_parse_page_infobox():
    source = create_bilibili_source()
    html = """<html><body>
    <h1>角色</h1>
    <table class="infobox"><tr><th>稀有度</th><td>5星</td></tr></table>
    <div class="mw-parser-output"><p>Content.</p></div>
    </body></html>"""
    result = source.parse_page(html, "https://wiki.biligame.com/角色")
    assert result is not None
    assert result.infobox.get("稀有度") == "5星"


def test_get_page_links():
    source = create_bilibili_source()
    html = '<html><body><a href="/wiki/Page">Page</a></body></html>'
    links = source.get_page_links(html, "https://wiki.biligame.com/Main")
    assert isinstance(links, list)
