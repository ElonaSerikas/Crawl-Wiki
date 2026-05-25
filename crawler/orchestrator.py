"""Crawl orchestrator — concurrent multi-source BFS crawling."""
import asyncio
from pathlib import Path
import logging
import re
from crawler.config import CrawlConfig
from crawler.pipeline import CrawlPipeline
from crawler.anti_crawl import AntiCrawlFetcher
from crawler.rate_limiter import RateLimiter
from crawler.bfs_queue import BFSQueue
from crawler.sources.instances.moegirl import create_moegirl_source
from crawler.sources.instances.fandom import create_fandom_source
from crawler.sources.instances.wikipedia import create_wikipedia_source
from crawler.sources.instances.bilibili_wiki import create_bilibili_source
from crawler.sources.instances.pixiv import create_pixiv_source
from crawler.sources.instances.bangumi import create_bangumi_source
from crawler.sources.engines.baidu import BaiduBaikeEngine
from crawler.relevance_filter import SmartFilter
from crawler.logging_setup import generate_crawl_id, set_crawl_id
from crawler.output import save_combined

logger = logging.getLogger("crawler.orchestrator")

SOURCE_FACTORY = {
    "moegirl": create_moegirl_source,
    "fandom": create_fandom_source,
    "wikipedia": create_wikipedia_source,
    "bilibili_wiki": create_bilibili_source,
    "pixiv": create_pixiv_source,
    "bangumi": create_bangumi_source,
    "baidu_baike": lambda fetcher: BaiduBaikeEngine(fetcher=fetcher),
}

_MAX_RESULTS_MEMORY = 500  # flush combined files every N pages to limit memory


def _safe_path_segment(segment: str) -> str:
    safe = re.sub(r'[\\/:*?"<>|]', '_', segment)
    safe = re.sub(r'\.\.', '_', safe)
    return safe.strip()


class Orchestrator:
    """Concurrent multi-source crawler with BFS and smart filtering."""

    def __init__(self, config: CrawlConfig):
        self.config = config
        self.fetcher = AntiCrawlFetcher(
            proxy_url=config.proxy_url,
            timeout=config.request_timeout,
            degradation_mode=config.degradation_mode,
            debug=config.debug,
        )
        self.rate_limiter = RateLimiter(default_rate=10.0)
        self.smart_filter = SmartFilter(trace=False)
        self.queue = BFSQueue(str(Path(config.output_dir) / "crawl_queue.db"))
        self.pipelines: dict[str, CrawlPipeline] = {}
        self._total_max = 0
        self._crawled = 0
        self._failed = 0
        self._all_results: list = []
        self._topic = ""

    def _init_pipelines(self, keyword: str):
        output_dir = Path(self.config.output_dir)
        safe_keyword = _safe_path_segment(keyword)
        self._topic = safe_keyword
        for name in self.config.selected_sources or ["moegirl"]:
            factory = SOURCE_FACTORY.get(name)
            if not factory:
                logger.warning("unknown source: %s", name)
                continue
            pipe = CrawlPipeline(factory(self.fetcher), output_dir, safe_keyword)
            self.pipelines[name] = pipe

    async def _flush_results(self):
        """Write accumulated results to disk and clear memory."""
        if self._all_results and self._topic:
            save_combined(self._all_results, Path(self.config.output_dir), self._topic)
            logger.info("Flushed %d results to combined files", len(self._all_results))
            self._all_results = []

    async def search_all(self, keyword: str):
        async def search_one(name: str, pipe: CrawlPipeline):
            try:
                results = await pipe.source.search(keyword)
                for r in (results or []):
                    url = r.get("url", "")
                    if url and not self.queue.is_visited(url):
                        self.queue.push(url, r.get("title", ""), name, 0)
                logger.info("%s: %d results", name, len(results or []))
            except Exception as e:
                logger.error("%s search failed: %s", name, e)

        tasks = [search_one(n, p) for n, p in self.pipelines.items()]
        await asyncio.gather(*tasks)
        logger.info("search complete, %d URLs pending", self.queue.pending_count())

    async def worker(self, keywords: list[str]):
        idle_rounds = 0
        while self._crawled < self._total_max and idle_rounds < 15:
            entry = self.queue.pop()
            if not entry:
                idle_rounds += 1
                await asyncio.sleep(1)
                continue
            idle_rounds = 0

            url = entry["url"]
            sname = entry.get("source", "")
            depth = entry.get("depth", 0)
            pipe = self.pipelines.get(sname)

            if not pipe or depth > self.config.max_depth:
                self.queue.mark_done(url)
                continue

            await self.rate_limiter.acquire(sname)

            result, html = await pipe.process_url(url, depth)
            if result:
                if self.smart_filter.should_save(result, keywords, depth):
                    self._crawled += 1
                    self._all_results.append(result)
                else:
                    logger.debug("smart filter skipped save (depth=%d): %s", depth, result.title[:40])

                self.queue.mark_done(url)

                if depth < self.config.max_depth and html:
                    max_links = {0: 20, 1: 15, 2: 10, 3: 5}.get(depth, 3)
                    try:
                        links = pipe.source.get_page_links(html, url)
                        for link in (links or [])[:max_links]:
                            lu = link.get("url", "")
                            if lu and not self.queue.is_visited(lu):
                                self.queue.push(lu, link.get("title", ""), sname, depth + 1)
                    except Exception:
                        pass

                # Flush to disk periodically to avoid OOM
                if len(self._all_results) >= _MAX_RESULTS_MEMORY:
                    await self._flush_results()
            else:
                self._failed += 1
                self.queue.mark_failed(url)

    async def crawl_keywords(self, keywords: list[str]) -> dict:
        crawl_id = generate_crawl_id()
        set_crawl_id(crawl_id)
        logger.info("starting crawl [%s]: %s", crawl_id, keywords)

        db_path = Path(self.config.output_dir) / f"crawl_queue_{crawl_id}.db"
        self.queue = BFSQueue(str(db_path))
        first_kw = keywords[0] if keywords else "default"
        self._init_pipelines(first_kw)
        self._crawled = 0
        self._failed = 0
        self._total_max = self.config.max_pages_per_source * max(len(self.pipelines), 1)
        self._all_results = []

        if not self.pipelines:
            logger.warning("no sources available")
            return {"crawl_id": crawl_id, "total_crawled": 0, "total_failed": 0}

        tasks = [self.search_all(kw) for kw in keywords]
        await asyncio.gather(*tasks)

        concurrency = min(self.config.max_total_concurrency, 50)
        workers = [self.worker(keywords) for _ in range(concurrency)]
        await asyncio.gather(*workers)

        # Final flush
        await self._flush_results()

        logger.info("crawl complete [%s]: %d ok, %d failed", crawl_id, self._crawled, self._failed)
        return {"crawl_id": crawl_id, "total_crawled": self._crawled,
                "total_failed": self._failed, "stats": self.queue.stats()}

    async def crawl_keyword(self, keyword: str) -> dict:
        return await self.crawl_keywords([keyword])
