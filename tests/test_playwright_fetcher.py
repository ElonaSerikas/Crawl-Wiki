"""Tests for Playwright fetcher."""
import pytest


@pytest.mark.asyncio
async def test_playwright_fetcher_import():
    from crawler.playwright_fetcher import PlaywrightFetcher
    assert PlaywrightFetcher is not None


@pytest.mark.asyncio
async def test_playwright_init():
    from crawler.playwright_fetcher import PlaywrightFetcher
    pf = PlaywrightFetcher(headless=True)
    assert pf.headless is True
    assert pf.proxy_url is None
    await pf.close()


@pytest.mark.asyncio
async def test_playwright_start_stop():
    from crawler.playwright_fetcher import PlaywrightFetcher
    pf = PlaywrightFetcher(headless=True)
    try:
        await pf.start()
        assert pf._browser is not None
    finally:
        await pf.close()


@pytest.mark.asyncio
async def test_anti_crawl_playwright_fallback_disabled():
    from crawler.anti_crawl import AntiCrawlFetcher
    fetcher = AntiCrawlFetcher(playwright_fallback=False)
    assert fetcher._playwright is None


@pytest.mark.asyncio
async def test_anti_crawl_playwright_fallback_enabled():
    from crawler.anti_crawl import AntiCrawlFetcher
    fetcher = AntiCrawlFetcher(playwright_fallback=True)
    assert fetcher._playwright is not None
    await fetcher.close()


@pytest.mark.asyncio
async def test_anti_crawl_challenge_detection():
    from crawler.anti_crawl import AntiCrawlFetcher
    assert AntiCrawlFetcher._is_cf_challenge("cf-challenge") is True
    assert AntiCrawlFetcher._is_cf_challenge("Real content") is False
    assert AntiCrawlFetcher._is_cf_challenge("turnstile") is True
