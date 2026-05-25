"""Tests for Baidu Baike engine."""
from crawler.sources.engines.baidu import BaiduBaikeEngine
from crawler.sources.base import PageResult
import pytest


def test_engine_creation_defaults():
    source = BaiduBaikeEngine()
    assert source.name == "baidu_baike"
    assert source.domain == "baike.baidu.com"


def test_engine_creation_custom():
    source = BaiduBaikeEngine(name="baidu", domain="baike.baidu.com")
    assert source.name == "baidu"
    assert source.domain == "baike.baidu.com"


def test_required_methods():
    source = BaiduBaikeEngine()
    assert hasattr(source, "search")
    assert hasattr(source, "fetch_page")
    assert hasattr(source, "parse_page")
    assert hasattr(source, "get_page_links")


@pytest.mark.asyncio
async def test_search_returns_list():
    source = BaiduBaikeEngine()
    results = await source.search("test")
    assert isinstance(results, list)


def test_parse_page_with_h1():
    source = BaiduBaikeEngine()
    html = """<html><body>
    <h1>百度百科测试页</h1>
    <div class="lemma-summary">这是一个摘要内容。</div>
    <div class="main-content"><p>正文内容在这里。</p></div>
    </body></html>"""
    result = source.parse_page(html, "https://baike.baidu.com/item/Test")
    assert result is not None
    assert result.title == "百度百科测试页"
    assert "这是一个摘要内容" in result.summary


def test_parse_page_with_lemma_title():
    source = BaiduBaikeEngine()
    html = """<html><body>
    <div class="lemma-title">标题在此</div>
    <div class="lemma-summary">摘要内容</div>
    <div class="main-content"><p>正文</p></div>
    </body></html>"""
    result = source.parse_page(html, "https://baike.baidu.com/item/Title")
    assert result is not None
    assert result.title == "标题在此"


def test_parse_page_without_title_is_none():
    source = BaiduBaikeEngine()
    html = "<html><body><p>No heading here</p></body></html>"
    result = source.parse_page(html, "https://baike.baidu.com/item/Test")
    assert result is None


def test_parse_page_summary_via_para():
    source = BaiduBaikeEngine()
    html = """<html><body>
    <h1>PageTitle</h1>
    <div class="para">This is the first para content which should serve as summary text for the page.</div>
    </body></html>"""
    result = source.parse_page(html, "https://baike.baidu.com/item/PageTitle")
    assert result is not None
    assert result.summary != ""
    assert "first para" in result.summary


def test_parse_page_categories():
    source = BaiduBaikeEngine()
    html = """<html><body>
    <h1>CategoryPage</h1>
    <div class="main-content"><p>Body</p></div>
    <div class="lemma-catalog">
        <a href="/item/cat1">分类一</a>
        <a href="/item/cat2">分类二</a>
    </div>
    </body></html>"""
    result = source.parse_page(html, "https://baike.baidu.com/item/CategoryPage")
    assert result is not None
    assert "分类一" in result.categories
    assert "分类二" in result.categories


def test_parse_page_full():
    source = BaiduBaikeEngine()
    html = """<html><body>
    <h1>完整页面</h1>
    <div class="lemma-summary">页面摘要信息。</div>
    <div class="main-content">
        <p>第一段正文内容。</p>
        <p>第二段正文内容。</p>
    </div>
    <div class="lemma-catalog">
        <a href="/item/c1">目录一</a>
    </div>
    </body></html>"""
    result = source.parse_page(html, "https://baike.baidu.com/item/%E5%AE%8C%E6%95%B4%E9%A1%B5%E9%9D%A2")
    assert result is not None
    assert result.title == "完整页面"
    assert "页面摘要" in result.summary
    assert "第一段正文" in result.text
    assert "目录一" in result.categories
    assert result.source == "baidu_baike"
    assert result.source_domain == "baike.baidu.com"
    assert result.url == "https://baike.baidu.com/item/%E5%AE%8C%E6%95%B4%E9%A1%B5%E9%9D%A2"


def test_get_page_links():
    source = BaiduBaikeEngine()
    html = """<html><body>
    <a href="/item/Page1">页面一</a>
    <a href="https://baike.baidu.com/item/Page2">页面二</a>
    <a href="https://other.site.com/link">外部链接</a>
    <a href="#section">锚点</a>
    </body></html>"""
    links = source.get_page_links(html, "https://baike.baidu.com/item/MainPage")
    assert isinstance(links, list)
    # Should only contain baike.baidu.com links
    for link in links:
        assert "baike.baidu.com" in link["url"]


def test_parse_page_empty_title_is_none():
    source = BaiduBaikeEngine()
    html = "<html><body><h1>  </h1></body></html>"
    result = source.parse_page(html, "https://baike.baidu.com/item/Empty")
    assert result is None


def test_get_page_links_no_matches():
    source = BaiduBaikeEngine()
    html = "<html><body><p>No links here.</p></body></html>"
    links = source.get_page_links(html, "https://baike.baidu.com/item/NoLinks")
    assert isinstance(links, list)
    assert len(links) == 0
