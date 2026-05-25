"""HTTP fetcher with async session + Playwright fallback for JS sites."""
from typing import Optional
import asyncio
import os
import random
import re
import time
import logging
from bs4 import BeautifulSoup
from curl_cffi.requests import AsyncSession, RequestsError
from curl_cffi.requests import BrowserType

logger = logging.getLogger("crawler.anti_crawl")
_ALL_BROWSERS = [b.value for b in BrowserType]
_PREFERRED = ["chrome146", "chrome145", "chrome142", "chrome136", "chrome133a",
              "chrome131", "chrome124", "chrome123", "chrome120",
              "safari18_0", "safari17_0", "safari15_5",
              "edge101", "edge99"]
IMPERSONATE_TARGETS = [t for t in _PREFERRED if t in _ALL_BROWSERS]

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/146.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/145.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/605.1.15 Safari/17.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Edge/101.0.1210 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 13_0) AppleWebKit/605.1.15 Safari/15.5",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/605.1.15 Safari/18.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/123.0.0.0 Safari/537.36",
]

BROWSER_HEADERS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8,ja;q=0.7",
    "Accept-Encoding": "gzip, deflate, br",
    "Sec-Ch-Ua": '"Chromium";v="124", "Google Chrome";v="124"',
    "Sec-Ch-Ua-Mobile": "?0",
    "Sec-Ch-Ua-Platform": '"Windows"',
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
    "Upgrade-Insecure-Requests": "1",
    "DNT": "1",
}

_CHALLENGE_PATTERNS = ["cf-challenge", "cf_browser", "challenge-platform",
                        "turnstile", "cf-turnstile",
                        "requires javascript", "enable javascript"]
DEGRADATION_RETRY = {"conservative": 1, "balanced": 2, "aggressive": 3}
_SESSION_TIMEOUT = 300


class AntiCrawlFetcher:
    """HTTP fetcher: curl_cffi -> retry -> Playwright fallback."""

    def __init__(self, proxy_url=None, timeout=30, degradation_mode="balanced",
                 debug=False, playwright_fallback=False):
        self.proxy_url = proxy_url
        self.timeout = timeout
        self.degradation_mode = degradation_mode
        self.debug = debug
        self._proxies = {"https": proxy_url} if proxy_url else None
        self._session = None
        self._session_created = 0
        self._consecutive_403 = {}
        self._403_last_seen = {}
        self._playwright = None
        if playwright_fallback:
            from crawler.playwright_fetcher import PlaywrightFetcher
            self._playwright = PlaywrightFetcher(headless=True, proxy_url=proxy_url)

    async def _get_session(self):
        now = time.time()
        if self._session is None or (now - self._session_created) > _SESSION_TIMEOUT:
            if self._session:
                try: await self._session.close()
                except Exception: pass
            self._session = AsyncSession(timeout=self.timeout)
            self._session_created = now
        return self._session

    async def close(self):
        if self._session:
            try: await self._session.close()
            except Exception: pass
            self._session = None
        if self._playwright:
            await self._playwright.close()

    def _pick_impersonate(self):
        return random.choice(IMPERSONATE_TARGETS)

    def _pick_headers(self):
        h = dict(BROWSER_HEADERS)
        h["User-Agent"] = random.choice(USER_AGENTS)
        return h

    async def _try_curl(self, url, cookies=None, proxies=None, impersonate=""):
        session = await self._get_session()
        imp = impersonate or self._pick_impersonate()
        hdrs = self._pick_headers()
        # Inject cf_clearance cookie from Chrome (bypass Cloudflare)
        mc = dict(cookies or {})
        cf = os.environ.get("CF_CLEARANCE", "")
        if cf and "moegirl" in url:
            mc["cf_clearance"] = cf
        try:
            resp = await session.get(url, impersonate=imp, headers=hdrs,
                                     cookies=mc,
                                     proxies=proxies or self._proxies,
                                     timeout=self.timeout)
            return resp, False
        except RequestsError as e:
            if "not supported" in str(e).lower():
                imp2 = self._pick_impersonate()
                try:
                    resp = await session.get(url, impersonate=imp2, headers=hdrs,
                                             cookies=mc,
                                             proxies=proxies or self._proxies,
                                             timeout=self.timeout)
                    return resp, False
                except RequestsError: pass
            return None, True

    async def _try_playwright(self, url):
        if not self._playwright:
            return None
        try:
            return await self._playwright.fetch(url)
        except Exception as e:
            return None

    async def fetch(self, url, cookies=None):
        domain = self._extract_domain(url)
        last = self._403_last_seen.get(domain, 0)
        if time.time() - last > 300:
            self._consecutive_403[domain] = 0
        if self._consecutive_403.get(domain, 0) >= 5:
            return None

        resp, had_error = await self._try_curl(url, cookies)
        if had_error:
            self._session = None
            resp, had_error2 = await self._try_curl(url, cookies)
            if had_error2:
                return await self._try_playwright(url)
        if resp is None:
            return None

        if resp.status_code == 200:
            body = resp.text
            cf = os.environ.get("CF_CLEARANCE", "")
            if self._is_cf_challenge(body) and not cf:
                logger.info("CF blocked %s, trying Playwright", url[:60])
                pw = await self._try_playwright(url)
                if pw and not self._is_cf_challenge(pw):
                    return pw
                return body
            elif self._is_cf_challenge(body) and cf:
                return body  # cf clearance didn't help
            self._consecutive_403[domain] = 0
            return body
        elif resp.status_code in (403, 429):
            self._consecutive_403[domain] = self._consecutive_403.get(domain, 0) + 1
            self._403_last_seen[domain] = time.time()
            retry = await self._fetch_with_retry(url, cookies)
            if retry:
                return retry
            return await self._try_playwright(url)
        elif resp.status_code in (404, 410):
            return None
        return None

    async def _fetch_with_retry(self, url, cookies=None):
        mr = DEGRADATION_RETRY.get(self.degradation_mode, 2)
        domain = self._extract_domain(url)
        if self._consecutive_403.get(domain, 0) >= 5:
            return None
        for _ in range(mr):
            await asyncio.sleep(1.0 + random.random())
            resp, err = await self._try_curl(url, cookies)
            if err:
                self._session = None; continue
            if resp and resp.status_code == 200 and not self._is_cf_challenge(resp.text):
                self._consecutive_403[domain] = 0
                return resp.text
        return None

    @staticmethod
    def _is_cf_challenge(body):
        if not body:
            return False
        b = body.lower()[:50000]
        return any(p in b for p in _CHALLENGE_PATTERNS)

    @staticmethod
    def _extract_domain(url):
        m = re.search(r'https?://([^/]+)', url)
        return m.group(1) if m else url

    def extract_links(self, html, base_url, domain):
        soup = BeautifulSoup(html, "lxml")
        links = []
        for a in soup.find_all("a", href=True):
            h = a["href"]
            if h.startswith("#"):
                continue
            full = h if h.startswith("http") else f"https://{domain}{h}"
            if re.search(re.escape(domain), full):
                t = a.get_text(strip=True) or ""
                if t and len(t) > 1:
                    links.append({"title": t, "url": full})
        return links[:50]
