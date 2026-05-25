"""Bangumi instance configuration."""
from crawler.sources.engines.bangumi import BangumiEngine
from crawler.anti_crawl import AntiCrawlFetcher


def create_bangumi_source(fetcher: AntiCrawlFetcher = None) -> BangumiEngine:
    return BangumiEngine(fetcher=fetcher or AntiCrawlFetcher())
