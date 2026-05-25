# Anti-Crawl + Text Cleaning Overhaul

## Critical Fixes (问题 1+2)

### Fix 1: AsyncSession — 让 50 并发真正并行

当前 `curl_requests.get()` 是同步的，阻塞事件循环。50 个 worker 实际上是串行执行。

**方案**：用 `curl_cffi.requests.AsyncSession`，`async with session.get(url)`。

```python
# 修改前
response = curl_requests.get(url, impersonate=..., timeout=...)

# 修改后
async with AsyncSession() as session:
    response = await session.get(url, impersonate=..., timeout=...)
```

但注意：每个请求都创建新 session 的开销较大。更优方案：在 `AntiCrawlFetcher` 里维护一个 session 池或复用 session。

### Fix 2: 完整浏览器指纹

当前 headers 太简陋，缺少 `Sec-CH-UA`、`Sec-Fetch-*` 等关键 header。

### Fix 3: 代理重试穿透 + body 验证

重试时丢失 proxy，以及 200 响应可能是验证码页面。

---

## 文本清洗 A+B+C

### A — 解析器层优化（Parser-level）

每个引擎的 `parse_page` 在 `get_text()` 之前：
1. `soup.find_all(['script', 'style', 'nav', 'footer', 'aside']).decompose()`
2. 仅提取内容容器内的文本，而不是整个 body
3. 针对每个源精确选择内容容器

### B — 统计去噪（Statistical Boilerplate）

新模块 `crawler/boilerplate_detector.py`：

```python
class BoilerplateDetector:
    """统计文本行的出现频率，高频固定行自动标记为噪声。"""
    def __init__(self):
        self._line_stats: dict[str, dict] = {}  # line -> {count, sources}
    
    def train(self, pages: list[PageResult]):
        """从已爬页面学习：按源统计行频率。"""
    
    def is_boilerplate(self, line: str, source: str, min_count=3, threshold=0.6) -> bool:
        """某行在某源的页面中出现 >60% → boilerplate。"""
```

### C — Readability 算法（Content Extraction）

新模块 `crawler/content_extractor.py`：

```python
def extract_content(soup, url, source) -> str:
    """分析 DOM 树，找出主要内容节点。
    
    评分标准：
    - 文本密度高 = 内容
    - 链接密度低 = 内容  
    - 包含关键词 = 加分
    - 靠近页面中心 = 加分
    - class/id 包含 article/content/main = 加分
    - class/id 包含 sidebar/nav/footer = 减分
    """
```

实现类似 Mozilla Readability 的算法：
1. 遍历所有 p/div/article/section 节点
2. 每个节点打分：文本密度、链接密度、关键词匹配
3. 取最高分节点及其兄弟节点作为正文
4. 丢弃低分节点

---

## 执行顺序

1. **Fix 1**: AsyncSession — 最关键的性能修复
2. **Fix 2-3**: Headers + proxy + body check
3. **A**: 解析器层 decompose（改动小、见效快）
4. **C**: Readability extractor（核心算法）
5. **B**: 统计去噪（需要爬取数据训练，放最后）

## 验证
```bash
python -m pytest tests/ -q
python universal_crawler_cli.py --keywords 神椿 --sources moegirl --concurrency 30 --pages 5
```

## 文件清单
| 文件 | 改动 |
|------|------|
| crawler/anti_crawl.py | AsyncSession + headers + proxy + body check |
| crawler/sources/engines/mediawiki.py | decompose scripts/styles |
| crawler/sources/engines/baidu.py | decompose scripts/styles |
| crawler/sources/engines/pixiv.py | decompose scripts/styles |
| crawler/sources/engines/bilibili_wiki.py | decompose scripts/styles |
| crawler/text_cleaner.py | NFKC + zero-width + NBSP |
| crawler/content_extractor.py | **新建** — Readability 算法 |
| crawler/boilerplate_detector.py | **新建** — 统计去噪 |
