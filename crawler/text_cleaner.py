"""Text cleaning — Unicode normalization + line-level information scoring."""
import html as html_module
import re
import unicodedata
from crawler.content_extractor import line_information_score

_RE_CTRL = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f]')
_RE_BAD_CHARS = re.compile(r'[​-‏‪-‮⁠-⁩﻿­￼]')
_RE_SPACE = re.compile(r'[ \t\xa0　]+')
_RE_NL = re.compile(r'\n{3,}')
_RE_EDIT = re.compile(r'\[edit\]', flags=re.IGNORECASE)
_RE_CITE = re.compile(r'\[\d+\]')
_RE_REPEAT_PUNCT = re.compile(r'([，。！？、；：\.!?,;:])\1{2,}')
_RE_URL = re.compile(r'https?://\S+|www\.\S+')


def clean_text(text: str) -> str:
    """Clean extracted page text.

    1. HTML unescape + NFKC normalization
    2. Strip control characters, zero-width chars, bidi marks
    3. Collapse whitespace, normalize NBSP/fullwidth spaces
    4. Clean remnants: edit markers, citation marks, repeated punctuation
    5. Line-level information scoring (replaces hardcoded blacklist)
    """
    if not text:
        return ""

    text = html_module.unescape(text)
    text = unicodedata.normalize('NFKC', text)

    text = _RE_CTRL.sub('', text)
    text = _RE_BAD_CHARS.sub('', text)

    text = _RE_SPACE.sub(' ', text)
    text = _RE_NL.sub('\n\n', text)

    text = _RE_EDIT.sub('', text)
    text = _RE_CITE.sub('', text)
    text = _RE_URL.sub('', text)
    text = _RE_REPEAT_PUNCT.sub(r'\1', text)

    lines = text.split('\n')
    kept = [l for l in lines if line_information_score(l) >= 0.3]

    return '\n'.join(kept).strip()
