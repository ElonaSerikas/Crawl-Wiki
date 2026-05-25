# 通用百科爬虫 — 完整需求文档

> 整理自整个对话中用户提出的所有需求  
> 项目路径: `D:\Coding\Crawl Wiki`

---

## 一、核心功能

### 1.1 爬取对象
- 输入任意关键词，在多个百科源上并发广度优先爬取
- BFS 默认深度 5 层（depth 可自定义）
- 每源最大页数可配置
- 支持多关键词同时爬取

### 1.2 百科源覆盖（两层分类）

源分为**引擎层**（决定抓取方式）和**实例层**（决定具体域名和配置）。

**引擎层（5 类抓取引擎）：**

| 引擎 | 说明 | 实例站点 |
|------|------|---------|
| `MediaWikiEngine` | 通用 MediaWiki API + HTML 后备 | 萌娘百科（5 镜像）、中文维基百科、Fandom、灰机 wiki、THBWiki、PRTS、Mooncell、wiki.gg、Miraheze |
| `BilibiliWikiEngine` | Bilibili Game Wiki（wiki.biligame.com） | 鸣潮/原神/星铁/绝区零/崩3/碧蓝/蔚蓝/战双等 20+ 游戏 |
| `BaiduBaikeEngine` | 百度百科独立实现 | 百度百科（P0） |
| `CustomAPIEngine` | 非 MediaWiki 的独立站点 API | Pixiv 百科、Bangumi |
| `SogouBaikeEngine` | 搜狗百科 | 搜狗百科（P3，ACGN 内容少） |

**实例层配置（engine_config.json）：**
- 每个实例配置：域名、API 路径、镜像列表、登录方式、代理策略、速率限制
- 添加新站点只需编辑 JSON，不动代码
- game_wiki_registry.json 维护 60+ 游戏/动漫 → wiki 映射

### 1.3 爬取方式
- 默认通过 curl_cffi TLS 伪装（moegirl.tw 无 Cloudflare）
- 遇到 Cloudflare 挑战自动切换镜像域名
- 镜像全失败后降级到 Playwright 浏览器模拟
- 代理不通自动切回直连

### 1.4 搜索策略

每个百科源的搜索方式不同，需要统一的 SearchStrategy 接口：

```
SearchStrategy（抽象基类）
  ├── MediaWikiSearchStrategy  → 萌娘/维基/Fandom/灰机/THBWiki（action=opensearch API）
  ├── BaiduSearchStrategy      → 百度百科（HTML 解析搜索结果页）
  ├── PixivSearchStrategy      → Pixiv 百科（站内搜索 HTML 解析）
  ├── BangumiSearchStrategy    → Bangumi（REST API /api/v0/search/subjects）
  └── SogouSearchStrategy      → 搜狗百科（站内搜索）
```

所有策略输出统一的 `List[PageRef(title, url, description)]` 进入 BFS 队列（depth=0）。

### 1.5 BFS 队列管理

| 要素 | 设计 |
|------|------|
| 队列结构 | 优先级队列（深度越小优先级越高）|
| visited set | Bloom Filter（内存友好）+ SQLite 磁盘后备 |
| 队列持久化 | SQLite 表，进程崩溃后恢复 |
| max_pages 语义 | 按源总计，达到后停止该源的 BFS 扩展，已入队 URL 继续抓取完 |
| 链接发现 | 每个引擎必须实现 `get_page_links()`，MediaWiki 用 API 优先、HTML 后备 |

### 1.6 Pipeline 数据流

```
用户输入关键词 → SearchStrategy → List[URL] → BFS 队列 → Fetcher(anti_crawl) → Parser(parse) → PageResult → Filter(relevance) → Output(JSON/MD)
```

每个阶段定义明确的输入/输出类型。

### 1.7 源故障隔离

每个源独立维护状态和降级层级。单源失败不影响其他源。

---

## 二、反反爬机制（15 层渐进式降级）

