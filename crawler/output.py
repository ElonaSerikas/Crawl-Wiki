"""Output pipeline — produces 3 formats per crawled page + combined files."""
from pathlib import Path
from datetime import datetime, timezone
from crawler.sources.base import PageResult
import json
import sqlite3


def _safe_timestamp(dt_str: str) -> str:
    if not dt_str:
        return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return dt_str


def _human_timestamp(dt_str: str) -> str:
    try:
        dt = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
        return dt.strftime("%Y年%m月%d日 %H:%M")
    except (ValueError, AttributeError):
        return dt_str


def _content_score(result: PageResult) -> float:
    score = float(result.text_length)
    if result.infobox: score += 500
    if result.summary: score += 200
    if result.categories: score += 100
    return score


def _existing_json_quality(path: Path) -> float:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        score = float(data.get("text_length", 0))
        if data.get("infobox"): score += 500
        if data.get("summary"): score += 200
        if data.get("categories"): score += 100
        return score
    except (FileNotFoundError, json.JSONDecodeError):
        return 0.0


def _trim(t: str, n: int = 2000) -> str:
    """Truncate text to n chars with ellipsis."""
    return (t[:n] + "...") if t and len(t) > n else (t or "")


def generate_human_md(result: PageResult) -> str:
    ts = _human_timestamp(result.fetched_at)
    cat_str = " · ".join(result.categories) if result.categories else "未分类"
    lines = [f"# {result.title}", "",
             f"> **来源**: [{result.source}]({result.url})  |  **爬取**: {ts}  |  **深度**: {result.depth}",
             f"> **分类**: {cat_str}", "",
             "---", ""]
    if result.summary:
        lines += ["## 摘要", "", result.summary, "", "---", ""]
    if result.infobox:
        lines += ["## 基本信息", "", "| 属性 | 值 |", "|------|-----|"]
        lines += [f"| {k} | {v} |" for k, v in result.infobox.items()]
        lines += ["", "---", ""]
    if result.text:
        lines += ["## 正文", "", result.text, ""]
    return "\n".join(lines)


def _fmt_yaml(val, indent=0):
    p = "  " * indent
    if isinstance(val, dict):
        return "\n".join(f"{p}  {k}: {_fmt_yaml(v, indent+1)}" for k, v in val.items())
    if isinstance(val, list):
        return "[" + ", ".join(f'"{v}"' for v in val) + "]"
    if isinstance(val, str):
        escaped = val.replace('\\', '\\\\').replace('"', '\\"')
        return f'"{escaped}"'
    if val is None:
        return "~"
    return str(val)


def generate_ai_md(result: PageResult) -> str:
    fm = {"schema_version": "1.0", "title": result.title,
          "normalized_title": result.normalized_title, "url": result.url,
          "source": result.source, "source_domain": result.source_domain,
          "depth": result.depth, "categories": result.categories or None,
          "fetched_at": _safe_timestamp(result.fetched_at),
          "fetched_at_human": _human_timestamp(result.fetched_at)}
    parts = ["---"]
    for k, v in fm.items():
        if v is not None:
            parts.append(f"{k}: {_fmt_yaml(v)}")
    parts += ["---", "", f"# {result.title}", ""]
    if result.summary:
        parts += ["## 摘要", "", result.summary, ""]
    parts += ["## 正文", "", result.text or "(无内容)"]
    return "\n".join(parts)


def generate_json(result: PageResult) -> str:
    data = {"_schema_version": "1.0", "title": result.title,
            "normalized_title": result.normalized_title,
            "url": result.url, "source": result.source,
            "source_domain": result.source_domain, "depth": result.depth,
            "summary": result.summary, "text": result.text,
            "text_length": result.text_length,
            "categories": result.categories, "infobox": result.infobox,
            "links": result.links,
            "quality": {"text_length": result.text_length,
                        "has_infobox": bool(result.infobox),
                        "has_categories": bool(result.categories),
                        "has_summary": bool(result.summary)},
            "fetched_at": _safe_timestamp(result.fetched_at),
            "processed_at": _safe_timestamp(result.processed_at)}
    return json.dumps(data, ensure_ascii=False, indent=2)


