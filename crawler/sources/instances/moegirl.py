"""Moegirl百科 — curl_cffi fast path + mirror fallback + direct URL search."""
from typing import Optional
import json
import logging
from urllib.parse import urlencode
from bs4 import BeautifulSoup
from crawler.sources.base import BaseSource, PageResult
from crawler.anti_crawl import AntiCrawlFetcher

logger = logging.getLogger("crawler.moegirl")
_SKIP_EXTS = ('.css', '.js', '.png', '.jpg', '.jpeg', '.gif', '.svg', '.webp', '.ico')

MOEGIRL_MIRRORS = [
    {"domain": "zh.moegirl.tw", "api": "/api.php", "article": "/"},
    {"domain": "mzh.moegirl.tw", "api": "/api.php", "article": "/"},
    {"domain": "zh.moegirl.org.cn", "api": "/api.php", "article": "/"},
    {"domain": "mzh.moegirl.org.cn", "api": "/api.php", "article": "/"},
    {"domain": "moegirl.uk", "api": "/api.php", "article": "/"},
]


class MoegirlEngine(BaseSource):
    """Moegirl — curl_cffi fast path, mirror fallback, direct URL search."""

    def __init__(self, fetcher: AntiCrawlFetcher):
        super().__init__("moegirl", "zh.moegirl.tw")
        self.fetcher = fetcher
        self._mirror = 0

    async def search(self, keyword: str, lang: str = "auto") -> list[dict]:
        """Search via curl_cffi (fast). Fallback: construct URL directly."""
        params = {"action": "opensearch", "search": keyword, "limit": 10,
                  "namespace": 0, "format": "json"}
        url = f"https://{self.domain}/api.php?{urlencode(params)}"
        html = await self.fetcher.fetch(url)
        if html:
            try:
                data = json.loads(html)
                if len(data) > 1 and data[1]:
                    return [{"title": data[1][i],
                             "url": data[3][i] if i < len(data[3]) else "",
                             "description": ""} for i in range(len(data[1]))]
            except (json.JSONDecodeError, IndexError, KeyError):
                pass
        # Direct URL fallback
        encoded = urlencode({"": keyword})[1:]
        return [{"title": keyword, "url": f"https://{self.domain}/wiki/{encoded}", "description": ""}]

    async def fetch_page(self, url: str) -> Optional[str]:
        """Fetch with mirror fallback (curl_cffi fast path)."""
        cd = MOEGIRL_MIRRORS[self._mirror]["domain"]
        for i in range(len(MOEGIRL_MIRRORS)):
            idx = (self._mirror + i) % len(MOEGIRL_MIRRORS)
            m = MOEGIRL_MIRRORS[idx]
            mu = url.replace(cd, m["domain"]) if cd in url else url
            html = await self.fetcher.fetch(mu)
            if html:
                self._mirror = idx
                return html
        return None

    def parse_page(self, html: str, url: str, depth: int = 0) -> Optional[PageResult]:
        soup = BeautifulSoup(html, "lxml")
        title = None
        for sel in ["h1", "#firstHeading", ".firstHeading", "h2", "title"]:
            tag = soup.select_one(sel)
            if tag and tag.get_text(strip=True):
                title = tag.get_text(strip=True)
                for s in [" - 萌娘百科", " - 维基百科", " - Wikipedia"]:
                    if s in title:
                        title = title.split(s)[0].strip()
                break
        if not title:
            return None
        all_ps = soup.find_all(class_="mw-parser-output")
        content_div = soup.find(id="mw-content-text") or soup.find("body")
        if all_ps:
            richest = max(all_ps, key=lambda x: len(x.get_text(strip=True)))
            if len(richest.get_text(strip=True)) > len(content_div.get_text(strip=True)):
                content_div = richest
        if not content_div or not content_div.get_text(strip=True):
            content_div = soup.find(id="content") or soup.find(class_="mw-body") or soup.find("body")
        if not content_div:
            return None
        text = content_div.get_text(separator="\n", strip=True)
        summary = ""
        for p in content_div.find_all("p"):
            pt = p.get_text(strip=True)
            if len(pt) > 20:
                summary = pt[:300]
                break
        categories, infobox = [], {}
        for sel in ("div#mw-normal-catlinks a", ".catlinks a", "#mw-catlinks a"):
            for link in soup.select(sel):
                if ":" in str(link.get("href", "")):
                    cn = link.get_text(strip=True)
                    if cn and cn not in ("Category", "分类"):
                        categories.append(cn)
        for tbl in soup.find_all("table", class_=["infobox", "wikitable"]):
            for row in tbl.find_all("tr"):
                th, td = row.find("th"), row.find("td")
                if th and td:
                    k, v = th.get_text(strip=True), td.get_text(strip=True)
                    if k and v: infobox[k] = v
        return PageResult(title=title, url=url, source=self.name, source_domain=self.domain,
                          depth=depth, text=text, summary=summary,
                          categories=categories, infobox=infobox)

    def get_page_links(self, html: str, url: str) -> list[dict]:
        links = self.fetcher.extract_links(html, url, self.domain)
        return [l for l in links if self._is_valid(l.get("url", ""))][:30]

    @staticmethod
    def _is_valid(url: str) -> bool:
        return url.startswith("https://") and not url.endswith(_SKIP_EXTS) and ("/wiki/" in url or "/item/" in url)


def create_moegirl_source(fetcher: AntiCrawlFetcher = None) -> MoegirlEngine:
    return MoegirlEngine(fetcher=fetcher or AntiCrawlFetcher())