| 层 | 技术 | 触发条件 | 动作 |
|----|------|---------|------|
| 1 | TLS/JA4 指纹伪装 | 默认 | curl_cffi impersonate 随机轮换 |
| 2 | HTTP/2 指纹同步 | 默认 | SETTINGS/PRIORITY 匹配 |
| 3 | UA + Header 一致性 | 默认 | Accept/Sec-Ch-Ua 匹配验证 |
| 4 | Cookie 注入 | 有已保存 Cookie | 自动加载对应源 Cookie |
| 5 | 请求模式随机化 | 默认 | Gamma 分布延迟 + 突发模式 |
| 6 | 代理切换 | HTTP 403/429 | 切换代理 IP |
| 7 | TLS 目标轮换 | 代理切换后仍 403 | 换 impersonate 目标 |
| 8 | 域名/镜像切换 | 同源多域名 | moegirl.tw → uk → org.cn |
| 9 | Cookie 刷新 | Cookie 过期 | 提示用户重新登录 |
| 10 | 代理二次切换 | 域名切换失败 | 换新代理 IP |
| 11 | Playwright headless | 纯 HTTP 全部失败 | 启动隐身无头浏览器 |
| 12 | Playwright headed | headless 被检测 | 启动可见浏览器 |
| 13 | Playwright + 代理 | headed 仍失败 | 浏览器 + 代理 |
| 14 | 验证码服务 | 遇到验证码 | 2Captcha/CapSolver（最后手段） |
| 15 | 跳过 + 记录 | 全部失败 | 记录到 failed.json |

**重要变更：降级策略按源独立执行。** 每个源有独立的状态机，中文维基需要代理时不影响百度百科的直接连接。

### 2.1 降级策略模式

| 模式 | 行为 |
|------|------|
| 保守 | 仅使用 curl_cffi TLS 伪装，无 Playwright |
| 平衡 | 403/429 后使用代理，HTTP 全失败后使用 Playwright headless |
| 激进 | 所有源默认使用 Playwright，curl_cffi 仅作为后备 |

---

## 二-A、日志系统架构

### 2-A.1 日志文件分层

| 文件 | 用途 | 格式 | 轮换策略 |
|------|------|------|---------|
| `kamitsubaki_crawl.log` | 系统日志：进程启动/停止、爬取开始/结束、错误 | JSONL | 按 100MB 轮换，保留 5 个归档 |
| `crawl_output/logs/crawl_*.log` | 任务日志：每爬取任务独立会话 | JSONL | 随爬取任务自动清理，保留 30 天 |

### 2-A.2 结构化日志格式

每条日志为 JSON 一行（JSONL），包含：
- `time`: ISO 8601 UTC
- `level`: DEBUG / INFO / WARNING / ERROR
- `logger`: 模块名（crawler.orchestrator / crawler.sources.baidu 等）
- `message`: 人类可读消息
- `crawl_id`: 爬取任务唯一 ID
- `source` / `url` / `duration` 等上下文

### 2-A.3 日志级别使用策略

| 级别 | 使用场景 |
|------|---------|
| DEBUG | 请求/响应详情、TLS 指纹、降级决策过程、URL 入队/出队 |
| INFO | 爬取开始/结束、每页完成、搜索完成、登录成功/失败 |
| WARNING | 降级发生、代理切换、镜像切换、重试、过滤率异常高 |
| ERROR | 源不可达、所有镜像失败、解析崩溃、Cookie 过期 |

### 2-A.4 日志查看器实现

- 日志写入使用 Python logging.handlers.RotatingFileHandler
- 同时缓存最近 1000 条到内存队列，日志查看器从内存读取（零轮询）
- SSE 实时广播新日志行（每页抓取完成时推送）
- 日志查看器支持按等级/源/crawl_id/时间范围/全文搜索

---

## 二-B、Cookie 管理架构

### 2-B.1 CookieManager 中心模块

统一管理所有 Cookie 操作：

```
CookieManager
  ├── load(source, domain)        → 加载 Cookie
  ├── save(source, domain, cookies) → 保存 Cookie（加密）
  ├── inject(session, source)     → 注入到 curl_cffi 会话
  ├── inject_playwright(context)  → 注入到 Playwright 上下文
  ├── validate(source)            → 验证 Cookie 是否过期
  ├── refresh(source)             → 过期自动刷新
  └── list_all()                  → 所有源的登录状态
```

