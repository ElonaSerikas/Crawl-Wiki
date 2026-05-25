"""Tests for Fandom Wiki engine."""
from crawler.sources.instances.fandom import create_fandom_source
from crawler.sources.base import PageResult
import pytest


def test_fandom_engine_created():
    source = create_fandom_source()
    assert source.name == "fandom"
    assert "fandom.com" in source.domain


def test_fandom_required_methods():
    source = create_fandom_source()
    assert hasattr(source, "search")
    assert hasattr(source, "fetch_page")
    assert hasattr(source, "parse_page")
    assert hasattr(source, "get_page_links")


@pytest.mark.asyncio
async def test_fandom_search_returns_list():
    source = create_fandom_source()
    results = await source.search("Minecraft")
    assert isinstance(results, list)


def test_fandom_parse_html_with_h1():
    source = create_fandom_source()
    html = "<html><body><h1>Steve</h1><div id=\"mw-content-text\"><p>Minecraft character.</p></div></body></html>"
    result = source.parse_page(html, "https://minecraft.fandom.com/wiki/Steve")
    assert result is not None
    assert result.title == "Steve"


def test_fandom_parse_page_infobox():
    source = create_fandom_source()
    html = """<html><body>
    <h1>Diamond</h1>
    <table class="infobox"><tr><th>Rarity</th><td>Common</td></tr></table>
    <div class="mw-parser-output"><p>Diamond is a mineral.</p></div>
    </body></html>"""
    result = source.parse_page(html, "https://minecraft.fandom.com/wiki/Diamond")
    assert result is not None
    assert result.infobox.get("Rarity") == "Common"


def test_fandom_get_page_links():
    source = create_fandom_source()
    html = '<html><body><a href="/wiki/Creeper">Creeper</a></body></html>'
    links = source.get_page_links(html, "https://minecraft.fandom.com/wiki/Main")
    assert isinstance(links, list)


def test_fandom_parse_page_summary():
    source = create_fandom_source()
    html = """<html><body>
    <h1>Enderman</h1>
    <div class="mw-parser-output">
        <p>Short</p>
        <p>The Enderman is a tall neutral mob found in all three dimensions.</p>
    </div>
    </body></html>"""
    result = source.parse_page(html, "https://minecraft.fandom.com/wiki/Enderman")
    assert result is not None
    assert len(result.summary) > 10
