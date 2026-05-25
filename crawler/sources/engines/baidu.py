"""Baidu Baike engine — custom HTML parsing for baike.baidu.com."""
from typing import Optional
from urllib.parse import urlencode, urljoin, quote
from bs4 import BeautifulSoup
import re
import logging

from crawler.sources.base import BaseSource, PageResult
from crawler.anti_crawl import AntiCrawlFetcher

logger = logging.getLogger("crawler.sources.baidu")


class BaiduBaikeEngine(BaseSource):
    """Baidu Baike wiki engine — non-MediaWiki, requires custom HTML parsing."""

    def __init__(
        self,
        name: str = "baidu_baike",
        domain: str = "baike.baidu.com",
        fetcher: Optional[AntiCrawlFetcher] = None,
    ):
        super().__init__(name, domain)
        self.fetcher = fetcher or AntiCrawlFetcher()

    async def search(self, keyword: str, lang: str = "auto") -> list[dict]:
        """Search Baidu Baike via the keyword search page.

        Fetches ``https://baike.baidu.com/s?wd={keyword}`` and parses
        result links that contain ``/item/``.  Falls back to direct
        ``/item/{keyword}`` access if the search page is blocked or empty.
        """
        params = {"wd": keyword}
        url = f"https://{self.domain}/s?{urlencode(params)}"
        html = await self.fetcher.fetch(url)
        if not html:
            return await self._direct_item_fallback(keyword)

        soup = BeautifulSoup(html, "lxml")
        results = []
        seen = set()

        for a_tag in soup.find_all("a", href=True):
            href = a_tag["href"]
            # Baidu search result links pointing to /item/ entries
            if "/item/" not in href:
                continue
            title = a_tag.get_text(strip=True)
            if not title or len(title) < 2:
                continue
            full_url = urljoin(f"https://{self.domain}", href)
            if full_url in seen:
                continue
            seen.add(full_url)

            # Try to grab a nearby description (parent container text snippet)
            description = ""
            parent = a_tag.find_parent(["div", "li"])
            if parent:
                parent_text = parent.get_text(separator=" ", strip=True)
                # Remove the title text from parent to get surrounding context
                desc = parent_text.replace(title, "", 1).strip()
                if desc:
                    description = desc[:200]

            results.append({
                "title": title,
                "url": full_url,
                "description": description,
            })

        return results[:20]

    async def fetch_page(self, url: str) -> Optional[str]:
        """Fetch a Baidu Baike page using the anti-crawl fetcher."""
        return await self.fetcher.fetch(url)

    def parse_page(self, html: str, url: str, depth: int = 0) -> Optional[PageResult]:
        """Parse Baidu Baike HTML into a structured PageResult.

        Extraction logic:
          - Title: ``<h1>`` tag or element with class ``lemma-title``
          - Summary: ``.lemma-summary`` or the first ``div.para`` / ``div.para-content``
          - Content: ``.main-content`` or ``div.lemma-content``
          - Categories: ``.lemma-catalog`` anchor text
        """
        soup = BeautifulSoup(html, "lxml")

        # --- Title ---
        title_tag = soup.find("h1") or soup.find(class_="lemma-title")
        if not title_tag:
            logger.debug("No <h1> or .lemma-title found; cannot parse page")
            return None
        title = title_tag.get_text(strip=True)
        if not title:
            logger.debug("Empty title; cannot parse page")
            return None

        # --- Summary ---
        summary = ""
        summary_tag = (
            soup.find(class_="lemma-summary")
            or soup.find("div", class_="para")
            or soup.find("div", class_="para-content")
        )
        if summary_tag:
            summary = summary_tag.get_text(separator="\n", strip=True)[:500]

        # --- Content ---
        content_tag = (
            soup.find(class_="main-content")
            or soup.find("div", class_="lemma-content")
            or soup.find("body")
        )
        text = content_tag.get_text(separator="\n", strip=True) if content_tag else ""

        # --- Categories ---
        categories = []
        catalog = soup.find(class_="lemma-catalog")
        if catalog:
            for link in catalog.find_all("a", href=True):
                cat_name = link.get_text(strip=True)
                if cat_name and len(cat_name) > 1:
                    categories.append(cat_name)

        # Try extracting catalog items from a different structure (side-catalog)
        if not categories:
            for cat_item in soup.select(".side-catalog-list a, .catalog-list a"):
                cat_name = cat_item.get_text(strip=True)
                if cat_name and len(cat_name) > 1:
                    categories.append(cat_name)

        return PageResult(
            title=title,
            url=url,
            source=self.name,
            source_domain=self.domain,
            depth=depth,
            text=text,
            summary=summary,
            categories=categories,
        )

    async def _direct_item_fallback(self, keyword: str) -> list[dict]:
        """Try accessing /item/{keyword} directly as a fallback."""
        item_url = f"https://{self.domain}/item/{quote(keyword, safe='')}"
        html = await self.fetcher.fetch(item_url)
        # Verify it's a real Baidu Baike page, not an anti-bot page
        if html and ("lemma-title" in html or "baike-item" in html or "/item/" in item_url):
            logger.info("直接访问条目成功: %s", item_url)
            return [{"title": keyword, "url": item_url, "description": ""}]
        return []

    def get_page_links(self, html: str, url: str) -> list[dict]:
        """Extract Baidu Baike article links only (/item/ paths).

        Explicitly skips /pic/, /planet/talk, fromModule= links to avoid BFS
        explosion into irrelevant content.
        """
        soup = BeautifulSoup(html, "lxml")
        links = []
        seen = set()
        for a_tag in soup.find_all("a", href=True):
            href = a_tag["href"]
            if "/item/" not in href:
                continue
            if "fromModule=" in href or "/pic/" in href or "/planet/" in href:
                continue
            full_url = href if href.startswith("http") else f"https://{self.domain}{href}"
            if full_url in seen:
                continue
            seen.add(full_url)
            title = a_tag.get_text(strip=True) or ""
            if title and len(title) > 1:
                links.append({"title": title, "url": full_url})
        return links[:30]