### 2-B.2 Cookie 存储

- 位置：`cookiy/{source}.{domain}.enc`（加密存储）
- 加密：Fernet 对称加密，密钥从环境变量 `COOKIE_ENCRYPT_KEY` 读取
- 格式：

```json
{
  "source": "moegirl",
  "domain": "zh.moegirl.tw",
  "mirror_domains": ["mzh.moegirl.tw", "zh.moegirl.org.cn"],
  "cookies": [{"name": "session", "value": "encrypted", "domain": ".moegirl.tw", "expires": 1734567890}],
  "extracted_at": "2026-05-23T10:00:00Z",
  "expires_at": "2026-05-30T10:00:00Z",
  "valid": true,
  "fail_count": 0
}
```

### 2-B.3 Cookie 生命周期

```
获取（手动登录/自动提取）→ 验证（检查 expires_at）→ 使用（爬取时注入）
  → 刷新（过期前 7 天自动刷新）→ 废弃（永久失效后标记）
```

- 登录成功后自动提取全量 Cookie
- 每 30 秒自动保存中间 Cookie
- 每 6 小时检查所有 Cookie 过期状态
- 过期前 7 天预警，过期前 1 天自动尝试刷新
- 多镜像域名：每个镜像独立保存，切换时自动路由

### 2-B.4 浏览器登录流程（改进版）

1. 用户点击「引导登录」
2. Playwright 启动 Chromium，**窗口自动前台显示**（Win32 API + `page.bring_to_front()`）
3. 窗口**自由可调大小**（`no_viewport=True`，不锁定视口）
4. 用户手动完成登录
5. 每 2 秒检测登录状态，每 30 秒自动保存 Cookie
6. 检测到登录成功 → 加密保存所有 Cookie
7. 10 分钟超时 → 也保存当前所有 Cookie
8. 关闭浏览器后，Web UI 自动刷新登录状态

## 三、交互与 UI

### 3.0 设计系统

| 要素 | 黑夜模式 | 白天模式 |
|------|---------|---------|
| 背景 | #0a0a1a 纯黑 | #f5f5f8 柔白 |
| 文字 | #e0e0e0 亮白 | #1a1a2e 深灰 |
| 主色 | #1E40AF 深蓝 | #1E40AF 深蓝 |
| 强调色 | #D97706 琥珀 | #D97706 琥珀 |
| 字体 | Fira Sans（界面）+ Fira Code（代码/数据） |
| 图标 | Lucide SVG（不用 emoji 作为导航图标） |
| 切换 | 侧边栏底部 🌙/☀️ 切换，默认跟随系统 prefers-color-scheme |

### 3.1 交互方式
- **Web UI 为主**（Flask + SSE），CLI 为备选
- Web UI 启动时显示实际端口号
- 侧边栏导航布局：爬取配置 / 爬取进度 / 登录管理 / 日志查看 / 系统设置
- **生产部署**：使用 gunicorn + gevent 或 waitress，不支持 Flask 开发服务器用于生产

### 3.2 配置页面选项（所有参数在 Web UI 上可调）

**关键词配置：**
- 爬取关键词（多个用逗号分隔）
- 排除词
- 语言：自动/中文/日文/英文

**百科源选择（两层结构，按引擎分组）：**
- 引擎层：MediaWiki 系列 / Bilibili Wiki 系列 / 独立源
- 实例层：每个引擎下勾选具体站点
- 预设：全选 / 全不选 / 仅核心

**BFS 参数：**
- 最大深度、最大页数/源、每源并发数、总并发上限
- 请求延迟（秒）、延迟随机范围、重试次数

**相关性过滤（22+ 项参数，全部用户可自定义）：**
- 基础：标题关键词匹配（exact/fuzzy/regex）、标题命中数、排除消歧义、排除列表页
- 内容：关键词最少出现次数、前 N 字内必须出现、最小/最大内容长度、关键词密度下限/上限
- 高级：分类黑名单、信息框最少字段、最少引用数、信噪比、自定义正则、去重标题/内容相似度阈值

