"""Bilibili Wiki engine — MediaWiki-based with HTML fallback."""
from typing import Optional
from urllib.parse import urlencode
from bs4 import BeautifulSoup
import json
import logging
from crawler.sources.base import BaseSource, PageResult
from crawler.anti_crawl import AntiCrawlFetcher

logger = logging.getLogger("crawler.sources.bilibili")


class BilibiliWikiEngine(BaseSource):
    """Bilibili Game Wiki engine — MediaWiki API with HTML fallback."""

    def __init__(self, name: str = "bilibili_wiki", domain: str = "wiki.biligame.com",
                 api_path: str = "/api.php", fetcher: Optional[AntiCrawlFetcher] = None):
        super().__init__(name, domain)
        self.api_path = api_path
        self.fetcher = fetcher or AntiCrawlFetcher()
        self.api_base = f"https://{domain}{api_path}"

    async def search(self, keyword: str, lang: str = "auto") -> list[dict]:
        results = await self._search_api(keyword)
        if results:
            return results
        return await self._search_fallback(keyword)

    async def _search_api(self, keyword: str) -> list[dict]:
        params = {"action": "opensearch", "search": keyword, "limit": 10, "namespace": 0, "format": "json"}
        url = f"{self.api_base}?{urlencode(params)}"
        html = await self.fetcher.fetch(url)
        if not html:
            return []
        try:
            data = json.loads(html)
            titles = data[1] if len(data) > 1 else []
            urls = data[3] if len(data) > 3 else []
            return [{"title": titles[i], "url": urls[i] if i < len(urls) else "", "description": ""}
                    for i in range(len(titles))]
        except (json.JSONDecodeError, IndexError, KeyError):
            return []

    async def _search_fallback(self, keyword: str) -> list[dict]:
        params = {"search": keyword}
        url = f"https://{self.domain}/w/index.php?{urlencode(params)}"
        html = await self.fetcher.fetch(url)
        if not html:
            return []
        soup = BeautifulSoup(html, "lxml")
        results = []
        for link in soup.select(".mw-search-result-heading a"):
            href = link.get("href", "")
            title = link.get_text(strip=True)
            if title:
                full_url = f"https://{self.domain}{href}" if href.startswith("/") else href
                results.append({"title": title, "url": full_url, "description": ""})
        return results[:10]

    async def fetch_page(self, url: str) -> Optional[str]:
        return await self.fetcher.fetch(url)

    def parse_page(self, html: str, url: str, depth: int = 0) -> Optional[PageResult]:
        soup = BeautifulSoup(html, "lxml")
        title_tag = soup.find("h1") or soup.find("h2")
        if not title_tag:
            return None
        title = title_tag.get_text(strip=True)
        content_div = soup.find(id="mw-content-text") or soup.find(class_="mw-parser-output") or soup.find("body")
        if not content_div:
            return None
        text = content_div.get_text(separator="\n", strip=True)
        summary = ""
        for p in content_div.find_all("p"):
            p_text = p.get_text(strip=True)
            if len(p_text) > 20:
                summary = p_text[:300]
                break
        categories = []
        for cat_link in soup.select("div#mw-normal-catlinks a, div.mw-hidden-catlinks a"):
            href = cat_link.get("href", "")
            if ":" in str(href) and "Category" in str(href):
                cat_name = cat_link.get_text(strip=True)
                if cat_name and cat_name not in ("Category", "分类"):
                    categories.append(cat_name)
        infobox = {}
        for table in soup.find_all("table", class_=lambda c: c and "infobox" in str(c) if c else False):
            for row in table.find_all("tr"):
                th = row.find("th")
                td = row.find("td")
                if th and td:
                    key = th.get_text(strip=True)
                    value = td.get_text(strip=True)
                    if key and value:
                        infobox[key] = value
        return PageResult(title=title, url=url, source=self.name, source_domain=self.domain,
                          depth=depth, text=text, summary=summary, categories=categories, infobox=infobox)

    def get_page_links(self, html: str, url: str) -> list[dict]:
        return self.fetcher.extract_links(html, url, self.domain)
