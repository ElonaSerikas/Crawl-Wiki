import pytest
from pathlib import Path


@pytest.fixture
def sample_html():
    return """<html><body>
    <h1>Test Page</h1>
    <p>Test content paragraph.</p>
    <div class="infobox">Info</div>
    </body></html>"""


@pytest.fixture
def sample_url() -> str:
    return "https://zh.moegirl.tw/Test_Page"


@pytest.fixture
def output_dir(tmp_path) -> Path:
    return tmp_path / "crawl_output"