**网络设置：**
- 直连 / 代理
- 代理 URL（HTTP/SOCKS5）
- 仅代理墙外源
- 超时时间

**登录管理：**
- 每个需要登录的源独立引导登录按钮
- 登录状态显示（已登录/N 个 Cookie / 未登录）
- 自动提取 Cookie 后保存到项目目录
- 登录状态每 30 秒自动刷新
- 登录完成后延迟 500ms 刷新面板
- Cookie 保存在项目 cookiy 目录，全量保存

**输出设置：**
- 输出目录
- 文件名模板（10 个参数：`{topic}/{source}/{normalized_title}/{pageid}/{depth}/{date}/{time}/{lang}/{category}/{ext}`）
- 输出格式（三种并发产出）：
  - **Human Markdown**（`{title}.md`）→ 人类阅读：Emoji 标题 + 元数据栏 + 信息框表格 + 分段正文
  - **AI Markdown**（`{title}.ai.md`）→ AI 友好：YAML frontmatter 结构化元数据 + 干净正文，LLM 可直接解析
  - **JSON**（`{title}.json`）→ 程序消费：完整 Schema + quality 评分字段 + 时间戳 UTC ISO 8601

**反反爬策略：**
- 降级策略：激进 / 平衡 / 保守
- Playwright 模式：headless / headed
- TLS 轮换、UA 轮换
- 2Captcha API Key（可选，带引导）
- Debug 模式（默认启用）

### 3.3 登录流程
1. 用户点击「引导登录」按钮
2. Playwright 启动 Chromium（`headless=False`，`no_viewport=True` 窗口可调，`--start-maximized` 最大化）
3. **浏览器自动前台显示**：Win32 API `SwitchToThisWindow` + `page.bring_to_front()`
4. 浏览器导航到对应源的登录页面
5. 用户手动完成登录（扫码 / 手机号 / 邮箱 / 第三方）
6. 系统每 2 秒轮询检测登录状态（selector 检测或 cookie 检测）
7. 每 30 秒自动保存一次当前所有 Cookie（避免用户跳转到其他页面后丢失）
8. 检测到登录成功 → 加密保存所有 Cookie → 提示「登录完成，可以关闭浏览器窗口」
9. 10 分钟超时 → 也保存当前所有 Cookie（不管是否检测到登录）
10. 关闭浏览器后，Web UI 自动刷新登录状态
11. Cookie 加密保存到项目 cookiy 目录（Fernet 加密），含 source/domain/cookies/extracted_at/cookie_count

### 3.4 爬取进度（实时仪表盘）
- SSE 实时推送，每页抓取完成立即更新
- **总进度仪表盘**：大字百分比 + 进度条 + 已抓取/失败/过滤/总计
- **各源进度详情**：每源独立进度条 + 页数 + 状态标记（✅ 正常 / ⚠️ 告警 / 🌐 代理 / ❌ 失败）+ 错误详情行
- **速度趋势图**：最近 5-10 分钟爬取速率折线
- **实时日志流**：每行含时间/源/URL/耗时，自动滚动
- **控制按钮**：暂停 / 停止 / 导出当前结果

### 3.5 日志查看器（专用页面）
- Web UI 内置，位于独立的「日志查看」页面
- **三级筛选栏**：等级（全部/DEBUG/INFO/WARNING/ERROR）+ 源 + crawl_id
- **时间范围**：今天 / 最近 7 天 / 自定义
- **全文搜索**：搜索日志消息内容
- **每行可点击展开详情**：显示完整 JSON 上下文
- **双模式刷新**：SSE 实时推送（默认） + 每 3 秒轮询（后备）
- 日志来源：项目根目录的 `kamitsubaki_crawl.log` 或 `crawl_output/logs/crawl_*.log`
- 导出功能：筛选结果导出为 .log 文件
- 自动刷新开关：SSE 实时 / 每 3 秒轮询

### 3.6 保存/加载配置
- 保存配置：POST 到后端，保存到项目根目录 `./crawl_config.json`
- 加载配置：从本地文件选择 `.json` 文件加载

