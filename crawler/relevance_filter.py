"""Relevance Filter module — configurable multi-criteria page relevance scoring."""

from dataclasses import dataclass, field
from typing import Optional
import logging
import re

from crawler.sources.base import PageResult

logger = logging.getLogger("crawler.relevance_filter")


@dataclass
class RelevanceConfig:
    """Configuration for the RelevanceFilter."""

    title_keywords: list[str] = field(default_factory=list)
    title_match_mode: str = "exact"
    title_min_hits: int = 1
    exclude_disambiguation: bool = True
    exclude_list_pages: bool = True
    keyword_min_occurrences: int = 1
    keyword_must_appear_in_first_n: int = 0
    min_content_length: int = 100
    max_content_length: int = 100000
    keyword_density_min: float = 0.0
    keyword_density_max: float = 1.0
    category_blacklist: list[str] = field(default_factory=list)
    infobox_min_fields: int = 0
    min_references: int = 0
    custom_regex: str = ""
    similarity_threshold: float = 0.0


class RelevanceFilter:
    """Multi-criteria relevance filter for wiki pages.

    Each check is implemented as a separate ``_check_*`` method so that
    subclasses can easily override individual rules.
    """

    def __init__(self, config: RelevanceConfig):
        self.config = config

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def is_relevant(self, page: PageResult, keywords: list[str]) -> bool:
        """Return ``True`` only when *every* enabled filter passes."""
        summary = self.filter_summary(page, keywords)
        return all(passed for passed in summary.values())

    def filter_summary(self, page: PageResult, keywords: list[str]) -> dict[str, bool]:
        """Run every filter check and return ``{check_name: passed}``.

        Useful for debugging or detailed logging.
        """
        checks: dict[str, bool] = {}

        checks["title"] = self._check_title(page, keywords)
        checks["disambiguation"] = self._check_disambiguation(page)
        checks["list_page"] = self._check_list_page(page)
        checks["content_length"] = self._check_content_length(page)

        if keywords:
            checks["keyword_occurrences"] = self._check_keyword_occurrences(
                page, keywords
            )
            if self.config.keyword_density_min > 0.0 or self.config.keyword_density_max < 1.0:
                checks["keyword_density"] = self._check_keyword_density(page, keywords)

        checks["categories"] = self._check_categories(page)
        checks["infobox"] = self._check_infobox(page)
        checks["references"] = self._check_references(page)
        checks["custom_regex"] = self._check_custom_regex(page)

        return checks

    # ------------------------------------------------------------------
    # Individual filter checks
    # ------------------------------------------------------------------

    def _check_title(self, page: PageResult, keywords: list[str]) -> bool:
        """Check whether the page title matches configured keywords.

        Only ``self.config.title_keywords`` is used for matching; the
        *keywords* argument is accepted for interface consistency with
        other ``_check_*`` methods but does **not** affect title checks.
        """
        if not self.config.title_keywords:
            return True

        title_lower = page.title.lower()
        match_keywords = self.config.title_keywords

        hits = 0
        for kw in match_keywords:
            kw_lower = kw.lower()
            if self.config.title_match_mode == "exact":
                if kw_lower == title_lower:
                    hits += 1
            elif self.config.title_match_mode == "fuzzy":
                if kw_lower in title_lower:
                    hits += 1
            elif self.config.title_match_mode == "regex":
                try:
                    if re.search(kw_lower, title_lower):
                        hits += 1
                except re.error:
                    logger.warning("Invalid title regex: %s", kw)
                    continue

        return hits >= self.config.title_min_hits

    def _check_disambiguation(self, page: PageResult) -> bool:
        """Check whether the page is a disambiguation page."""
        if not self.config.exclude_disambiguation:
            return True

        title = page.title
        if "(消歧义)" in title or "(disambiguation)" in title:
            logger.debug("Rejected disambiguation page: %s", title)
            return False

        categories_lower = [c.lower() for c in page.categories]
        disamb_cat_keywords = ["disambiguation", "消歧义"]
        for cat in categories_lower:
            for kw in disamb_cat_keywords:
                if kw in cat:
                    logger.debug("Rejected disambiguation page via category: %s", title)
                    return False

        return True

    def _check_list_page(self, page: PageResult) -> bool:
        """Check whether the page is a list-type page."""
        if not self.config.exclude_list_pages:
            return True

        title = page.title
        list_indicators = [
            "list of", "列表", "索引", "list_of", "一览",
        ]
        title_lower = title.lower()
        for indicator in list_indicators:
            if indicator in title_lower:
                logger.debug("Rejected list page: %s", title)
                return False

        return True

    def _check_content_length(self, page: PageResult) -> bool:
        """Check whether the page content length is within configured bounds."""
        length = page.text_length

        if length < self.config.min_content_length:
            logger.debug(
                "Rejected by min_content_length: %d < %d", length, self.config.min_content_length
            )
            return False

        if length > self.config.max_content_length:
            logger.debug(
                "Rejected by max_content_length: %d > %d", length, self.config.max_content_length
            )
            return False

        return True

    def _check_keyword_occurrences(self, page: PageResult, keywords: list[str]) -> bool:
        """Check whether the page body contains enough keyword occurrences."""
        if not keywords:
            return True

        text_lower = page.text.lower()

        if self.config.keyword_must_appear_in_first_n > 0:
            first_n = page.text[: self.config.keyword_must_appear_in_first_n].lower()
        else:
            first_n = text_lower

        total_occurrences = 0
        for kw in keywords:
            kw_lower = kw.lower()
            count = first_n.count(kw_lower)
            total_occurrences += count

        return total_occurrences >= self.config.keyword_min_occurrences

    def _check_keyword_density(self, page: PageResult, keywords: list[str]) -> bool:
        """Check keyword density (occurrences / total words) is within bounds."""
        if not keywords or not page.text.strip():
            return True

        words = page.text.split()
        if not words:
            return True

        total_occurrences = 0
        text_lower = page.text.lower()
        for kw in keywords:
            kw_lower = kw.lower()
            total_occurrences += text_lower.count(kw_lower)

        density = total_occurrences / len(words)

        if density < self.config.keyword_density_min:
            return False
        if density > self.config.keyword_density_max:
            return False
        return True

    def _check_categories(self, page: PageResult) -> bool:
        """Check that none of the page's categories are in the blacklist."""
        if not self.config.category_blacklist:
            return True

        page_cats_lower = [c.lower() for c in page.categories]
        for cat in self.config.category_blacklist:
            if cat.lower() in page_cats_lower:
                logger.debug("Rejected by category blacklist: %s", cat)
                return False

        return True

    def _check_infobox(self, page: PageResult) -> bool:
        """Check that the infobox has at least ``infobox_min_fields`` fields."""
        infobox_fields = len(page.infobox)
        return infobox_fields >= self.config.infobox_min_fields

    def _check_references(self, page: PageResult) -> bool:
        """Check that the page has at least ``min_references`` references."""
        if self.config.min_references <= 0:
            return True

        ref_count = page.text.lower().count("<ref") + page.text.lower().count("references")
        return ref_count >= self.config.min_references

    def _check_custom_regex(self, page: PageResult) -> bool:
        """Check whether the page content satisfies a custom regex pattern."""
        if not self.config.custom_regex:
            return True

        try:
            return bool(re.search(self.config.custom_regex, page.text))
        except re.error:
            logger.warning("Invalid custom_regex: %s", self.config.custom_regex)
            return False


