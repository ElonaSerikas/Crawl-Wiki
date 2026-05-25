"""Tests for search strategy module."""
import pytest
from crawler.search_strategy import (
    PageRef,
    SearchStrategy,
    MediaWikiSearchStrategy,
    BaiduSearchStrategy,
)
from crawler.anti_crawl import AntiCrawlFetcher


class TestPageRef:
    """PageRef dataclass tests."""

    def test_page_ref_creation(self):
        ref = PageRef(title="Test", url="https://example.com", description="A test page")
        assert ref.title == "Test"
        assert ref.url == "https://example.com"
        assert ref.description == "A test page"

    def test_page_ref_default_description(self):
        ref = PageRef(title="Test", url="https://example.com", description="")
        assert ref.description == ""

    def test_page_ref_equality(self):
        ref1 = PageRef(title="A", url="https://example.com/a", description="First")
        ref2 = PageRef(title="A", url="https://example.com/a", description="First")
        assert ref1 == ref2

    def test_page_ref_inequality(self):
        ref1 = PageRef(title="A", url="https://example.com/a", description="First")
        ref2 = PageRef(title="B", url="https://example.com/b", description="Second")
        assert ref1 != ref2


class TestSearchStrategy:
    """SearchStrategy abstract base tests."""

    def test_search_strategy_cannot_instantiate(self):
        with pytest.raises(TypeError):
            SearchStrategy()  # type: ignore[abstract]

    def test_search_strategy_subclass_must_implement_search(self):
        # A subclass that doesn't implement search should not be instantiable
        class IncompleteStrategy(SearchStrategy):
            pass
        with pytest.raises(TypeError):
            IncompleteStrategy()  # type: ignore[abstract]


class TestMediaWikiSearchStrategy:
    """MediaWikiSearchStrategy tests."""

    def test_initialization(self):
        fetcher = AntiCrawlFetcher()
        strategy = MediaWikiSearchStrategy(fetcher, "https://en.wikipedia.org/w/api.php")
        assert strategy.fetcher is fetcher
        assert strategy.api_base_url == "https://en.wikipedia.org/w/api.php"

    def test_initialization_default_fetcher(self):
        strategy = MediaWikiSearchStrategy(
            AntiCrawlFetcher(),
            "https://zh.wikipedia.org/w/api.php",
        )
        assert strategy.api_base_url == "https://zh.wikipedia.org/w/api.php"

    def test_inherits_search_strategy(self):
        fetcher = AntiCrawlFetcher()
        strategy = MediaWikiSearchStrategy(fetcher, "https://en.wikipedia.org/w/api.php")
        assert isinstance(strategy, SearchStrategy)

    @pytest.mark.asyncio
    async def test_search_returns_list(self):
        fetcher = AntiCrawlFetcher()
        strategy = MediaWikiSearchStrategy(fetcher, "https://en.wikipedia.org/w/api.php")
        results = await strategy.search("test")
        assert isinstance(results, list)


class TestBaiduSearchStrategy:
    """BaiduSearchStrategy tests."""

    def test_initialization(self):
        fetcher = AntiCrawlFetcher()
        strategy = BaiduSearchStrategy(fetcher)
        assert strategy.fetcher is fetcher

    def test_inherits_search_strategy(self):
        fetcher = AntiCrawlFetcher()
        strategy = BaiduSearchStrategy(fetcher)
        assert isinstance(strategy, SearchStrategy)

    @pytest.mark.asyncio
    async def test_search_returns_list(self):
        fetcher = AntiCrawlFetcher()
        strategy = BaiduSearchStrategy(fetcher)
        results = await strategy.search("test")
        assert isinstance(results, list)
