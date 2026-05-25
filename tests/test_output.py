"""Tests for 3-format output pipeline."""
from crawler.output import generate_human_md, generate_ai_md, generate_json, save_result
from crawler.sources.base import PageResult
import json
import pytest


@pytest.fixture
def sample_result():
    return PageResult(
        title="琪亚娜·卡斯兰娜",
        url="https://zh.moegirl.tw/琪亚娜·卡斯兰娜",
        source="moegirl",
        source_domain="zh.moegirl.tw",
        depth=0,
        text="琪亚娜是《崩坏3》的女主角。",
        summary="琪亚娜·卡斯兰娜是米哈游开发的游戏《崩坏3》的女主角之一。",
        categories=["角色", "女武神", "崩坏3"],
        infobox={"中文名": "琪亚娜·卡斯兰娜", "外文名": "Kiana Kaslana"},
    )


# --- Human.md tests ---

def test_human_md_contains_title(sample_result):
    md = generate_human_md(sample_result)
    assert "# 琪亚娜·卡斯兰娜" in md


def test_human_md_contains_metadata(sample_result):
    md = generate_human_md(sample_result)
    assert "moegirl" in md
    assert "角色" in md or "女武神" in md


def test_human_md_has_all_sections(sample_result):
    md = generate_human_md(sample_result)
    assert "## 摘要" in md
    assert "## 基本信息" in md
    assert "## 正文" in md


def test_human_md_infobox_table(sample_result):
    md = generate_human_md(sample_result)
    assert "中文名" in md
    assert "外文名" in md
    assert "Kiana Kaslana" in md


def test_human_md_empty_summary():
    result = PageResult(
        title="T", url="u", source="s", source_domain="d",
        text="Body only.",
    )
    md = generate_human_md(result)
    assert "## 正文" in md
    assert "Body only." in md


# --- AI.md tests ---

def test_ai_md_starts_with_frontmatter(sample_result):
    md = generate_ai_md(sample_result)
    assert md.startswith("---")


def test_ai_md_has_yaml_fields(sample_result):
    md = generate_ai_md(sample_result)
    assert "schema_version:" in md
    assert "title:" in md
    assert "normalized_title:" in md


def test_ai_md_has_body(sample_result):
    md = generate_ai_md(sample_result)
    assert "## 正文" in md
    assert "崩坏3" in md


def test_ai_md_yaml_has_title_value(sample_result):
    md = generate_ai_md(sample_result)
    assert '"琪亚娜·卡斯兰娜"' in md


def test_ai_md_closing_frontmatter(sample_result):
    md = generate_ai_md(sample_result)
    # Find second --- which closes frontmatter
    first = md.index("---")
    second = md.index("---", first + 3)
    assert second > first


# --- JSON tests ---

def test_json_has_schema_version(sample_result):
    raw = generate_json(sample_result)
    data = json.loads(raw)
    assert data["_schema_version"] == "1.0"


def test_json_has_all_fields(sample_result):
    raw = generate_json(sample_result)
    data = json.loads(raw)
    assert data["title"] == "琪亚娜·卡斯兰娜"
    assert data["normalized_title"] == "琪亚娜·卡斯兰娜"
    assert data["source"] == "moegirl"
    assert data["depth"] == 0


def test_json_quality_metrics(sample_result):
    raw = generate_json(sample_result)
    data = json.loads(raw)
    q = data["quality"]
    assert q["has_infobox"] is True
    assert q["has_categories"] is True
    assert q["has_summary"] is True


def test_json_infobox(sample_result):
    raw = generate_json(sample_result)
    data = json.loads(raw)
    assert data["infobox"]["中文名"] == "琪亚娜·卡斯兰娜"


# --- save_result tests ---

def test_save_result_creates_three_files(sample_result, output_dir):
    paths = save_result(sample_result, output_dir, topic="原神")
    assert paths["human_md"].exists()
    assert paths["ai_md"].exists()
    assert paths["json"].exists()


def test_save_result_file_names(sample_result, output_dir):
    paths = save_result(sample_result, output_dir, topic="原神")
    assert paths["human_md"].name == "琪亚娜·卡斯兰娜.md"
    assert paths["ai_md"].name == "琪亚娜·卡斯兰娜.ai.md"
    assert paths["json"].name == "琪亚娜·卡斯兰娜.json"


def test_save_result_directory_structure(sample_result, output_dir):
    paths = save_result(sample_result, output_dir, topic="原神")
    assert "原神" in str(paths["human_md"])
    assert "moegirl" in str(paths["human_md"])


def test_save_result_content_valid(sample_result, output_dir):
    paths = save_result(sample_result, output_dir, topic="原神")
    # Human.md starts with #
    assert paths["human_md"].read_text(encoding="utf-8").startswith("#")
    # AI.md starts with ---
    assert paths["ai_md"].read_text(encoding="utf-8").startswith("---")
    # JSON is valid and has schema_version
    data = json.loads(paths["json"].read_text(encoding="utf-8"))
    assert data["_schema_version"] == "1.0"


def test_save_result_no_infobox(output_dir):
    result = PageResult(
        title="Simple", url="u", source="s", source_domain="d",
        text="Just text",
    )
    paths = save_result(result, output_dir, topic="test")
    assert paths["human_md"].exists()
    assert paths["json"].exists()


def test_save_result_special_chars_title(output_dir):
    result = PageResult(
        title="A/B:C", url="u", source="s", source_domain="d",
        text="test",
    )
    paths = save_result(result, output_dir, topic="test")
    # The title gets normalized for filename
    assert "/" not in paths["human_md"].name