---

## 四、输出格式（三种并发产出）

爬取一次同时产出三种格式，满足人类阅读、AI 处理、程序消费三种场景。

### 4.1 目录结构
```
crawl_output/{topic}/
├── combined.md            # 合并 Markdown（人类可读，带目录索引）
├── combined.ai.md         # 合并 AI Markdown（YAML frontmatter + 正文）
├── combined.json          # 合并 JSON（全局索引 + 所有数据）
├── _stats.json            # 爬取统计
├── _progress.json         # 断点续传
├── moegirl/               # 按源分目录
│   ├── {title}.md         # 人类可读 Markdown
│   ├── {title}.ai.md      # AI 友好 Markdown
│   └── {title}.json       # 结构化 JSON
├── baidu_baike/
│   └── ...
```

### 4.2 格式一：人类可读 Markdown（`{title}.md`）

目标：打开文件一眼看懂，适合阅读和分享。

```markdown
# 🌸 页面标题

> **来源**: 萌娘百科  |  **爬取**: 2026-05-23 10:00 UTC
> **深度**: 0  |  **分类**: 角色 · 女武神 · 崩坏3

---

## 📋 基本信息

| 属性 | 值 |
|------|-----|
| 中文名 | 琪亚娜·卡斯兰娜 |
| 外文名 | Kiana Kaslana |

---

## 📝 摘要

页面摘要……

---

## 📄 正文

### 分段标题
（分段正文，保留原文小标题结构）
```

设计要点：Emoji 标题头增加视觉扫描性，元数据栏一行看完，信息框用表格，摘要前置。

### 4.3 格式二：AI/机器人 Markdown（`{title}.ai.md`）

目标：AI/LLM 直接读取，结构化元数据用 YAML frontmatter，正文干净。

```markdown
---
schema_version: "1.0"
crawl_id: "crawl_20260523_001"
title: "琪亚娜·卡斯兰娜"
normalized_title: "qi_ya_na_ka_si_lan_na"
url: "https://zh.moegirl.tw/琪亚娜·卡斯兰娜"
source: "moegirl"
depth: 0
categories: ["角色", "女武神", "崩坏3"]
infobox:
  中文名: "琪亚娜·卡斯兰娜"
  外文名: "Kiana Kaslana"
fetched_at: "2026-05-23T10:00:00Z"
fetched_at_human: "2026年5月23日 10:00"
---

# 琪亚娜·卡斯兰娜

## 摘要
（正文摘要）

## 正文
（清洗后纯文本，无 HTML 标签）
```

设计要点：YAML frontmatter 同时被 AI 和标准 Markdown 解析器支持，human 可读时间方便 AI 理解。

### 4.5 格式三：JSON 完整 Schema（`{title}.json`）

目标：程序消费，零歧义，可直接导入数据库或 API。
```json
{
  "_schema_version": "1.0",
  "_crawl_id": "crawl_20260523_001",

  "title": "琪亚娜·卡斯兰娜",
  "normalized_title": "qi_ya_na_ka_si_lan_na",
  "url": "https://zh.moegirl.tw/琪亚娜·卡斯兰娜",
  "source": "moegirl",
  "source_domain": "zh.moegirl.tw",
  "depth": 0,

  "summary": "页面摘要",
  "text": "清洗后纯文本（无 HTML 标签）",
  "text_length": 15234,

  "categories": ["角色", "女武神"],
  "infobox": {"中文名": "琪亚娜·卡斯兰娜"},

  "links": [
    {"title": "崩坏3", "url": "https://zh.moegirl.tw/崩坏3", "depth": 1}
  ],

  "quality": {
    "text_length": 15234,
    "paragraph_count": 42,
    "has_infobox": true,
    "has_summary": true,
    "keyword_hits": 15
  },

  "fetched_at": "2026-05-23T10:00:00Z",
  "processed_at": "2026-05-23T10:00:05Z"
}
```

设计要点：`_schema_version` 向前兼容，`normalized_title` 文件系统安全，`quality` 字段辅助 AI 筛选，所有时间戳 UTC ISO 8601。

