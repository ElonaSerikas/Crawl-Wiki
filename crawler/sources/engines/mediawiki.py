"""Generic MediaWiki engine — search, fetch, parse, link extraction."""
from typing import Optional
from urllib.parse import urlencode, unquote
from bs4 import BeautifulSoup
import re
import json
from crawler.sources.base import BaseSource, PageResult
from crawler.anti_crawl import AntiCrawlFetcher


class MediaWikiEngine(BaseSource):
    """MediaWiki-based wiki engine."""

    def __init__(self, name: str, domain: str, api_path: str = "/api.php",
                 article_path: str = "/", fetcher: Optional[AntiCrawlFetcher] = None):
        super().__init__(name, domain)
        self.api_path = api_path
        self.article_path = article_path
        self.fetcher = fetcher or AntiCrawlFetcher()
        self.api_base = f"https://{domain}{api_path}"

    async def search(self, keyword: str, lang: str = "auto") -> list[dict]:
        params = {"action": "opensearch", "search": keyword, "limit": 10, "namespace": 0, "format": "json"}
        url = f"{self.api_base}?{urlencode(params)}"
        html = await self.fetcher.fetch(url)
        if not html:
            return []
        try:
            data = json.loads(html)
            titles, descs, urls = (data[1] if len(data) > 1 else [],
                                    data[2] if len(data) > 2 else [],
                                    data[3] if len(data) > 3 else [])
            return [{"title": titles[i], "url": urls[i] if i < len(urls) else "",
                     "description": descs[i] if i < len(descs) else ""} for i in range(len(titles))]
        except (json.JSONDecodeError, IndexError, KeyError):
            return []

    async def fetch_page(self, url: str) -> Optional[str]:
        return await self.fetcher.fetch(url)

    def _extract_title(self, soup: BeautifulSoup, url: str) -> Optional[str]:
        """Extract title — pick the first heading/title with actual text."""
        for sel in ["h1", "#firstHeading", ".firstHeading", "h2", "title"]:
            tag = soup.select_one(sel)
            if tag and tag.get_text(strip=True):
                title = tag.get_text(strip=True)
                for suffix in [" - 萌娘百科", " - 维基百科", " - Wikipedia", " - 百度百科"]:
                    if suffix in title:
                        title = title.split(suffix)[0].strip()
                return title
        if "/wiki/" in url or "/item/" in url:
            parts = url.split("/wiki/") if "/wiki/" in url else url.split("/item/")
            if len(parts) > 1:
                return unquote(parts[-1].split("?")[0].split("#")[0].replace("_", " "))
        return None

    def parse_page(self, html: str, url: str, depth: int = 0) -> Optional[PageResult]:
        soup = BeautifulSoup(html, "lxml")
        title = self._extract_title(soup, url)
        if not title:
            return None

        # Find content — pick the richest mw-parser-output
        all_parsers = soup.find_all(class_="mw-parser-output")
        content_div = soup.find(id="mw-content-text") or soup.find("body")
        if all_parsers:
            richest = max(all_parsers, key=lambda x: len(x.get_text(strip=True)))
            if len(richest.get_text(strip=True)) > len(content_div.get_text(strip=True)):
                content_div = richest
        if not content_div or not content_div.get_text(strip=True):
            content_div = (soup.find(id="content")
                          or soup.find(class_="mw-body")
                          or soup.find("body"))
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
        for sel in ("div#mw-normal-catlinks a", "div.mw-hidden-catlinks a",
                     ".catlinks a", "#mw-catlinks a"):
            for link in soup.select(sel):
                href = link.get("href", "")
                if ":" in str(href):
                    cat_name = link.get_text(strip=True)
                    if cat_name and cat_name not in ("Category", "分类", "Categories"):
                        categories.append(cat_name)

        infobox = {}
        for table in soup.find_all("table", class_=re.compile(r"infobox|wikitable")):
            for row in table.find_all("tr"):
                th, td = row.find("th"), row.find("td")
                if th and td:
                    k, v = th.get_text(strip=True), td.get_text(strip=True)
                    if k and v:
                        infobox[k] = v

        return PageResult(title=title, url=url, source=self.name, source_domain=self.domain,
                          depth=depth, text=text, summary=summary,
                          categories=categories, infobox=infobox)

    def get_page_links(self, html: str, url: str) -> list[dict]:
        return self.fetcher.extract_links(html, url, self.domain)
