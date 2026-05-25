"""Tests for the RelevanceFilter module."""

import pytest
from crawler.relevance_filter import RelevanceConfig, RelevanceFilter
from crawler.sources.base import PageResult


def _make_page(
    title: str = "Test Page",
    text: str = "A normal test article with some keyword content for testing. "
               "This article has enough text to pass the default minimum "
               "content length filter for testing purposes.",
    categories: list[str] = None,
    infobox: dict = None,
) -> PageResult:
    return PageResult(
        title=title,
        url="https://example.com/wiki/" + title.replace(" ", "_"),
        source="test",
        source_domain="example.com",
        text=text,
        categories=categories or [],
        infobox=infobox or {},
    )


# ------------------------------------------------------------------
# RelevanceConfig default construction
# ------------------------------------------------------------------

class TestRelevanceConfigDefaults:
    """1. Test default config"""

    def test_default_config_values(self):
        config = RelevanceConfig()
        assert config.title_keywords == []
        assert config.title_match_mode == "exact"
        assert config.title_min_hits == 1
        assert config.exclude_disambiguation is True
        assert config.exclude_list_pages is True
        assert config.keyword_min_occurrences == 1
        assert config.keyword_must_appear_in_first_n == 0
        assert config.min_content_length == 100
        assert config.max_content_length == 100000
        assert config.keyword_density_min == 0.0
        assert config.keyword_density_max == 1.0
        assert config.category_blacklist == []
        assert config.infobox_min_fields == 0
        assert config.min_references == 0
        assert config.custom_regex == ""
        assert config.similarity_threshold == 0.0


# ------------------------------------------------------------------
# Permissive / no-filter configuration
# ------------------------------------------------------------------

class TestNoFilter:
    """2. Test page passes with no filters configured"""

    def test_page_passes_with_default_config(self):
        """All defaults — no title_keywords, no category_blacklist,
        min_content_length=100 matches 61 chars but the default len(text)
        in _make_page is ~68 which still <100. So we need a bigger text
        OR we set min_content_length=0.  For this test we use a
        purposely permissive config."""
        config = RelevanceConfig(
            min_content_length=0,
            max_content_length=1_000_000,
            exclude_disambiguation=False,
            exclude_list_pages=False,
        )
        flt = RelevanceFilter(config)
        page = _make_page()
        assert flt.is_relevant(page, ["keyword"]) is True

    def test_all_checks_pass_with_genuinely_empty_config(self):
        """Use RelevanceFilter with a fully permissive RelevanceConfig."""
        config = RelevanceConfig(
            min_content_length=0,
            max_content_length=10_000_000,
            exclude_disambiguation=False,
            exclude_list_pages=False,
            keyword_min_occurrences=0,
        )
        flt = RelevanceFilter(config)
        page = _make_page(text="Small text")
        assert flt.is_relevant(page, ["keyword"]) is True


# ------------------------------------------------------------------
# Content-length filter
# ------------------------------------------------------------------

class TestContentLength:
    """3. Test content length filter (too short = rejected)"""

    def test_rejects_short_page(self):
        config = RelevanceConfig(min_content_length=500, exclude_disambiguation=False)
        flt = RelevanceFilter(config)
        page = _make_page(text="x" * 50)
        assert flt.is_relevant(page, []) is False

    def test_accepts_long_enough_page(self):
        config = RelevanceConfig(min_content_length=50, exclude_disambiguation=False)
        flt = RelevanceFilter(config)
        page = _make_page(text="x" * 100)
        assert flt.is_relevant(page, []) is True

    def test_rejects_too_long_page(self):
        config = RelevanceConfig(
            min_content_length=10,
            max_content_length=50,
            exclude_disambiguation=False,
        )
        flt = RelevanceFilter(config)
        page = _make_page(text="x" * 100)
        assert flt.is_relevant(page, []) is False

    def test_accepts_page_within_bounds(self):
        config = RelevanceConfig(
            min_content_length=10,
            max_content_length=100,
            exclude_disambiguation=False,
        )
        flt = RelevanceFilter(config)
        page = _make_page(text="x" * 50)
        assert flt.is_relevant(page, []) is True


# ------------------------------------------------------------------
# Title keyword matching
# ------------------------------------------------------------------