---

## 五、文件结构

```
D:\Coding\Crawl Wiki\
├── web_ui.py                    # Flask Web UI（SSE 实时推送）
├── universal_crawler_cli.py     # CLI 入口
├── pyproject.toml               # Python 项目配置 + 依赖
├── Dockerfile                   # Docker 容器化（基于 mcr.microsoft.com/playwright）
├── crawler/
│   ├── __init__.py
│   ├── config.py                # 9 组配置 Dataclass，JSON 序列化
│   ├── anti_crawl.py            # 15 层反反爬 + 异步请求辅助
│   ├── auth_manager.py          # Playwright 浏览器登录 + Cookie 全量管理
│   ├── cookie_manager.py        # CookieManager：加载/保存/加密/注入/过期检测
│   ├── search_strategy.py       # 搜索策略：关键词 → 各源搜索请求 → PageRef 列表
│   ├── bfs_queue.py             # BFS 队列：优先级调度 + BloomFilter + SQLite 持久化
│   ├── relevance_filter.py      # 22+ 项相关性过滤参数
│   ├── output.py                # 三格式输出管道（Human.md + AI.md + JSON）
│   ├── orchestrator.py          # 分源并发 BFS 调度 + 跨源去重
│   ├── pipeline.py              # Pipeline 数据流编排
│   ├── rate_limiter.py          # Token Bucket 速率限制
│   └── sources/
│       ├── __init__.py
│       ├── base.py              # 抽象基类 BaseSource + PageResult
│       ├── engines/
│       │   ├── __init__.py
│       │   ├── mediawiki.py     # MediaWiki 引擎（API + HTML 后备）
│       │   ├── bilibili_wiki.py # Bilibili Game Wiki 引擎
│       │   ├── baidu.py         # 百度百科引擎
│       │   ├── pixiv.py         # Pixiv 百科引擎
│       │   ├── bangumi.py       # Bangumi 引擎（REST API）
│       │   └── sogou.py         # 搜狗百科引擎
│       └── instances/           # 实例配置（域名、镜像、登录方式）
│           ├── moegirl.py
│           ├── wikipedia.py
│           └── ...
├── templates/
│   └── index.html               # Web UI 主页面（侧边栏布局，双主题）
├── static/
│   ├── style.css                # 样式（暗色 + 亮色双主题）
│   ├── style.light.css          # 亮色主题覆盖
│   └── app.js                   # 前端控制（导航/配置/爬取/登录/日志）
├── game_wiki_registry.json      # 60+ 游戏/动漫 → wiki 映射表
├── engine_config.json           # 引擎实例配置（域名/镜像/登录方式）
├── crawl_config.json            # 保存的配置文件
├── cookiy/                      # 加密 Cookie 存储目录（.enc 文件）
├── docs/
│   └── superpowers/specs/       # 设计文档
├── REQUIREMENTS.md              # 本文档
└── tests/
    ├── __init__.py
    ├── conftest.py              # 共享测试 fixture
    ├── test_config.py           # 22 测试
    ├── test_relevance_filter.py # 35 测试
    ├── test_anti_crawl.py       # 19 测试
    ├── test_output.py           # 12 测试
    ├── test_auth_manager.py     # 13 测试
    ├── test_cookie_manager.py   # 15 测试
    ├── test_search_strategy.py  # 10 测试
    ├── test_bfs_queue.py        # 10 测试
    ├── test_sources/            # 按引擎分目录
    │   ├── test_mediawiki.py
    │   ├── test_baidu.py
    │   └── ...
    └── test_orchestrator.py     # 13 测试
```

---

## 六、已发现并修复的 Bug

