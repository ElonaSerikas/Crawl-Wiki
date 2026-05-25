"""Pixiv Encyclopedia engine — custom HTML for dic.pixiv.net."""
from typing import Optional
from urllib.parse import urlencode
from bs4 import BeautifulSoup
import logging
from crawler.sources.base import BaseSource, PageResult
from crawler.anti_crawl import AntiCrawlFetcher

logger = logging.getLogger("crawler.sources.pixiv")


class PixivEngine(BaseSource):
    """Pixiv Encyclopedia engine — non-MediaWiki, Japanese wiki site."""

    def __init__(self, name: str = "pixiv", domain: str = "dic.pixiv.net",
                 fetcher: Optional[AntiCrawlFetcher] = None):
        super().__init__(name, domain)
        self.fetcher = fetcher or AntiCrawlFetcher()

    async def search(self, keyword: str, lang: str = "auto") -> list[dict]:
        params = {"q": keyword}
        url = f"https://{self.domain}/search?{urlencode(params)}"
        html = await self.fetcher.fetch(url)
        if not html:
            return []
        soup = BeautifulSoup(html, "lxml")
        results = []
        for a_tag in soup.find_all("a", href=True):
            href = a_tag["href"]
            if "/a/" not in href:
                continue
            title = a_tag.get_text(strip=True)
            if title and len(title) >= 2:
                full_url = href if href.startswith("http") else f"https://{self.domain}{href}"
                results.append({"title": title, "url": full_url, "description": ""})
        return results[:15]

    async def fetch_page(self, url: str) -> Optional[str]:
        return await self.fetcher.fetch(url)

    def parse_page(self, html: str, url: str, depth: int = 0) -> Optional[PageResult]:
        soup = BeautifulSoup(html, "lxml")
        title_tag = soup.find("h1")
        if not title_tag:
            meta_title = soup.find("meta", property="og:title") or soup.find("meta", attrs={"name": "title"})
            if meta_title:
                title = meta_title.get("content", "")
            else:
                return None
        else:
            title = title_tag.get_text(strip=True)
        if not title:
            return None
        summary = ""
        meta_desc = soup.find("meta", attrs={"name": "description"}) or soup.find("meta", property="og:description")
        if meta_desc:
            summary = meta_desc.get("content", "")[:300]
        content_div = soup.find("article") or soup.find("main") or soup.find(class_="article") or soup.find("body")
        text = content_div.get_text(separator="\n", strip=True) if content_div else ""
        categories = []
        for a_tag in soup.find_all("a", href=True):
            href = a_tag["href"]
            if "/tag/" in href or "/keyword/" in href:
                cat = a_tag.get_text(strip=True)
                if cat and len(cat) > 1:
                    categories.append(cat)
        return PageResult(title=title, url=url, source=self.name, source_domain=self.domain,
                          depth=depth, text=text, summary=summary, categories=categories)

    def get_page_links(self, html: str, url: str) -> list[dict]:
        soup = BeautifulSoup(html, "lxml")
        links = []
        for a_tag in soup.find_all("a", href=True):
            href = a_tag["href"]
            if "/a/" in href:
                title = a_tag.get_text(strip=True)
                if title and len(title) > 1:
                    full_url = href if href.startswith("http") else f"https://{self.domain}{href}"
                    links.append({"title": title, "url": full_url})
        return links[:50]
