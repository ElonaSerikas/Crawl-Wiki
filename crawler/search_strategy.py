"""Search strategy module — pluggable search backends for wiki crawler."""
from dataclasses import dataclass
from typing import Optional
from abc import ABC, abstractmethod
from urllib.parse import urlencode
import json
import logging
import re

from bs4 import BeautifulSoup

from crawler.anti_crawl import AntiCrawlFetcher

logger = logging.getLogger("crawler.search_strategy")


@dataclass
class PageRef:
    """A single search result reference."""
    title: str
    url: str
    description: str


class SearchStrategy(ABC):
    """Abstract base for all search strategies."""

    @abstractmethod
    async def search(self, keyword: str, lang: str = "auto") -> list[PageRef]:
        """Search for pages matching keyword. Returns list of PageRef."""
        ...


class MediaWikiSearchStrategy(SearchStrategy):
    """Search via MediaWiki opensearch API."""

    def __init__(self, fetcher: AntiCrawlFetcher, api_base_url: str):
        self.fetcher = fetcher
        self.api_base_url = api_base_url

    async def search(self, keyword: str, lang: str = "auto") -> list[PageRef]:
        """Search via MediaWiki opensearch API."""
        params = {
            "action": "opensearch",
            "search": keyword,
            "limit": 10,
            "namespace": 0,
            "format": "json",
        }
        url = f"{self.api_base_url}?{urlencode(params)}"
        html = await self.fetcher.fetch(url)
        if not html:
            return []
        try:
            data = json.loads(html)
            titles = data[1] if len(data) > 1 else []
            descriptions = data[2] if len(data) > 2 else []
            urls = data[3] if len(data) > 3 else []
            return [
                PageRef(
                    title=titles[i],
                    url=urls[i] if i < len(urls) else "",
                    description=descriptions[i] if i < len(descriptions) else "",
                )
                for i in range(len(titles))
            ]
        except (json.JSONDecodeError, IndexError, KeyError) as exc:
            logger.warning("Failed to parse opensearch response: %s", exc)
            return []


class BaiduSearchStrategy(SearchStrategy):
    """Search Baidu Baike by keyword."""

    def __init__(self, fetcher: AntiCrawlFetcher):
        self.fetcher = fetcher

    async def search(self, keyword: str, lang: str = "auto") -> list[PageRef]:
        """Search Baidu Baike and parse HTML results."""
        params = {"wd": keyword}
        url = f"https://baike.baidu.com/s?{urlencode(params)}"
        html = await self.fetcher.fetch(url)
        if not html:
            return []

        soup = BeautifulSoup(html, "lxml")
        results: list[PageRef] = []

        # Try common result-item selectors used by Baidu Baike
        for item in soup.select(".search-result, .result-item, li"):
            link = item.find("a", href=True)
            if not link:
                continue
            href = link.get("href", "")
            if not href or href.startswith("#"):
                continue
            full_url = href if href.startswith("http") else f"https://baike.baidu.com{href}"
            title = link.get_text(strip=True)
            if not title:
                continue
            desc_tag = item.find("p") or item.find("div", class_=re.compile(r"desc|abstract|summary"))
            description = desc_tag.get_text(strip=True) if desc_tag else ""
            results.append(PageRef(title=title, url=full_url, description=description))

        return results