| # | 问题 | 状态 |
|---|------|------|
| 1 | Proxy 配置被硬编码忽略 | ✅ 已修复 |
| 2 | BaseSource 在非 dataclass 中使用 field() | ✅ 已修复 |
| 3 | Debug 日志字段定义了但未使用 | ✅ 已修复 |
| 4 | LoginConfig 字段定义了但未使用 | ✅ 已修复 |
| 5 | 跨源去重 `is_duplicate()` 存在但从未被调用 | ✅ 已修复 |
| 6 | 2Captcha 声明了第 14 层降级但无实际 API 调用 | ⏳ 低优 |
| 7 | BFS 链接探索仅 Moegirl 实现了 `get_page_links` | ⏳ 低优（其他源回退到空列表） |
| 8 | Web UI 启动提示端口 5000 但实际是 28764 | ✅ 已修复 |
| 9 | 登录时用户跳转到其他页面，Cookie 提取永远检测不到 | ✅ 已修复（每 30 秒自动保存中间 Cookie） |
| 10 | 登录状态在登录完成后不会自动刷新 | ✅ 已修复（setTimeout 延迟刷新） |
| 11 | 保存配置是浏览器下载而非保存到项目目录 | ✅ 已修复（改为 POST 后端） |
| 12 | 谷歌登录被 Playwright 自动化检测拦截 | ⏳ 低优（建议用非 Google 方式） |
| 13 | Playwright 浏览器在后台打开，用户看不到 | ✅ 已修复（--start-maximized） |
| 14 | 爬取进度和日志查看器始终不显示 | ✅ 已修复（SSE + 日志 API + 前端轮询） |
| 15 | Debug 模式默认关闭 | ✅ 已修复（默认开启） |
| 16 | 配置 JSON 含未知字段时崩溃 | ✅ 已修复（_filter_kwargs） |

---

## 七、测试覆盖

**总计 146 测试，1 跳过（网络依赖）：**

| 模块 | 用例数 | 覆盖内容 |
|------|--------|---------|
| 配置管理 | 22 | 默认值、JSON 往返、边界情况、未知字段容错 |
| 相关性过滤 | 35 | 22 参数独立测试、匹配模式、去重、空文本 |
| 反反爬 | 19 | 15 层降级、UA/TLS 轮换、延迟策略、独立源层级 |
| 输出管道 | 12 | JSON/MD/TXT 输出、文件名渲染、PageResult 兼容 |
| 认证管理 | 13 | Cookie 全量保存/加载、过期检测、文件损坏降级 |
| 百科源 | 32+ | 10 个源的 parse 模式、BaseSource 抽象约束 |
| 编排器 | 13 | 源工厂、游戏注册表、配置集成 |

---

## 八、已知剩余问题

### 原有问题
1. **2Captcha 无实际 API 实现** — 第 14 层声明了但无代码。不影响正常使用
2. **Fandom/Pixiv 谷歌登录被拦截** — Playwright 自动化被 Google 检测
3. **爬取中断后断点续传不完全可靠** — 数据保存在 progress.json 但格式可能不兼容
4. **百度百科 CSS 类名可能随版本变化** — 当前选择器 `.J-lemma-content` 可能失效
5. **Bilibili Game Wiki API 可能被禁用** — 测试时返回 HTTP 567，目前用 HTML 后备

### 新增已知问题
6. **搜索策略待实现** — 从关键词到各源搜索请求的转换逻辑目前未实现，MVP 不可运行
7. **BFS 链接发现仅 Moegirl 可用** — 其他引擎的 get_page_links() 返回空列表，BFS 深度 > 0 停止
8. **Windows 文件路径安全** — `{title}` 可含 `\ / : * ? " < > |` 等非法字符，需要 sanitize
9. **SSRF 风险** — 爬虫可被诱骗抓取内网资源（localhost/192.168.*），需要内网 IP 黑名单
10. **Playwright 浏览器前台显示** — Windows 前台锁定策略导致浏览器在后台打开，需 Win32 API 解决
11. **Cookie 明文存储** — 会话 Token 明文磁盘，需 Fernet 加密
12. **无结构化日志** — 纯文本日志不可被日志查看器可靠解析，需 JSONL 格式
13. **无 crawl_id** — 多爬取任务日志混在一起无法区分
14. **Flask 开发服务器单线程限制** — SSE + 爬取同时运行会互相阻塞，需 gunicorn/waitress 生产部署
15. **多镜像 Cookie 不跨域** — moegirl 5 个镜像的 Cookie 独立保存，切换时需自动路由