class SmartFilter:
    """Scoring-based relevance filter for BFS crawling (0-120 scale)."""
    def __init__(self, trace: bool = False):
        self.trace = trace

    def score(self, page: PageResult, keywords: list[str], depth: int) -> float:
        kw_score = self._keyword_score(page, keywords)
        decay = self._depth_decay(depth)
        quality = self._quality_bonus(page)
        total = kw_score * decay + quality
        if self.trace:
            logger.info("SmartFilter: %s kw=%d decay=%.1f quality=%d total=%.1f th=%d",
                        page.title[:30], kw_score, decay, quality, total, self._threshold(depth))
        return total

    def should_save(self, page: PageResult, keywords: list[str], depth: int) -> bool:
        return self.score(page, keywords, depth) >= self._threshold(depth)

    def _keyword_score(self, page: PageResult, keywords: list[str]) -> int:
        if not keywords:
            return 50
        score = 0
        tl = page.title.lower()
        sl = page.summary.lower()
        bl = page.text.lower()
        for kw in keywords:
            kl = kw.lower()
            if kl in tl:
                score += 40
            elif kl in sl:
                score += 20
            else:
                score += min(bl.count(kl) * 2, 30)
            for v in page.infobox.values():
                if kl in str(v).lower():
                    score += 10
                    break
        return min(score, 100)

    def _depth_decay(self, depth: int) -> float:
        return {0: 1.0, 1: 1.0, 2: 0.8, 3: 0.5, 4: 0.3}.get(depth, 0.2)

    def _quality_bonus(self, page: PageResult) -> int:
        b = 0
        if page.text_length > 500: b += 5
        if page.infobox: b += 5
        if page.categories: b += 5
        if page.summary: b += 5
        return b

    @staticmethod
    def _threshold(depth: int) -> int:
        return {0: 0, 1: 15, 2: 25, 3: 35, 4: 45}.get(depth, 50)
