#!/usr/bin/env python3
"""Multi-source wiki crawler.

Usage:
  python universal_crawler_cli.py --keywords "keyword1" "keyword2"
  python universal_crawler_cli.py --keywords 神椿 "异世界情绪" 可不 星界 --sources all --concurrency 50
  python universal_crawler_cli.py --keywords 神椿 --depth 5 --pages 2000
  python universal_crawler_cli.py --keywords 神椿 --proxy http://127.0.0.1:7890

Available sources: moegirl, baidu_baike, fandom, wikipedia, bilibili_wiki, pixiv, bangumi, all
"""
import argparse
import asyncio
from crawler.cli import run_crawl

ALL_SOURCES = ["moegirl", "baidu_baike", "fandom", "wikipedia",
               "bilibili_wiki", "pixiv", "bangumi"]


def main():
    parser = argparse.ArgumentParser(description="Multi-source wiki crawler")
    parser.add_argument("--keywords", nargs="+", required=True,
                        help="Keywords to crawl (space separated)")
    parser.add_argument("--sources", nargs="+", default=["moegirl"],
                        help="Sources to use. Use 'all' for all sources")
    parser.add_argument("--concurrency", type=int, default=50)
    parser.add_argument("--depth", type=int, default=5)
    parser.add_argument("--pages", type=int, default=2000)
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--debug", action="store_true", default=True)

    args = parser.parse_args()
    sources = ALL_SOURCES if "all" in args.sources else args.sources

    print(f"Keywords: {', '.join(args.keywords)}")
    print(f"Sources: {', '.join(sources)}")
    print(f"Concurrency: {args.concurrency}, Depth: {args.depth}, Max pages: {args.pages}")
    print(f"Log file: crawl_output/logs/kamitsubaki_crawl.log")

    asyncio.run(run_crawl(
        keywords=args.keywords,
        max_depth=args.depth,
        max_pages=args.pages,
        sources=sources,
        proxy=args.proxy,
        concurrency=args.concurrency,
        debug=args.debug,
    ))


if __name__ == "__main__":
    main()
