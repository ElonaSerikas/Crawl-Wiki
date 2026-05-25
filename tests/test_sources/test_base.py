"""Tests for base source and PageResult."""
from crawler.sources.base import PageResult, BaseSource
import pytest


def test_page_result_defaults():
    result = PageResult(
        title="Test",
        url="https://example.com/Test",
        source="test",
        source_domain="example.com",
    )
    assert result.text_length == 0
    assert result.depth == 0
    assert result.fetched_at != ""
    assert result.normalized_title == "Test"


def test_page_result_with_text():
    result = PageResult(
        title="Test",
        url="https://example.com/Test",
        source="test",
        source_domain="example.com",
        text="Hello World",
    )
    assert result.text_length == 11


def test_normalized_title_removes_invalid_chars():
    result = PageResult(
        title="A/B:C*D?E<F>G|H",
        url="x", source="x", source_domain="x",
    )
    assert result.normalized_title == "A_B_C_D_E_F_G_H"


def test_normalized_title_strips_spaces():
    result = PageResult(
        title="  Hello World  ",
        url="x", source="x", source_domain="x",
    )
    assert result.normalized_title == "Hello World"


def test_base_source_cannot_instantiate():
    with pytest.raises(TypeError):
        BaseSource("test", "example.com")


class MinimalSource(BaseSource):
    """Minimal test implementation of BaseSource."""
    async def search(self, keyword, lang="auto"):
        return []
    async def fetch_page(self, url):
        return None
    def parse_page(self, html, url, depth=0):
        return None
    def get_page_links(self, html, url):
        return []


def test_base_source_subclass_can_instantiate():
    source = MinimalSource("test", "example.com")
    assert source.name == "test"
    assert source.domain == "example.com"


@pytest.mark.asyncio
async def test_base_source_search():
    source = MinimalSource("test", "example.com")
    results = await source.search("keyword")
    assert results == []


def test_page_result_links_default():
    result = PageResult(
        title="T", url="u", source="s", source_domain="d",
    )
    assert result.links == []
