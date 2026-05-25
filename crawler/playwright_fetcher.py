"""Playwright fetcher — persistent browser, long timeout for slow pages."""
import asyncio
import logging
import random
from typing import Optional

logger = logging.getLogger("crawler.playwright")


class PlaywrightFetcher:
    """Playwright fetcher for Cloudflare sites. Browser persists across calls."""

    def __init__(self, headless: bool = True, proxy_url: Optional[str] = None,
                 timeout: int = 120000):
        self.headless = headless
        self.proxy_url = proxy_url
        self.timeout = timeout
        self._browser = None
        self._context = None
        self._playwright = None

    async def start(self):
        if self._browser:
            return
        from playwright.async_api import async_playwright
        self._playwright = await async_playwright().start()
        proxy = {"server": self.proxy_url} if self.proxy_url else None
        self._browser = await self._playwright.chromium.launch(
            headless=self.headless,
            args=["--disable-blink-features=AutomationControlled",
                  "--no-sandbox", "--disable-dev-shm-usage"],
            proxy=proxy,
        )
        self._context = await self._browser.new_context(
            locale="zh-CN", viewport={"width": 1920, "height": 1080},
        )

    async def fetch(self, url: str) -> Optional[str]:
        try:
            await self.start()
            page = await self._context.new_page()
            try:
                await page.goto(url, timeout=self.timeout)
                await asyncio.sleep(3)
                title = await page.title()
                if any(e in title for e in ["504", "502", "503", "500", "Error", "Gateway"]):
                    logger.warning("Server error: %s", title)
                    return None
                content = await page.content()
                logger.debug("Fetched %s (%d bytes)", url[:60], len(content))
                return content
            except Exception as e:
                logger.debug("Playwright fetch issue: %s", e)
                try:
                    return await page.content()
                except Exception:
                    return None
            finally:
                await page.close()
        except Exception as e:
            logger.warning("Playwright fetch failed: %s", e)
            return None

    async def close(self):
        try:
            if self._context: await self._context.close()
        except Exception: pass
        self._context = None
        try:
            if self._browser: await self._browser.close()
        except Exception: pass
        self._browser = None
        try:
            if self._playwright: await self._playwright.stop()
        except Exception: pass
        self._playwright = None