def save_result(result: PageResult, output_dir: Path, topic: str = "default") -> dict[str, Path]:
    source_dir = output_dir / topic / result.source
    source_dir.mkdir(parents=True, exist_ok=True)
    safe = result.normalized_title
    json_path = source_dir / f"{safe}.json"

    # If existing json has better quality, skip all writes
    if json_path.exists() and _existing_json_quality(json_path) > _content_score(result):
        return {"json": json_path}

    for name, fn, ext in [("human_md", generate_human_md, ".md"),
                           ("ai_md", generate_ai_md, ".ai.md"),
                           ("json", generate_json, ".json")]:
        p = source_dir / f"{safe}{ext}"
        p.write_text(fn(result), encoding="utf-8")

    return {"human_md": source_dir / f"{safe}.md",
            "ai_md": source_dir / f"{safe}.ai.md",
            "json": json_path}


def save_combined(results: list[PageResult], output_dir: Path, topic: str):
    if not results:
        return
    topic_dir = output_dir / topic
    topic_dir.mkdir(parents=True, exist_ok=True)
    by_source: dict[str, list[PageResult]] = {}
    for r in results:
        by_source.setdefault(r.source, []).append(r)

    combined = {"total_pages": len(results), "total_sources": len(by_source),
                "sources": list(by_source.keys()),
                "pages": [{"title": r.title, "url": r.url, "source": r.source,
                           "depth": r.depth, "summary": r.summary,
                           "text": _trim(r.text), "text_length": r.text_length,
                           "categories": r.categories, "infobox": r.infobox,
                           "fetched_at": r.fetched_at} for r in results]}
    (topic_dir / "combined.json").write_text(json.dumps(combined, ensure_ascii=False, indent=2), encoding="utf-8")
    for src, pages in by_source.items():
        sd = topic_dir / src
        sd.mkdir(parents=True, exist_ok=True)
        (sd / "_combined.json").write_text(json.dumps(
            {"source": src, "total_pages": len(pages),
             "pages": [{"title": r.title, "url": r.url, "depth": r.depth,
                        "summary": r.summary, "text": _trim(r.text),
                        "fetched_at": r.fetched_at} for r in pages]},
            ensure_ascii=False, indent=2), encoding="utf-8")

    md = [f"# Crawl Report — {topic}", "",
          f"> Total: {len(results)} pages from {len(by_source)} sources", "", "---", ""]
    for src in sorted(by_source.keys()):
        pages = by_source[src]
        md += [f"## {src} ({len(pages)} pages)", ""]
        for r in pages:
            t = r.title or r.normalized_title or "untitled"
            md += [f"### {t}", ""]
            if r.summary: md.append(f"> {r.summary[:200]}")
            if r.text: md.append(_trim(r.text, 5000))
            md += [f"--- [{r.url}]({r.url}) depth={r.depth} ---", ""]
    (topic_dir / "combined.md").write_text("\n".join(md), encoding="utf-8")
    for src, pages in by_source.items():
        sub = [f"# {src} — {topic}", "", f"Total: {len(pages)} pages", "", "---", ""]
        for r in pages:
            t = r.title or r.normalized_title or "untitled"
            sub += [f"### {t}", ""]
            if r.summary: sub.append(f"> {r.summary[:200]}")
            if r.text: sub.append(_trim(r.text, 5000))
            sub += [f"[{r.url}]({r.url}) depth={r.depth}", ""]
        (topic_dir / src / "_combined.md").write_text("\n".join(sub), encoding="utf-8")

    for src, pages in [(None, results)] + [(s, p) for s, p in by_source.items()]:
        dd = topic_dir if src is None else topic_dir / src
        db = sqlite3.connect(str(dd / ("combined.db" if src is None else "_combined.db")))
        try:
            db.execute("CREATE TABLE IF NOT EXISTS pages ("
                       "id INTEGER PRIMARY KEY AUTOINCREMENT,"
                       "title TEXT, url TEXT, depth INTEGER,"
                       "text TEXT, summary TEXT, categories TEXT, fetched_at TEXT)")
            for r in pages:
                db.execute("INSERT INTO pages (title, url, depth, text, summary, categories, fetched_at) "
                           "VALUES (?,?,?,?,?,?,?)",
                           (r.title, r.url, r.depth, _trim(r.text),
                            r.summary, json.dumps(r.categories or [], ensure_ascii=False),
                            r.fetched_at))
            db.commit()
        finally:
            db.close()
