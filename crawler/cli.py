"""CLI interface for crawling with structured logging."""
import asyncio
import logging
from crawler.config import CrawlConfig
from crawler.orchestrator import Orchestrator
from crawler.logging_setup import setup_structured_logging


async def run_crawl(keyword: str = "", keywords: list[str] = None,
                    max_depth: int = 5, max_pages: int = 2000,
                    output_dir: str = "crawl_output",
                    sources: list[str] = None, proxy: str = None,
                    concurrency: int = 10, debug: bool = True) -> dict:
    """Run a crawl for one or more keywords."""
    level = logging.DEBUG if debug else logging.INFO
    setup_structured_logging(level=level)
    logger = logging.getLogger("crawler.cli")

    kw_list = keywords or ([keyword] if keyword else [])
    if not kw_list:
        logger.error("no keywords specified")
        return {}

    config = CrawlConfig(
        keywords=kw_list,
        max_depth=max_depth,
        max_pages_per_source=max_pages,
        max_total_concurrency=concurrency,
        output_dir=output_dir,
        selected_sources=sources or ["moegirl"],
        proxy_url=proxy,
        debug=debug,
    )
    logger.info("Keywords: %s", kw_list)
    logger.info("Sources: %s", config.selected_sources)
    logger.info("Max pages: %d, Max depth: %d, Concurrency: %d",
                config.max_pages_per_source, config.max_depth, config.max_total_concurrency)

    orch = Orchestrator(config)
    try:
        results = await orch.crawl_keywords(kw_list)
        logger.info("Crawl complete. %d pages, %d failed",
                    results.get("total_crawled", 0), results.get("total_failed", 0))
        return results
    finally:
        await orch.fetcher.close()
