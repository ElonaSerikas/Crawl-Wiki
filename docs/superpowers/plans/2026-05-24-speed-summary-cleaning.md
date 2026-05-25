# 全面优化 — 性能 + 汇总分类 + 内容清洗

> **For agentic workers:** Use subagent-driven-development or executing-plans.

**Goal:** Fix critical async bug causing 50x slowdown, add combined summary files, clean page text.

**Architecture:** RateLimiter async fix → Pipeline HTML caching → TextCleaner → Combined output files.

---

## Task 1: RateLimiter — 异步化

**Files:**
- Modify: `crawler/rate_limiter.py`

`time.sleep()` 阻塞整个事件循环，是 5 小时爬 2000 页的根因。

**改动**: `acquire()` 改为 `async def`，`time.sleep(wait)` → `await asyncio.sleep(wait)`。

```python
# 修改前
def acquire(self, source: str, rate: float = 0) -> float:
    ...
    time.sleep(wait)

# 修改后
async def acquire(self, source: str, rate: float = 0) -> float:
    ...
    await asyncio.sleep(wait)
```

测试验证:
```bash
cd "d:/Coding/Crawl Wiki" && python -m pytest tests/test_bfs_integration.py::TestRateLimiter -v
```

---

## Task 2: Pipeline — 缓存 HTML

**Files:**
- Modify: `crawler/pipeline.py`

BFS 展开时重复抓取同一页面，翻倍了网络请求时间。

**改动**: `process_url` 返回 `(PageResult | None, str | None)`，第二个值是抓到的 html。

```python
async def process_url(self, url: str, depth: int = 0) -> tuple:
    html = await self.source.fetch_page(url)
    if not html:
        self.pages_failed += 1
        return None, None
    result = self.source.parse_page(html, url, depth)
    if not result:
        self.pages_failed += 1
        return None, None
    try:
        save_result(result, self.output_dir, self.topic)
    except (OSError, PermissionError) as e:
        self.pages_failed += 1
        return None, None
    self.pages_crawled += 1
    return result, html
```

---

## Task 3: Orchestrator — 性能修复 + 结果收集

**Files:**
- Modify: `crawler/orchestrator.py`

3 个修复:
1. `self.rate_limiter.acquire(sname)` → `await self.rate_limiter.acquire(sname)`
2. 用缓存的 html 做 BFS 展开，不再二次 fetch
3. 收集成功结果到 `self._all_results: list[PageResult]`
4. `crawl_keywords` 末尾调 `save_combined()`
5. SmartFilter `trace=False`

---

## Task 4: TextCleaner — 文本清洗

**Create**: `crawler/text_cleaner.py`

```python
import html
import re

def clean_text(text: str) -> str:
    text = html.unescape(text)
    text = re.sub(r'[ \t]+', ' ', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = re.sub(r'\[edit\]', '', text, flags=re.I)
    skip = ["跳到导航", "跳到搜索", "本页面最后编辑于", "Creative Commons"]
    lines = [l for l in text.split('\n') if not any(s in l for s in skip)]
    return '\n'.join(lines).strip()
```

**Create**: `tests/test_text_cleaner.py`

---

## Task 5: 汇总文件

**Modify**: `crawler/output.py` — 新增 `save_combined()`

生成:

```
crawl_output/{topic}/
  combined.md          # 总汇总，按源分组 + 目录
  combined.json        # 总汇总 JSON 数组
  combined.db          # 总汇总 SQLite 表
  moegirl/
    _combined.md
    _combined.json
    _combined.db
  pixiv/
    _combined.md
    _combined.json
    _combined.db
```

combined.md 格式: 标题 + 元数据 + 目录(按源分) + 每个页面的摘要+正文。

combined.json 格式: `{"crawl_id": "...", "total_pages": N, "pages": [{...}]}`

combined.db 表: `CREATE TABLE pages(id, title, url, source, depth, text, summary, categories, fetched_at)`

---

## Task 6: 在 Orchestrator 中调用

`crawl_keywords` 末尾:

```python
if self._all_results:
    from crawler.output import save_combined
    safe_keyword = _safe_path_segment(keywords[0])
    save_combined(self._all_results, Path(self.config.output_dir), safe_keyword)
```

## 验证

```bash
cd "d:/Coding/Crawl Wiki"
python -m pytest tests/ -q
python universal_crawler_cli.py --keywords 神椿 --sources moegirl pixiv --concurrency 50
# 检查汇总文件:
# dir crawl_output/神椿/combined.*
# dir crawl_output/神椿/moegirl/_combined.*
```

## 预期效果

| 指标 | 优化前 | 优化后 |
|------|--------|--------|
| 爬速 | 0.11 页/秒 (~5h/2000页) | 5-10 页/秒 |
| 文本质量 | 含 HTML 实体、导航文字 | 纯净 |
| 汇总 | 无 | combined.json + .md + .db (总+每源) |
