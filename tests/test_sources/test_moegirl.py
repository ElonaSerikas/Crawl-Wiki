"""Tests for Moegirl source."""
from crawler.sources.instances.moegirl import create_moegirl_source
import pytest


def test_moegirl_instance_created():
    source = create_moegirl_source()
    assert source.name == "moegirl"


def test_moegirl_required_methods():
    source = create_moegirl_source()
    assert hasattr(source, "search")
    assert hasattr(source, "fetch_page")
    assert hasattr(source, "parse_page")
    assert hasattr(source, "get_page_links")


def test_moegirl_parse_html_with_h1():
    source = create_moegirl_source()
    html = "<html><body><h1>Test</h1><div class=\"mw-parser-output\"><p>Content</p></div></body></html>"
    r = source.parse_page(html, "https://zh.moegirl.tw/Test")
    assert r is not None
    assert r.title == "Test"


def test_moegirl_parse_page_infobox():
    source = create_moegirl_source()
    html = "<html><body><h1>T</h1><table class=\"infobox\"><tr><th>K</th><td>V</td></tr></table><div class=\"mw-parser-output\"><p>Content</p></div></body></html>"
    r = source.parse_page(html, "https://zh.moegirl.tw/T")
    assert r is not None
    assert r.infobox.get("K") == "V"


def test_moegirl_get_page_links():
    source = create_moegirl_source()
    html = '<html><body><a href="/wiki/Page1">Page1</a></body></html>'
    links = source.get_page_links(html, "https://zh.moegirl.tw/Main")
    assert isinstance(links, list)
