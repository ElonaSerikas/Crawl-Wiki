"""Pixiv Encyclopedia instance configuration."""
from crawler.sources.engines.pixiv import PixivEngine
from crawler.anti_crawl import AntiCrawlFetcher


def create_pixiv_source(fetcher: AntiCrawlFetcher = None) -> PixivEngine:
    return PixivEngine(fetcher=fetcher or AntiCrawlFetcher())
