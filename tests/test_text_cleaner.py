"""Tests for text cleaner module."""
from crawler.text_cleaner import clean_text
from crawler.content_extractor import line_information_score


def test_clean_html_entities():
    result = clean_text("&amp; &lt; &gt; &quot;hello&quot;")
    assert "&" in result
    assert "<" in result or ">" in result


def test_clean_navigation_lines():
    text = "This is actual content about Kamitsubaki.\n" \
           "本页面最后编辑于2024年\n" \
           "More content about the topic here.\n" \
           "End of article."
    result = clean_text(text)
    assert "Kamitsubaki" in result
    assert "More content" in result
    assert "End of article" in result


def test_clean_edit_markers():
    result = clean_text("This is some [edit] text with content")
    assert "text with content" in result


def test_clean_whitespace():
    result = clean_text("This is a longer line one.\n\n\nThis is a longer line two.\n\n\n\nEnd of article text here.")
    assert "longer line one" in result
    assert "longer line two" in result


def test_clean_multiple_spaces():
    result = clean_text("this   is   a   sentence    with    words")
    assert "this is a sentence with words" == result


def test_clean_empty_input():
    assert clean_text("") == ""


def test_clean_preserves_reasonable_text():
    result = clean_text("This is a paragraph of reasonable content length for testing purposes.")
    assert len(result) > 10


def test_clean_footer_text():
    text = "This is main content.\n" \
           "Creative Commons Attribution-ShareAlike License\n" \
           "More real content here."
    result = clean_text(text)
    assert "main content" in result
    assert "More real content" in result


def test_line_information_score():
    assert line_information_score("") == 0.0
    assert line_information_score("ab") == 0.0
    assert line_information_score("这是一段有意义的正文内容") > 0.3
    assert line_information_score("神椿市建设中。是一款由KAMITSUBAKI STUDIO开发的游戏") > 0.3


def test_line_score_short_noise():
    assert line_information_score("首页") < 0.3
