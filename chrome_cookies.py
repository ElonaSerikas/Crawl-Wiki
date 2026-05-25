"""读取 Chrome 的 cf_clearance cookie 绕过 Cloudflare。

用法:
  1. Chrome 打开 https://zh.moegirl.tw/神椿，过 Cloudflare 验证
  2. 关掉 Chrome（释放 cookie 数据库锁）
  3. 运行: python chrome_cookies.py
"""
import asyncio
import os
import shutil
import sqlite3
import tempfile
from crawler.cli import run_crawl

CHROME_COOKIE_DB = os.path.expanduser(
    "~/AppData/Local/Google/Chrome/User Data/Default/Network/Cookies"
)


def get_cf_cookies() -> dict:
    """从 Chrome 读取 cf_clearance cookie。"""
    if not os.path.exists(CHROME_COOKIE_DB):
        print(f"Chrome cookie DB 不存在: {CHROME_COOKIE_DB}")
        return {}

    tmp = os.path.join(tempfile.gettempdir(), "_chrome_cookies.db")
    try:
        shutil.copy2(CHROME_COOKIE_DB, tmp)
    except PermissionError:
        print("无法读取 Chrome cookie（Chrome 未关闭？），请关掉 Chrome 再试")
        return {}

    cookies = {}
    try:
        db = sqlite3.connect(tmp)
        for row in db.execute(
            "SELECT host_key, name, value FROM cookies WHERE host_key LIKE '%moegirl%'"
        ):
            host, name, value = row
            cookies[name] = value
        db.close()
    except Exception as e:
        print(f"读取 cookie 失败: {e}")
    finally:
        try:
            os.unlink(tmp)
        except Exception:
            pass

    return cookies


async def main():
    cookies = get_cf_cookies()
    cf = cookies.get("cf_clearance", "")

    if not cf:
        print("=" * 50)
        print("未找到 cf_clearance cookie！")
        print("步骤：")
        print("  1. 打开 Chrome，访问 https://zh.moegirl.tw/神椿")
        print("  2. 手动完成 Cloudflare 验证（显示页面内容为止）")
        print("  3. 关闭 Chrome（重要！释放 cookie 数据库锁）")
        print("  4. 重新运行本脚本")
        print("=" * 50)
        return

    print(f"✅ 找到 cf_clearance cookie，有效期约 30 分钟")
    print(f"   Cookie: {cf[:40]}...")
    print()

    # 把 cookie 写入环境变量，让 MoegirlEngine 读取
    os.environ["CF_CLEARANCE"] = cf

    print("开始爬取...")
    results = await run_crawl(
        keywords=["神椿", "神椿市建设中。", "花谱", "理芽", "春猿火", "异世界情绪"],
        sources=["moegirl"],
        concurrency=5,
        max_pages=10,
    )
    print(f"\n完成！共 {results.get('total_crawled', 0)} 页")


if __name__ == "__main__":
    asyncio.run(main())
