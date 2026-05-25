"""Bilibili Wiki instance configuration."""
from crawler.sources.engines.bilibili_wiki import BilibiliWikiEngine
from crawler.anti_crawl import AntiCrawlFetcher


def create_bilibili_source(fetcher: AntiCrawlFetcher = None) -> BilibiliWikiEngine:
    return BilibiliWikiEngine(fetcher=fetcher or AntiCrawlFetcher())
