"""Bangumi engine — REST API + HTML for bgm.tv."""
from typing import Optional
from urllib.parse import urlencode
from bs4 import BeautifulSoup
import json
import logging
from crawler.sources.base import BaseSource, PageResult
from crawler.anti_crawl import AntiCrawlFetcher

logger = logging.getLogger("crawler.sources.bangumi")


class BangumiEngine(BaseSource):
    """Bangumi engine — uses REST API for search, HTML for page content."""

    def __init__(self, name: str = "bangumi", domain: str = "bgm.tv",
                 fetcher: Optional[AntiCrawlFetcher] = None):
        super().__init__(name, domain)
        self.fetcher = fetcher or AntiCrawlFetcher()
        self.api_base = f"https://api.{domain}"

    async def search(self, keyword: str, lang: str = "auto") -> list[dict]:
        url = f"{self.api_base}/search/subject/{urlencode({'keyword': keyword})}"
        html = await self.fetcher.fetch(url)
        if not html:
            return []
        try:
            data = json.loads(html)
            results = data.get("results", []) if isinstance(data, dict) else []
            return [
                {
                    "title": r.get("name", r.get("title", "")),
                    "url": f"https://{self.domain}/subject/{r.get('id', '')}",
                    "description": r.get("summary", "")[:200],
                }
                for r in results
            ]
        except (json.JSONDecodeError, TypeError, AttributeError):
            return []

    async def fetch_page(self, url: str) -> Optional[str]:
        return await self.fetcher.fetch(url)

    def parse_page(self, html: str, url: str, depth: int = 0) -> Optional[PageResult]:
        soup = BeautifulSoup(html, "lxml")
        title_tag = soup.find("h1")
        if not title_tag:
            return None
        title = title_tag.get_text(strip=True)
        if not title:
            return None
        summary = ""
        meta_desc = soup.find("meta", attrs={"name": "description"})
        if meta_desc:
            summary = meta_desc.get("content", "")[:300]
        content_div = soup.find(class_="wrapper") or soup.find(id="columnSubject") or soup.find("body")
        text = content_div.get_text(separator="\n", strip=True) if content_div else ""
        categories = []
        for tag in soup.select("a.tag, .subject_tag_section a"):
            tag_text = tag.get_text(strip=True)
            if tag_text and len(tag_text) > 1:
                categories.append(tag_text)
        return PageResult(title=title, url=url, source=self.name, source_domain=self.domain,
                          depth=depth, text=text, summary=summary, categories=categories)

    def get_page_links(self, html: str, url: str) -> list[dict]:
        return self.fetcher.extract_links(html, url, self.domain)
