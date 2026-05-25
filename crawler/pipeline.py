"""Data flow pipeline — coordinates fetch → parse → clean → save."""
from pathlib import Path
from typing import Optional
import logging
from crawler.sources.base import PageResult, BaseSource
from crawler.output import save_result
from crawler.text_cleaner import clean_text
from crawler.content_extractor import extract_content

logger = logging.getLogger("crawler.pipeline")


class CrawlPipeline:
    """Coordinate the crawl flow for a single source."""

    def __init__(self, source: BaseSource, output_dir: Path, topic: str):
        self.source = source
        self.output_dir = output_dir
        self.topic = topic
        self.pages_crawled = 0
        self.pages_failed = 0
        self.pages_filtered = 0

    async def process_url(self, url: str, depth: int = 0,
                          relevance_filter=None, keywords: list[str] = None) -> tuple:
        """Fetch, parse, clean, and save a single URL."""
        logger.debug("Processing URL: %s (depth=%d)", url, depth)

        html = await self.source.fetch_page(url)
        if not html:
            self.pages_failed += 1
            return None, None

        result = self.source.parse_page(html, url, depth)
        if not result:
            self.pages_failed += 1
            return None, None

        # Clean text: use parse_page text by default, enhance with DOM extraction
        dom_text = extract_content(html)
        if dom_text and len(dom_text) > len(result.text):
            result.text = dom_text
        result.text = clean_text(result.text)
        result.text_length = len(result.text)

        if relevance_filter and not relevance_filter.is_relevant(result, keywords or []):
            self.pages_filtered += 1
            result._saved = False
            return result, html

        try:
            save_result(result, self.output_dir, self.topic)
        except (OSError, PermissionError) as e:
            self.pages_failed += 1
            return None, None

        self.pages_crawled += 1
        result._saved = True
        logger.info("Crawled: %s (%s)", result.title, url)
        return result, html

    def get_stats(self) -> dict:
        return {
            "pages_crawled": self.pages_crawled,
            "pages_failed": self.pages_failed,
            "pages_filtered": self.pages_filtered,
        }