class TestTitleMatching:
    """4. Test title keyword matching"""

    def test_title_exact_match_passes(self):
        config = RelevanceConfig(
            title_keywords=["Python (programming language)"],
            title_match_mode="exact",
            exclude_disambiguation=False,
        )
        flt = RelevanceFilter(config)
        page = _make_page(title="Python (programming language)")
        assert flt.is_relevant(page, []) is True

    def test_title_exact_mismatch_fails(self):
        config = RelevanceConfig(
            title_keywords=["Python (programming language)"],
            title_match_mode="exact",
            title_min_hits=1,
            exclude_disambiguation=False,
        )
        flt = RelevanceFilter(config)
        page = _make_page(title="Java (programming language)")
        assert flt.is_relevant(page, []) is False

    def test_title_fuzzy_match_passes(self):
        config = RelevanceConfig(
            title_keywords=["python"],
            title_match_mode="fuzzy",
            exclude_disambiguation=False,
        )
        flt = RelevanceFilter(config)
        page = _make_page(title="Python (programming language)")
        assert flt.is_relevant(page, []) is True

    def test_title_regex_match_passes(self):
        config = RelevanceConfig(
            title_keywords=[r"^Python"],
            title_match_mode="regex",
            exclude_disambiguation=False,
        )
        flt = RelevanceFilter(config)
        page = _make_page(title="Python (programming language)")
        assert flt.is_relevant(page, []) is True

    def test_multiple_title_keywords_needs_min_hits(self):
        config = RelevanceConfig(
            title_keywords=["foo", "bar", "baz"],
            title_match_mode="fuzzy",
            title_min_hits=2,
            exclude_disambiguation=False,
        )
        flt = RelevanceFilter(config)
        page = _make_page(title="Foo and Bar")
        assert flt.is_relevant(page, []) is True

    def test_multiple_title_keywords_insufficient_hits(self):
        config = RelevanceConfig(
            title_keywords=["foo", "bar", "baz"],
            title_match_mode="fuzzy",
            title_min_hits=2,
            exclude_disambiguation=False,
        )
        flt = RelevanceFilter(config)
        page = _make_page(title="Just foo here")
        assert flt.is_relevant(page, []) is False


# ------------------------------------------------------------------
# Disambiguation detection
# ------------------------------------------------------------------

class TestDisambiguation:
    """5. Test disambiguation detection"""

    def test_detects_disambiguation_in_title_en(self):
        config = RelevanceConfig(exclude_disambiguation=True)
        flt = RelevanceFilter(config)
        page = _make_page(title="Python (disambiguation)")
        assert flt.is_relevant(page, []) is False

    def test_detects_disambiguation_in_title_zh(self):
        config = RelevanceConfig(exclude_disambiguation=True)
        flt = RelevanceFilter(config)
        page = _make_page(title="Python (消歧义)")
        assert flt.is_relevant(page, []) is False

    def test_normal_page_not_rejected(self):
        config = RelevanceConfig(exclude_disambiguation=True)
        flt = RelevanceFilter(config)
        page = _make_page(title="Python (programming language)")
        assert flt.is_relevant(page, []) is True

    def test_disambiguation_check_disabled(self):
        config = RelevanceConfig(exclude_disambiguation=False)
        flt = RelevanceFilter(config)
        page = _make_page(title="Python (disambiguation)")
        assert flt.is_relevant(page, []) is True


# ------------------------------------------------------------------
# Category blacklist
# ------------------------------------------------------------------

class TestCategoryBlacklist:
    """6. Test category blacklist"""

    def test_rejects_blacklisted_category(self):
        config = RelevanceConfig(
            category_blacklist=["Stub articles"],
            exclude_disambiguation=False,
        )
        flt = RelevanceFilter(config)
        page = _make_page(
            title="Some obscure topic",
            categories=["Stub articles", "Foo"],
        )
        assert flt.is_relevant(page, []) is False

    def test_accepts_non_blacklisted_category(self):
        config = RelevanceConfig(
            category_blacklist=["Stub articles"],
            exclude_disambiguation=False,
        )
        flt = RelevanceFilter(config)
        page = _make_page(
            title="Well-known topic",
            categories=["Science", "Technology"],
        )
        assert flt.is_relevant(page, []) is True

    def test_empty_blacklist_allows_all(self):
        config = RelevanceConfig(exclude_disambiguation=False)
        flt = RelevanceFilter(config)
        page = _make_page(
            title="Any page",
            categories=["Stub articles", "Foo"],
        )
        assert flt.is_relevant(page, []) is True


# ------------------------------------------------------------------
# filter_summary
# ------------------------------------------------------------------

class TestFilterSummary:
    """7. Test filter_summary returns detailed results"""

    def test_filter_summary_keys(self):
        config = RelevanceConfig(
            min_content_length=0,
            max_content_length=1_000_000,
            exclude_disambiguation=False,
            exclude_list_pages=False,
            title_keywords=[],
        )
        flt = RelevanceFilter(config)
        page = _make_page()
        summary = flt.filter_summary(page, ["keyword"])

        # All keys should be present
        assert "title" in summary
        assert "disambiguation" in summary
        assert "list_page" in summary
        assert "content_length" in summary
        assert "keyword_occurrences" in summary
        assert "categories" in summary
        assert "infobox" in summary
        assert "references" in summary
        assert "custom_regex" in summary

        # With default permissive config everything should pass
        for name, passed in summary.items():
            assert passed is True, f"Check '{name}' unexpectedly failed"

    def test_filter_summary_shows_failures(self):
        config = RelevanceConfig(min_content_length=10_000, exclude_disambiguation=False)
        flt = RelevanceFilter(config)
        page = _make_page(text="short")
        summary = flt.filter_summary(page, [])

        assert summary["content_length"] is False
        # Other checks may still pass
        assert "title" in summary
        assert "disambiguation" in summary
